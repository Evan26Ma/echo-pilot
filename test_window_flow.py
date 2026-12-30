"""Live WGC/Win32 integration test, targeting the process's private test windows only.
Use local label charts and, optionally, a public bag fixture.
No client, desktop capture, foreground input, or user library is used.
"""
from pathlib import Path
import os, tempfile, unittest
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont, ImageWin
import win32api as api
import win32gui as gui
import win32con as con
from test_window_native import Pair, _CLASS, _TITLE, _EVENTS
from test_session import FIX, SET, ECHO
from core import Stop, ROOT
from reader import Reader, canonical
from backend import App
import window_io as io

FONT=Path(os.environ['WINDIR'])/'Fonts/msyh.ttc'

def chart(kind,name=ECHO):
    """Only isolated labels and marks for the OCR regions, no game artwork."""
    im=Image.new('RGB',(1920,1080),'#151a20')
    draw=ImageDraw.Draw(im)
    def label(x,y,s,sz=24):
        draw.text((x,y),s,font=ImageFont.truetype(str(FONT),sz),fill='white',anchor='lm')
    label(114,70,'声骸强化',25)
    label(210,160,name,29)
    label(210,214,{0:'+0',1:'+0  +5',2:'+5',3:'+0  +10'}[kind],22)
    label(255,273,'攻击')
    label(255,316,'生命')
    label(568,316,'820' if kind==2 else '456')
    draw.rectangle((538,157,556,175),fill='white')
    draw.rectangle((634,162,649,174),fill='white')
    draw.rectangle((636,154,644,157),fill='white')
    if kind==2:
        label(257,360,'暴击',22)
        label(586,360,'9.9%',22)
        label(257,403,'强化至+10',22)
    else:
        label(257,360,'强化至+5',22)
    label(475,700,'阶段放入')
    label(347,990,'强化并调谐',26)
    return im

class Labels(Pair):
    def __init__(self,name=ECHO,bag=None):
        super().__init__()
        self.index=-1
        self.errors=[]
        self.charts={n:ImageWin.Dib(chart(n,name)) for n in range(4)}
        if bag is None:
            with Image.open(FIX/'echo_enhance.png') as src:
                bag=canonical(src)
        self.charts[-1]=ImageWin.Dib(bag)
    def _proc(self,h,msg,wp,lp):
        if msg==con.WM_PAINT and self.handles and h==self.handles[0]:
            dc,state=gui.BeginPaint(h)
            try:
                self.paints+=1
                self.charts[self.index].draw(ImageWin.HDC(dc),(0,0,1920,1080))
                gui.FillRect(dc,(0,0,8+self.paints%4,8),gui.GetStockObject(con.WHITE_BRUSH))
            finally:gui.EndPaint(h,state)
            return 0
        if msg==con.WM_LBUTTONUP:
            pos=(lp&65535,(lp>>16)&65535)
            step={(-1,(1718,987)):0,(0,(526,699)):1,(1,(433,990)):2}.get((self.index,pos))
            if step is None:self.errors.append((self.index,pos))
            else:self.index=step
        if msg==con.WM_KEYUP and wp!=27:self.errors.append(wp)
        return super()._proc(h,msg,wp,lp)

@unittest.skipUnless(FONT.is_file(),'需要微软雅黑')
class TestBoundWorkflow(unittest.TestCase):
    def test_anna_window(self):
        from test_anna import SONATA,labels
        self.exercise('1213','莳植熊蜂',SONATA,labels('bag','莳植熊蜂',1,'攻击'))

    @unittest.skipUnless((FIX/'echo_enhance.png').is_file(),'需要公开背包样图')
    def test_bound_workflow(self):
        self.exercise('1210',ECHO,SET)

    def exercise(self,role,name,sonata,bag=None):
        io.dpi()
        pre=dict(plan=dict(role=role,team=0,slot=3,cost=1,main='攻击',target=35,scheme='xw',objective='tuner'),
                 sonata=sonata,pieces=1,tuners=10,xp=4500,ready=True,tag=False)
        def only_test_windows():
            original=io._identity(pair.handles[0])
            if original.pid!=os.getpid() or original.cls!=_CLASS or original.title!=_TITLE:raise AssertionError('private test target missing')
            return original
        folder=ROOT/'diagnostics'
        folder.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=folder) as tmp, Labels(name,bag) as pair, patch.multiple(io,
                _GAME_CLASS=_CLASS,_TITLES=(_TITLE,),_PROGRAMS=(os.path.basename(api.GetModuleFileName(0)).lower(),),_find=only_test_windows):
            h=pair.handles[0]
            gui.SetWindowPos(h,con.HWND_BOTTOM,api.GetSystemMetrics(con.SM_XVIRTUALSCREEN)-1918,0,1920,1080,
                              con.SWP_NOACTIVATE|con.SWP_SHOWWINDOW)
            output=[]
            app=App(Path(tmp),output.append)
            try:
                item,=app.handle('capture',{})['items']
                self.assertEqual((item['name'],item['main'],item['set'],item['rows']),(name,'攻击',sonata,()))
                scope=dict(plan=pre['plan'],sonata=sonata,openOnly=True)
                read=app.handle('preflight',scope)
                self.assertEqual((read['name'],read['cost'],read['set']),(name,1,sonata))
                self.assertEqual((read['pieces'],read['tuners'],read['xp']),(0,0,0))
                with self.assertRaisesRegex(Stop,'试按'):
                    app.handle('start',dict(token=read['token'],spend=True))
                read=app.handle('preflight',scope)
                self.assertFalse(pair.events)
                trial=dict(token=read['token'],openOnly=True)
                self.assertEqual(app.handle('tryInput',trial)['name'],name)
                with self.assertRaises(Stop):app.handle('tryInput',trial)
                self.assertEqual([e[1] for e in pair.events],list(_EVENTS[:3]))
                self.assertEqual(pair.index,0)
                pair.index=-1
                read=app.handle('preflight',pre)
                spend=dict(token=read['token'],spend=True)
                app.handle('start',spend)
                with self.assertRaises(Stop):app.handle('start',spend)
                self.assertEqual(pair.index,2)
                self.assertFalse(pair.errors)
                self.assertEqual(sum(e[1]==con.WM_LBUTTONUP for e in pair.events),4)
                self.assertTrue(all(e[0]==h and e[4] not in pair.handles for e in pair.events))
                self.assertEqual([e['rows'] for e in output if 'rows' in e],[((0,99),)])
                self.assertEqual([(e['name'],e['sonata']) for e in output if 'rows' in e],[(name,sonata)])
                self.assertEqual((output[-1]['pieces'],output[-1]['tuners'],output[-1]['xp']),(1,10,4500))
                print('WGC + OCR + original solver + budget OK. One navigation-only trial, one simulated +5, no decoy input.')
            finally:app.free()

if __name__=='__main__':unittest.main(verbosity=2)
