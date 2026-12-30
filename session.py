"""Game interaction is isolated here. Preview and tests never arm a controller."""
import ctypes, time, os, re
from PIL import ImageGrab
import win32gui as gui, win32api as api, win32process as proc, win32con as con
from core import *
from reader import canonical, marks

def dpi():
    try:ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:pass

def get_game(h):
    check(h and gui.IsWindow(h) and gui.IsWindowVisible(h) and not gui.IsIconic(h),'请把游戏切到前台')
    check(gui.GetWindowText(h).strip() in ('鸣潮','Wuthering Waves'),'前台窗口不是鸣潮')
    pid=proc.GetWindowThreadProcessId(h)[1]
    handle=api.OpenProcess(0x1000,False,pid)
    try:
        buf=ctypes.create_unicode_buffer(32768)
        size=ctypes.c_ulong(len(buf))
        check(ctypes.windll.kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(int(handle)),0,buf,ctypes.byref(size)),'无法确认游戏程序')
        check(os.path.basename(buf.value).lower() in ('client-win64-shipping.exe','wuthering waves.exe'),'未匹配鸣潮进程')
    finally:handle.Close()
    return pid

class Window:
    def __init__(self,armed,stop):
        self.armed=armed
        self.stop=stop
        self.h=gui.GetForegroundWindow()
        self.pid=get_game(self.h)
        self.rect=self.geometry()
        self.guard()
    def geometry(self):
        _,_,w,h=gui.GetClientRect(self.h)
        x,y=gui.ClientToScreen(self.h,(0,0))
        return x,y,x+w,y+h
    def guard(self):
        self.stop()
        check(gui.GetForegroundWindow()==self.h and gui.IsWindow(self.h) and not gui.IsIconic(self.h) and
              proc.GetWindowThreadProcessId(self.h)[1]==self.pid and self.geometry()==self.rect,
              '游戏失去焦点或窗口改变，已停止')
        check(not any(api.GetAsyncKeyState(k)&0x8000 for k in (16,17,18,91,92,1,2)), '检测到鼠标按键或修饰键，已停止')
    def wait(self,t):
        until=time.monotonic()+t
        while time.monotonic()<until:
            self.guard()
            time.sleep(.035)
        self.guard()
    def frame(self):
        self.guard()
        im=ImageGrab.grab(bbox=self.rect,all_screens=True,include_layered_windows=True)
        self.guard()
        return canonical(im)
    def click(self,x,y):
        check(self.armed,'预览模式禁止发送输入')
        self.guard()
        l,t,r,b=self.rect
        pos=(round(l+x*(r-l)/1920),round(t+y*(b-t)/1080))
        check(gui.WindowFromPoint(pos)==self.h,'点击区域被遮挡')
        api.SetCursorPos(pos)
        self.wait(.08)
        check(gui.WindowFromPoint(pos)==self.h and api.GetCursorPos()==pos,'鼠标被移动或遮挡')
        api.mouse_event(con.MOUSEEVENTF_LEFTDOWN,0,0,0,0)
        try:time.sleep(.045)
        finally:api.mouse_event(con.MOUSEEVENTF_LEFTUP,0,0,0,0)
        self.wait(.56)
    def key(self,key):
        check(self.armed and key in (27,67,90),'预览或未知按键')
        self.guard()
        api.keybd_event(key,0,0,0)
        try:time.sleep(.065)
        finally:api.keybd_event(key,0,con.KEYEVENTF_KEYUP,0)
        self.wait(.68)

class Session:
    def __init__(self,w,ocr,solver,budget,log,show,tag=False):
        self.w=w
        self.r=ocr
        self.s=solver
        self.b=budget
        self.log=log
        self.show=show
        self.tag=tag
        self.name=None
    def stable(self,read):
        a=read(self.w.frame())
        self.w.wait(.2)
        b=read(self.w.frame())
        check(a==b,'连续两次画面识别不一致，已停止')
        return a
    def bag(self,im):
        check(self.r.bag(im),'请从背包的声骸筛选列表开始')
        sort=self.r.text(im,(285,961,580,1012))
        check('等级' in sort,'请按等级排序，零级声骸放在最前')
        return sort
    def select(self):
        self.stable(self.bag)
        self.w.click(264,211)
        if not self.r.zero(self.w.frame()):
            self.log('重新定位列表顶部')
            for _ in range(2):
                self.bag(self.w.frame())
                self.w.click(645,986)
            self.bag(self.w.frame())
            self.w.click(264,211)
        check(self.stable(self.r.zero),'未找到可确认的零级胚子，结束')
        self.w.click(1718,987)
        self.w.wait(.5)
        self.name=None
        now=self.stable(self.inspect)
        check(not now[1] and now[2]==(False,False),'首件不是未锁定、未标弃的零级胚子')
        self.name=now[0]
        self.log(f'选中 {self.name}　{self.b}')
    def identity(self,im):
        check(self.r.header(im),'不在声骸强化页或被弹窗遮挡')
        name=self.r.text(im,(201,133,471,190)).strip('·.。')
        check(re.search('[一-龥]',name) and (not self.name or self.name==name),'名称不清或声骸已切换')
        return name
    def inspect(self,im):
        name=self.identity(im)
        level=self.r.level(im)
        rows=self.r.rows(im)
        check(level==5*len(rows),'等级与副词条数不符，可能未同步调谐')
        return name,rows,marks(im)
    def require(self,im,rows):
        _,current,state=self.inspect(im)
        check(current==rows and state==(False,False),'声骸或标记已改变，已停止')
        return True
    def staged(self,im,n):
        self.identity(im)
        check(marks(im)==(False,False),'已锁定或已标弃')
        check(self.r.target(im,n),f'未能确认 +{5*n} → +{5*n+5}，已停止，未点击强化')
        btn=self.r.text(im,(321,961,546,1019))
        check(btn=='强化并调谐',f'请开启「强化并调谐」，当前读到「{btn or "不清晰"}」')
        return btn
    def advance(self,rows):
        n=len(rows)
        self.b.allow(n)
        def ready(im):
            self.require(im,rows)
            check(self.r.text(im,(464,675,602,725))=='阶段放入','请先开启「阶段放入」并清空已选材料')
            return True
        self.stable(ready)
        self.w.click(526,699)
        self.stable(lambda im:self.staged(im,n))
        self.b.reserve(n)
        self.log(f'预留 +{n*5+5}　{self.b}')
        self.w.click(433,990)
        self.w.wait(1.25)
        for _ in range(3):
            im=self.w.frame()
            if self.r.header(im):break
            title=self.r.text(im,(830,260,1090,330))
            back=self.r.text(im,(825,900,1095,965))
            check(title in ('调谐成功','升级成功','强化成功') and back=='点击任意位置返回','出现未确认的弹窗或动画，请手动处理。不会自动重试扣费。')
            self.w.click(954,927)
            self.w.wait(.56)
        _,new,state=self.stable(self.inspect)
        check(state==(False,False),'声骸标记意外改变')
        progress(rows,new)
        return new
    def finish_item(self,rows,keep):
        if keep or self.tag:
            self.stable(lambda im:self.require(im,rows))
            self.w.key(67 if keep else 90)
            _,same,state=self.stable(self.inspect)
            check(same==rows and state==(keep,not keep),'标记状态未通过复核，已停止，不重复发送按键')
            self.log('已锁定，达到目标后停止' if keep else '已标记弃置，不执行分解')
        else:self.log('停止投入，未标弃')
        if keep:return
        self.w.key(27)
        self.w.wait(.55)
    def run(self):
        blank=self.s.solve(())
        check(blank['decision']=='upgrade','空胚不建议继续，请调整目标')
        while self.b.count<self.b.pieces:
            self.b.begin()
            self.select()
            rows=()
            for step in range(5):
                rows=self.advance(rows)
                result=self.s.solve(rows)
                self.show(rows,result)
                d=result['decision']
                if d=='upgrade':continue
                check(d!='keep' or len(rows)==5,'提前出现保留建议，暂停人工复核')
                self.finish_item(rows,d=='keep')
                if d=='keep':return
                break
        self.log('已完成本轮数量上限')

