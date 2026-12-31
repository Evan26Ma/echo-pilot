"""A window-only adapter. No desktop capture, activation, global input or game hooks."""
import ctypes as ct
from ctypes import wintypes as wt
import hashlib
import importlib.util
import os
import sys
import threading
import time
from dataclasses import dataclass
from functools import lru_cache

from PIL import Image
import win32api as api
import win32con as con
import win32gui as gui
import win32process as proc
import win32security as security

from core import ROOT, Stop, check
from window_profiles import CLOUD, LOCAL, get_profile, profile_keys

_user = ct.WinDLL('user32', use_last_error=True)
_kernel = ct.WinDLL('kernel32', use_last_error=True)
_dwm = ct.WinDLL('dwmapi', use_last_error=True)
_post = _user.PostMessageW
_post.argtypes = [wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM]
_post.restype = wt.BOOL
_query = _kernel.QueryFullProcessImageNameW
_query.argtypes = [wt.HANDLE, wt.DWORD, wt.LPWSTR, ct.POINTER(wt.DWORD)]
_query.restype = wt.BOOL
_times = _kernel.GetProcessTimes
_times.argtypes = [wt.HANDLE] + [ct.POINTER(wt.FILETIME)] * 4
_times.restype = wt.BOOL
_dwm.DwmGetWindowAttribute.argtypes = [wt.HWND, wt.DWORD, ct.c_void_p, wt.DWORD]
_dwm.DwmGetWindowAttribute.restype = ct.c_long
_TITLES = ('鸣潮', 'Wuthering Waves')
_GAME_CLASS = 'UnrealWindow'
_PROGRAMS = ('client-win64-shipping.exe', 'wuthering waves.exe')
_POINTS = frozenset({(264, 211), (645, 986), (1718, 987), (526, 699), (433, 990), (954, 927)})
_KEYS = frozenset({27, 67, 90})
_CAPTURE_SHA256 = '9464e5a6a05e980418eeab6b3a774441b4c737ba6bd596ff0d1eead3e48bf7aa'


def dpi():
    """Call at process start, before setting up any UI."""
    try:
        _user.SetProcessDpiAwarenessContext(ct.c_void_p(-4))
    except (AttributeError, OSError):
        pass


@dataclass(frozen=True)
class _Identity:
    hwnd: int
    tid: int
    pid: int
    started: int
    path: str
    title: str
    cls: str


def _identity(h, target='local'):
    """Verify top-level game window and process lifetime, not merely a title."""
    check(target in profile_keys(), '未知的鸣潮窗口类型，已停止')
    profile = get_profile(target)
    try:
        check(h and gui.IsWindow(h) and gui.IsWindowVisible(h) and not gui.GetWindow(h, con.GW_OWNER),
              f'{profile.label}窗口已关闭、隐藏或不再可用')
        check(not gui.IsIconic(h), f'请还原{profile.label}窗口。可以遮挡，但不能最小化')
        title, cls = gui.GetWindowText(h).strip(), gui.GetClassName(h)
        if target == 'local':
            title_ok, class_ok = title in _TITLES, cls == _GAME_CLASS
        else:
            title_ok, class_ok = profile.matches_title(title), profile.matches_class(cls)
        check(title_ok and class_ok, f'{profile.label}窗口标题或类型不匹配，已停止')
        tid, pid = proc.GetWindowThreadProcessId(h)
        handle = api.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION only
        try:
            path = ct.create_unicode_buffer(32768)
            size = wt.DWORD(len(path))
            times = [wt.FILETIME() for _ in range(4)]
            check(_query(int(handle), 0, path, ct.byref(size)) and
                  _times(int(handle), *(ct.byref(t) for t in times)), f'无法核验{profile.label}进程')
            program_ok = (os.path.basename(path.value).lower() in _PROGRAMS
                          if target == 'local' else profile.matches_program(path.value))
            check(program_ok, f'窗口所属进程并非{profile.label}')
            born = (times[0].dwHighDateTime << 32) | times[0].dwLowDateTime
            return _Identity(h, tid, pid, born, path.value, title, cls)
        finally:
            handle.Close()
    except Stop:
        raise
    except (OSError, gui.error) as e:
        raise Stop('无法核验鸣潮窗口，已停止。请确认游戏与助手的权限一致') from e


def _find(target='local'):
    check(target in profile_keys(), '未知的鸣潮窗口类型，已停止')
    profile = get_profile(target)
    candidates = []
    def collect(h, _):
        try:
            title, cls = gui.GetWindowText(h).strip(), gui.GetClassName(h)
            if target == 'local':
                title_ok, class_ok = title in _TITLES, cls == _GAME_CLASS
            else:
                title_ok, class_ok = profile.matches_title(title), profile.matches_class(cls)
            if gui.IsWindowVisible(h) and title_ok and class_ok and not gui.GetWindow(h, con.GW_OWNER):
                candidates.append(h)
        except gui.error:
            pass
        return True
    gui.EnumWindows(collect, None)
    check(candidates, f'找不到{profile.label}窗口。请打开目标客户端并使用窗口或无边框模式')
    check(len(candidates) == 1, f'检测到多个{profile.label}窗口，无法唯一确认目标，已停止')
    return _identity(candidates[0], target)


def _geometry(hwnd, profile=LOCAL):
    try:
        _, _, w, h = gui.GetClientRect(hwnd)
        x, y = gui.ClientToScreen(hwnd, (0, 0))
        check(w >= profile.min_width and h >= profile.min_height and
              abs(w / h - 16/9) < profile.ratio_tolerance,
              f'{profile.label}画面需铺满 16:9 客户区，最低 {profile.min_width}×{profile.min_height}')
        check(w < 32768 and h < 32768 and w*h <= 34_000_000, '游戏分辨率超出支持范围')
        return x, y, x + w, y + h
    except gui.error as e:
        raise Stop('无法确认游戏客户区') from e


def _crop_client(hwnd, rect, im):
    """WGC includes non-client decorations. Never guess the title bar height."""
    x, y, right, bottom = rect
    client = (right - x, bottom - y)
    if im.size == client:
        return im
    bounds = wt.RECT()
    candidates = []
    if not _dwm.DwmGetWindowAttribute(hwnd, 9, ct.byref(bounds), ct.sizeof(bounds)):
        candidates.append((bounds.left, bounds.top, bounds.right, bounds.bottom))
    candidates.append(gui.GetWindowRect(hwnd))
    for left, top, r, b in candidates:
        if im.size == (r - left, b - top) and left <= x < right <= r and top <= y < bottom <= b:
            return im.crop((x-left, y-top, right-left, bottom-top))
    raise Stop('截图与客户区尺寸不一致，已停止。请检查窗口大小和系统缩放')


@lru_cache(maxsize=1)
def _wgc_module():
    """Use the wheel's native HWND entry point without loading its video stack."""
    path = ROOT / 'capture' / 'windows_capture.pyd'
    check(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == _CAPTURE_SHA256,
          '窗口捕获组件缺失或版本不符，请恢复完整的 capture 目录')
    spec = importlib.util.spec_from_file_location('echo_capture.windows_capture', path)
    check(spec is not None and spec.loader is not None, '无法加载窗口捕获组件')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _Capture:
    """Request a new frame on each read. A cached image never certifies a state change."""
    def __init__(self, hwnd):
        self.hwnd = hwnd
        self._requested = threading.Event()
        self._ready = threading.Event()
        self._closed = threading.Event()
        self._stamp = -1
        self._image = None
        self._error = ''
        self._control = None
        self._requested.set()
        try:
            native = _wgc_module()
            # A non-default frame interval requires a recent Windows 11 build.
            throttle = 80 if sys.getwindowsversion().build >= 26100 else None
            self._session = native.NativeWindowsCapture(
                self._on_frame, self._on_close, cursor_capture=False,
                minimum_update_interval=throttle, window_hwnd=hwnd)
            self._control = self._session.start_free_threaded()
        except Stop:
            raise
        except Exception as e:
            raise Stop('无法启动 Windows 窗口捕获。请使用未最小化的窗口或无边框模式') from e

    def _on_frame(self, mapped, length, width, height, stop, stamp):
        if self._closed.is_set():
            stop[0] = True
            return
        if not self._requested.is_set() or stamp <= self._stamp:
            return
        self._requested.clear()
        try:
            stride = int(mapped.bytes_per_row)
            if width <= 0 or height <= 0 or stride < width*4 or length != stride*height or length > 160_000_000:
                raise ValueError('invalid frame')
            # frombytes returns an owned RGB image, detached from the mapped GPU surface.
            self._image = Image.frombytes('RGB', (width, height), mapped.buffer_view(), 'raw', 'BGRX', stride, 1)
            self._stamp = stamp
        except Exception:
            self._error = '无法读取游戏窗口的有效图像，已停止'
            stop[0] = True
        finally:
            self._ready.set()

    def _on_close(self):
        self._closed.set()
        self._ready.set()

    def take(self, guard):
        deadline = time.monotonic() + 3.5
        while not self._ready.wait(.035):
            guard()
            check(time.monotonic() < deadline, '鸣潮窗口没有产生新画面，已停止。请关闭后台暂停并保持窗口未最小化')
        check(not self._error, self._error)
        check(not self._closed.is_set() and self._image is not None, '鸣潮窗口捕获已中断')
        image, self._image = self._image, None
        self._ready.clear()
        return image

    def request(self):
        self._requested.set()

    def close(self):
        control, self._control = self._control, None
        self._closed.set()
        if control is not None:
            try:
                control.stop()
                control.wait()
            except RuntimeError:
                pass    # The OS may already have torn down the captured window.
        self._session = self._image = None


def _background_only(identity):
    foreground = gui.GetForegroundWindow()
    check(foreground and foreground != identity.hwnd, '鸣潮已在前台，请切到助手或其他窗口后重新检查')
    try:
        check(proc.GetWindowThreadProcessId(foreground)[1] != identity.pid,
              '鸣潮或其对话框已切到前台，后台任务已停止')
    except gui.error as e:
        raise Stop('前台窗口正在切换，已安全停止') from e


def _f8():
    return bool(api.GetAsyncKeyState(con.VK_F8) & 0x8000)


def _elevated(pid):
    """Query the elevation flag only. Unknown is distinct from a standard token."""
    try:
        process = api.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        try:
            token = security.OpenProcessToken(process, 0x0008)  # TOKEN_QUERY
            try:
                return bool(security.GetTokenInformation(token, security.TokenElevation))
            finally:
                token.Close()
        finally:
            process.Close()
    except (OSError, api.error):
        return None


class Window:
    """Scoped capture and strictly targeted messages. Always use as a context manager."""
    def __init__(self, armed, stop, *, navigation_only=False, target='local'):
        self.stop = stop
        self.armed = armed is True
        self.navigation_only = navigation_only
        check(target in profile_keys(), '未知的鸣潮窗口类型，已停止')
        self.target = target
        self.profile = get_profile(target)
        check(not self.armed or self.profile.allow_input,
              '云·鸣潮当前仅支持只读窗口评分，未发送任何输入')
        self._opened = False
        self._abort_reason = '已按 F8 停止'
        self._closed = threading.Event()
        self._abort = threading.Event()
        self._watcher = None
        self._cap = None
        self.stop()
        self._id = _find() if target == 'local' else _find(target)
        self.h, self.pid = self._id.hwnd, self._id.pid
        self.rect = _geometry(self.h) if target == 'local' else _geometry(self.h, self.profile)
        self.guard()

    def __enter__(self):
        self.guard()
        self._watcher = threading.Thread(target=self._watch, name='EchoPilot-F8', daemon=True)
        self._watcher.start()
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        self._closed.set()
        self.armed = False
        if self._cap is not None:
            self._cap.close()
            self._cap = None
        if self._watcher is not None:
            self._watcher.join(timeout=.3)
            self._watcher = None

    def info(self):
        l, t, r, b = self.rect
        return f'{self.profile.label} · {self._id.title} · {r-l}×{b-t} · Windows 窗口捕获（WGC）'

    def status(self):
        """Inspect the verified window without starting WGC or requesting any input."""
        self.guard()
        l, t, r, b = self.rect
        game, pilot = _elevated(self.pid), _elevated(os.getpid())
        try:
            front = gui.GetForegroundWindow()
            background = (proc.GetWindowThreadProcessId(front)[1] != self.pid) if front else None
        except gui.error:
            background = None
        self.guard()
        return dict(width=r-l, height=b-t, background=background, game=game, pilot=pilot)

    def binding(self):
        return (self.h, self.pid, self._id.started, self._id.tid, self.rect)

    def _watch(self):
        while not self._closed.wait(.015):
            if _f8():
                self._abort.set()
                return
            if self.armed:
                try:
                    _background_only(self._id)
                except (Stop, OSError, gui.error):
                    self._abort_reason='鸣潮已切到前台或无法核对焦点，已停止'
                    self._abort.set()
                    return

    def guard(self):
        self.stop()
        check(not self._abort.is_set() and not _f8(), self._abort_reason)
        check(not self._closed.is_set(), '操作窗口已关闭')
        current = _identity(self.h) if self.target == 'local' else _identity(self.h, self.target)
        rect = _geometry(self.h) if self.target == 'local' else _geometry(self.h, self.profile)
        check(self.h == self._id.hwnd and current == self._id and rect == self.rect,
              '游戏进程、窗口或客户区已变化，请重新检查')
        if self.armed:
            _background_only(self._id)

    def wait(self, seconds):
        deadline = time.monotonic() + seconds
        while True:
            self.guard()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return
            self._abort.wait(min(.035, remaining))

    def frame(self):
        from reader import canonical
        self.guard()
        if self._cap is None:
            self._cap = _Capture(self.h)
        else:
            self._cap.request()
        im = self._cap.take(self.guard)
        self.guard()
        im = _crop_client(self.h, self.rect, im)
        lo, hi = im.resize((128, 72)).convert('L').getextrema()
        check(hi >= 65 and hi - lo >= 45,
              f'{self.profile.label}窗口为黑屏或无有效内容，已停止')
        return canonical(im)

    def _emit(self, msg, wparam, lparam):
        check(self.armed, '只读预览禁止发送输入')
        self.guard()
        check(self.h and self._id.hwnd == self.h, '目标窗口不匹配')
        ct.set_last_error(0)
        if not _post(self.h, msg, wparam, lparam):
            code = ct.get_last_error()
            if code == 5:
                raise Stop('Windows 访问被拒绝（5）。游戏与工坊权限可能不同，已停止。可继续只读评分，不会切前台或重试')
            raise Stop(f'游戏未接收后台窗口消息（{code}），已停止。不会切前台或重试')

    def click(self, x, y):
        check(self.profile.allow_input and self.armed and (x, y) in _POINTS,
              '只读预览、云·鸣潮或未知操作，禁止点击')
        if self.navigation_only:
            check(not self._opened and (x, y)==(1718, 987), '试按只允许一次培养页入口操作')
            self._opened = True
        l, t, r, b = self.rect
        px, py = round(x*(r-l)/1920), round(y*(b-t)/1080)
        check(0 <= px < r-l and 0 <= py < b-t, '点击超出客户区')
        packed = px | (py << 16)
        self._emit(con.WM_MOUSEMOVE, 0, packed)
        self.wait(.045)
        self._emit(con.WM_LBUTTONDOWN, con.MK_LBUTTON, packed)
        self._emit(con.WM_LBUTTONUP, 0, packed)
        self.wait(.54)

    def key(self, key):
        check(self.profile.allow_input and self.armed and not self.navigation_only and key in _KEYS,
              '只读预览、云·鸣潮或未知操作，禁止按键')
        code = api.MapVirtualKey(key, 0)
        check(0 < code <= 255, '未知按键扫描码')
        param = 1 | (code << 16)
        self._emit(con.WM_KEYDOWN, key, param)
        self._emit(con.WM_KEYUP, key, param | 0xC0000000)
        self.wait(.65)
