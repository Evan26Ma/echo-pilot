"""Windows isolation tests. Only two non-activating, edge-hidden test windows are targeted."""
import os
import threading
import time
import unittest
from unittest.mock import patch

import win32api as api
import win32con as con
import win32gui as gui
import window_io as io
from core import Stop

_EVENTS = (con.WM_MOUSEMOVE, con.WM_LBUTTONDOWN, con.WM_LBUTTONUP, con.WM_KEYDOWN, con.WM_KEYUP)
_CLASS = f'EchoPilot.PrivateTest.{os.getpid()}'
_TITLE = f'EchoPilot isolated target {os.getpid()}'


class Pair:
    def __init__(self):
        self.ready, self.stop = threading.Event(), threading.Event()
        self.thread = threading.Thread(target=self._create, daemon=True)
        self.handles, self.events = [], []
        self.error = None
        self.paints = 0

    def __enter__(self):
        self.thread.start()
        if not self.ready.wait(5):
            raise RuntimeError('Could not create the isolated windows')
        if self.error:
            raise self.error
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.thread.join(3)
        if self.error:
            raise self.error

    def _proc(self, hwnd, msg, wp, lp):
        if msg in _EVENTS:
            self.events.append((hwnd, msg, wp, lp, gui.GetForegroundWindow(), api.GetCursorPos()))
            return 0
        if msg == con.WM_PAINT:
            dc, state = gui.BeginPaint(hwnd)
            try:
                self.paints += 1
                gui.FillRect(dc, (0, 0, 1280, 720), gui.GetStockObject(con.BLACK_BRUSH))
                gui.FillRect(dc, (0, 0, 490 + self.paints % 5, 360), gui.GetStockObject(con.WHITE_BRUSH))
            finally:
                gui.EndPaint(hwnd, state)
            return 0
        return gui.DefWindowProc(hwnd, msg, wp, lp)

    def _create(self):
        instance = api.GetModuleHandle(None)
        cls = gui.WNDCLASS()
        cls.hInstance, cls.lpszClassName, cls.lpfnWndProc = instance, _CLASS, self._proc
        try:
            gui.RegisterClass(cls)
            left = api.GetSystemMetrics(con.SM_XVIRTUALSCREEN) - 1278
            for title in (_TITLE, 'EchoPilot isolated non-target'):
                h = gui.CreateWindowEx(con.WS_EX_NOACTIVATE | con.WS_EX_TOOLWINDOW | con.WS_EX_LAYERED | con.WS_EX_TRANSPARENT, _CLASS, title,
                                       con.WS_POPUP, left, 0, 1280, 720, 0, 0, instance, None)
                self.handles.append(h)
                gui.SetLayeredWindowAttributes(h, 0, 1, con.LWA_ALPHA)
                gui.SetWindowPos(h, con.HWND_BOTTOM, left, 0, 1280, 720, con.SWP_NOACTIVATE | con.SWP_SHOWWINDOW)
                gui.UpdateWindow(h)
            self.ready.set()
            while not self.stop.wait(.018):
                for h in self.handles:
                    gui.InvalidateRect(h, None, False)
                gui.PumpWaitingMessages()
        except Exception as exc:
            self.error = exc
        finally:
            self.ready.set()
            for h in self.handles:
                gui.DestroyWindow(h)
            gui.UnregisterClass(_CLASS, instance)


class NativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        io.dpi()
        cls.test_identity = patch.multiple(io, _GAME_CLASS=_CLASS, _TITLES=(_TITLE,),
            _PROGRAMS=(os.path.basename(api.GetModuleFileName(0)).lower(),))
        cls.test_identity.start()
        cls.addClassCleanup(cls.test_identity.stop)

    def test_routed_messages_and_preview(self):
        with Pair() as pair:
            h, other = pair.handles
            before = (gui.GetForegroundWindow(), api.GetCursorPos())
            self.assertNotIn(before[0], pair.handles)
            with io.Window(False, lambda: None) as view:
                self.assertEqual(view.h, h)
                with self.assertRaises(Stop):
                    view.click(264, 211)
                with self.assertRaises(Stop):
                    view.key(67)
                self.assertFalse(pair.events)
            with patch.object(api, 'SetCursorPos', side_effect=AssertionError('input code must not move cursor')) as move, io.Window(True, lambda: None) as target:
                self.assertEqual(target.h, h)
                with self.assertRaises(Stop):
                    target.click(1, 1)
                with self.assertRaises(Stop):
                    target.key(65)
                target.click(264, 211)
                target.key(67)
                self.assertEqual([e[1] for e in pair.events], list(_EVENTS))
                for event in pair.events:
                    self.assertEqual(event[0], h)
                    self.assertNotEqual(event[0], other)
                    self.assertEqual(event[4], before[0], 'Foreground window changed during test')
                self.assertEqual(pair.events[1][3], round(264 * 2/3) | (round(211 * 2/3) << 16))
                self.assertEqual(pair.events[3][2], 67)
                self.assertEqual(gui.GetForegroundWindow(), before[0])
                move.assert_not_called()
                print('Message isolation: 5 target messages, 0 decoy, unchanged focus and pointer.')
                target.h = other
                with self.assertRaises(Stop):
                    target.key(67)
                self.assertEqual(len(pair.events), 5)

    def test_capture(self):
        with Pair() as pair, io.Window(False, lambda: None) as target:
            self.assertEqual(target.h, pair.handles[0])
            first = target.frame()
            first_stamp = target._cap._stamp
            second = target.frame()
            self.assertGreater(target._cap._stamp, first_stamp)
            for im in (first, second):
                self.assertEqual(im.size, (1920, 1080))
                self.assertEqual(im.getpixel((128, 128)), (255, 255, 255))
                self.assertEqual(im.getpixel((1280, 880)), (0, 0, 0))
            self.assertFalse(pair.events)
            print('WGC capture: two fresh frames at 1280x720, exact HWND, validated client pixels.')

    def test_status_never_reads_pixels_or_sends_messages(self):
        with Pair() as pair, io.Window(False,lambda:None) as target, \
             patch.object(io,'_Capture',side_effect=AssertionError('status must not take a picture')), \
             patch.object(io,'_post',side_effect=AssertionError('status must not send input')):
            state=target.status()
            self.assertEqual((state['width'],state['height'],state['background']),(1280,720,True))
            self.assertIn(state['game'],(True,False))
            self.assertEqual(state['game'],state['pilot'])
            self.assertEqual(set(state),{'width','height','background','game','pilot'})
            with patch.object(io,'_elevated',side_effect=[True,False]):
                state=target.status()
                self.assertIs(state['game'],True)
                self.assertIs(state['pilot'],False)
            with patch.object(io,'_elevated',return_value=None),patch.object(gui,'GetForegroundWindow',return_value=target.h):
                state=target.status()
                self.assertFalse(state['background'])
                self.assertIsNone(state['game'])
            self.assertFalse(pair.events)

    def test_navigation_is_one_click_only(self):
        with Pair() as pair, io.Window(True,lambda:None,navigation_only=True) as window:
            for pos in [(526,699),(433,990),(264,211)]:
                with self.assertRaises(Stop):window.click(*pos)
            for key in (27,67,90):
                with self.assertRaises(Stop):window.key(key)
            self.assertEqual(pair.events,[])
            window.click(1718,987)
            with self.assertRaises(Stop):window.click(1718,987)
            self.assertEqual([e[1] for e in pair.events],list(_EVENTS[:3]))
            self.assertTrue(all(e[0]==pair.handles[0] for e in pair.events))

    def test_stop_and_guard(self):
        with Pair() as pair, io.Window(True, lambda: None) as target:
            with patch.object(io, '_f8', return_value=True):
                time.sleep(.09)
            with self.assertRaisesRegex(Stop, 'F8'):
                target.click(264, 211)
            self.assertFalse(pair.events)

    def test_access_denied_does_not_retry_or_use_foreground(self):
        with Pair() as pair, io.Window(True,lambda:None,navigation_only=True) as target:
            with patch.object(io,'_post',return_value=0) as post,patch.object(io.ct,'get_last_error',return_value=5):
                with self.assertRaisesRegex(Stop,'访问被拒绝'):
                    target.click(1718,987)
                with self.assertRaises(Stop):target.click(1718,987)
                self.assertEqual(post.call_count,1)
                self.assertFalse(pair.events)

    def test_foreground_trip_stays_latched(self):
        with Pair() as pair, io.Window(True, lambda: None) as target:
            with patch.object(gui, 'GetForegroundWindow', return_value=target.h):
                self.assertTrue(target._abort.wait(.4))
                with self.assertRaisesRegex(Stop, '前台'):
                    target.key(67)
            with self.assertRaisesRegex(Stop, '前台'):
                target.click(264,211)
            self.assertFalse(pair.events)

    def test_rejects_unsupported_states(self):
        with Pair() as pair, io.Window(True, lambda: None) as target:
            with patch.object(gui, 'IsIconic', return_value=True):
                with self.assertRaisesRegex(Stop, '最小化'):
                    target.click(264, 211)
            with patch.object(io, '_PROGRAMS', ()):
                with self.assertRaisesRegex(Stop, '进程'):
                    target.key(67)
            with patch.object(gui, 'GetWindowText', return_value='Other'):
                with self.assertRaises(Stop):
                    target.key(67)
            with patch.object(io, '_geometry', return_value=(0, 0, 1920, 1080)):
                with self.assertRaises(Stop):
                    target.key(67)
            with patch.object(io, '_post', return_value=0) as send:
                with self.assertRaisesRegex(Stop, '未接收'):
                    target.click(264, 211)
                self.assertEqual(send.call_count, 1)
            self.assertFalse(pair.events)


if __name__ == '__main__':
    unittest.main(verbosity=2)
