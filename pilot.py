import os, time, traceback, datetime
from core import *
from reader import Reader, canonical, marks
from session import Window, Session, dpi, api
from PIL import Image
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter.scrolledtext import ScrolledText

INK='#122b36'; TEAL='#006e64'; PALE='#e2f4ee'; BG='#f0f4f5'; GRAY='#536873'; RED='#9e3d27'
GROUP={'qq_bot':'XutheringWavesUID','wuwa_echo_tool':'Wuwa Echo Tool','linear':'线性权重','mc_boost_assistant':'漂泊者强化助手'}
DEFAULT=next(i for i,p in enumerate(PRESETS) if p['name']=='心' and p['variant']=='4C 暴击/暴击伤害' and p['scoring']=='qq_bot')
def showname(i):
    p=PRESETS[i]
    return f"{p['name']}   /   {p['variant']}   ·   {GROUP.get(p['scoring'],p['scoring'])}"
def render(rows,r):
    return f"{LABEL[r['decision']]}   ·   当前 {r['preview']['score']:.2f} 分   ·   达标率 {r['current_probability']:.2%}\n{describe(rows)}"

class App:
    def __init__(self,root):
        self.root=root
        root.title('声骸助手   /   Echo Pilot     1.0')
        root.configure(bg=BG)
        root.option_add('*Font',('Microsoft YaHei UI',10))
        self.busy=False
        self.q=queue.Queue()
        self.cancel=threading.Event()
        self.reader=None
        self.last=None
        self.job=None
        self.buttons=[]
        self.locked=[]
        self.file=ROOT/'运行记录.txt'
        self.vars={k:tk.StringVar(root,value=v) for k,v in dict(query='心',target='35',pieces='1',tuners='50',xp='143000').items()}
        self.tag=tk.BooleanVar(root,False)
        style=ttk.Style()
        style.theme_use('clam')
        style.configure('TCombobox',padding=5,arrowsize=15,fieldbackground='white')
        style.map('TCombobox',fieldbackground=[('readonly','white')],foreground=[('readonly',INK)])
        root.columnconfigure(0,weight=1)
        root.rowconfigure(1,weight=1)
        top=tk.Frame(root,bg=INK,padx=22,pady=14);top.grid(sticky='ew')
        self.label(top,'声骸助手',17,'white',True).pack(side='left')
        self.label(top,'    ECHO PILOT    /    本地强化策略',10,'#9adbc8').pack(side='left')
        self.label(top,'F8  紧急停止',11,'#ffda9e',True).pack(side='right')
        body=tk.Frame(root,bg=BG,padx=16,pady=12);body.grid(row=1,column=0,sticky='nsew')
        body.columnconfigure(0,weight=5);body.columnconfigure(1,weight=6);body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg='white',padx=16,pady=14);left.grid(row=0,column=0,sticky='nsew',padx=(0,7))
        right=tk.Frame(body,bg='white',padx=16,pady=14);right.grid(row=0,column=1,sticky='nsew',padx=(7,0))
        self.label(left,'01   选择角色与主词条',12,INK,True).pack(anchor='w')
        f=self.row(left)
        self.entry(f,'query','搜索角色',13)
        self.entry(f,'target','目标总分',9)
        self.pick=ttk.Combobox(left,state='readonly',width=39)
        self.pick.pack(fill='x',pady=(0,4))
        self.locked.append(self.pick)
        self.pick.bind('<<ComboboxSelected>>',self.selected)
        self.hint=self.label(left,'',9,GRAY);self.hint.pack(anchor='w')
        self.filter()
        self.vars['query'].trace_add('write',lambda *_: self.filter())
        self.button(left,'计算空胚成本',lambda:self.start('empty')).pack(fill='x',pady=(10,14))
        self.label(left,'02   单轮预算',12,INK,True).pack(anchor='w')
        f=self.row(left)
        for k,title,width in [('pieces','胚子数',5),('tuners','调谐器',7),('xp','估算经验',9)]:self.entry(f,k,title,width)
        tag=tk.Checkbutton(left,text='不达标时按 Z 标弃（不会分解）',variable=self.tag,bg='white',fg=INK,activebackground='white',highlightthickness=0)
        tag.pack(anchor='w');self.locked.append(tag)
        self.label(left,'达标时按 C 锁定并停机。经验按阶段估算。',9,GRAY).pack(anchor='w',pady=(1,10))
        self.button(left,'检查背包  ·  只读',lambda:self.start('check')).pack(fill='x',pady=(0,6))
        self.live=self.button(left,'开始自动强化…',lambda:self.start('run'),RED,'white')
        self.live.pack(fill='x')
        self.label(left,'先检查背包，再确认本轮投入。',9,RED).pack(anchor='w',pady=(5,0))
        self.label(right,'只读预览',12,INK,True).pack(anchor='w')
        f=self.row(right)
        for title,action in [('视频示例',lambda:self.start('demo')),('打开截图',self.image),('读取游戏',lambda:self.start('screen'))]:
            self.button(f,title,action).pack(side='left',expand=True,fill='x',padx=2)
        card=tk.Frame(right,bg=PALE,padx=12,pady=10);card.pack(fill='x',pady=(0,10))
        self.head=self.label(card,'等待识别',14,TEAL,True);self.head.pack(anchor='w')
        self.info=self.label(card,'选择截图或使用内置示例。',10,INK)
        self.info.configure(wraplength=355,justify='left')
        self.info.pack(anchor='w',fill='x',pady=(4,0))
        card.bind('<Configure>',lambda e:self.info.configure(wraplength=max(180,e.width-28)))
        f=self.row(right)
        self.label(f,'运行记录',11,INK,True).pack(side='left')
        self.state=self.label(f,'就绪',9,TEAL);self.state.pack(side='right')
        self.logbox=ScrolledText(right,bg='#f5f8f9',fg=INK,relief='flat',font=('Microsoft YaHei UI',9),wrap='char',width=42,height=8,padx=8,pady=8,state='disabled')
        self.logbox.pack(fill='both',expand=True)
        tk.Button(right,text='停止当前任务   F8',relief='flat',bg=INK,fg='white',command=self.cancel.set,cursor='hand2',pady=6).pack(fill='x',pady=(10,0))
        self.write('默认只读。识别游戏时，请在倒计时内切回前台。自动操作仅适用于简中 16:9 的新版界面。',False)
        self.live.config(state='disabled')
        root.protocol('WM_DELETE_WINDOW',self.quit)
        root.after(40,self.poll)
        root.update_idletasks()
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        w,h=root.winfo_reqwidth(),root.winfo_reqheight()
        if h>sh-80 or w>sw-40:
            root.tk.call('tk','scaling',max(1.,float(root.tk.call('tk','scaling'))*min((sh-80)/h,(sw-40)/w)))
        root.minsize(min(w,sw-45),min(h,sh-80))
    def label(self,p,t,sz,c,b=False):
        return tk.Label(p,text=t,bg=p['bg'],fg=c,font=('Microsoft YaHei UI',sz,'bold' if b else 'normal'),anchor='w')
    def row(self,p):
        f=tk.Frame(p,bg='white');f.pack(fill='x',pady=(6,10));return f
    def button(self,p,t,fn,bg=PALE,fg=TEAL):
        b=tk.Button(p,text=t,command=fn,relief='flat',fg=fg,bg=bg,activebackground='#bfe7dd',cursor='hand2',pady=5,disabledforeground='#a9b4b6')
        self.buttons.append(b);return b
    def entry(self,p,k,title,width):
        f=tk.Frame(p,bg='white');f.pack(side='left',padx=3,expand=True,fill='x')
        self.label(f,title,9,GRAY).pack(anchor='w')
        e=tk.Entry(f,textvariable=self.vars[k],width=width,bg=BG,relief='flat',fg=INK,highlightthickness=1,highlightbackground='#dfebee')
        e.pack(fill='x',ipady=5);self.locked.append(e)
    def filter(self):
        q=self.vars['query'].get().strip().lower()
        self.indices=sorted((i for i in range(len(PRESETS)) if q in showname(i).lower()),key=lambda i:(PRESETS[i]['name']!=q,i!=DEFAULT,showname(i)))
        self.pick['values']=[showname(i) for i in self.indices]
        if self.indices:self.pick.current(0);self.selected()
        else:self.pick.set('');self.hint.config(text='无匹配项，请缩短搜索词')
    def selected(self,*a):
        if self.pick.current()<0:return
        p=PRESETS[self.indices[self.pick.current()]]
        self.vars['target'].set(f"{p['config']['target']:g}")
        self.hint.config(text=f"{len(self.indices)} 项可选   ·   满分 {p['config']['max_score']:g}   ·   优先节省调谐器")
    def image(self):
        p=filedialog.askopenfilename(title='选择完整游戏客户区截图',filetypes=[('截图','*.png *.jpg *.jpeg *.bmp *.webp')])
        if p:self.start('file',p)
    def write(self,msg,save=True):
        line=time.strftime('%H:%M:%S')+'  '+str(msg)+'\n'
        self.logbox.config(state='normal');self.logbox.insert('end',line);self.logbox.see('end');self.logbox.config(state='disabled')
        if save:
            try:
                if self.file.exists() and self.file.stat().st_size>2000000:self.file.replace(ROOT/'上次记录.txt')
                with self.file.open('a',encoding='utf8') as f:f.write(str(datetime.date.today())+' '+line)
            except OSError:pass
    def toggle(self,locked):
        self.busy=locked
        for b in self.buttons+self.locked:b.configure(state='disabled' if locked else ('readonly' if b==self.pick else 'normal'))
        self.live.configure(state='normal' if not locked and self.last else 'disabled')
        self.state.config(text='处理中' if locked else '就绪')
    def start(self,mode,path=None):
        if self.busy:return
        try:
            if mode=='demo':p=PRESETS[DEFAULT];cfg=dict(p['config'])
            else:
                check(self.pick.current()>=0,'请选择一个角色预设')
                p=PRESETS[self.indices[self.pick.current()]]
                cfg=dict(p['config'],target=float(self.vars['target'].get()))
                check(0<cfg['target']<=cfg['max_score'],'目标分数超出范围')
            budget=None
            if mode in ('check','run'):
                budget=Budget(*(int(self.vars[k].get()) for k in ('pieces','tuners','xp')))
                check(1<=budget.pieces<=999 and 10<=budget.tuners<=999999 and 4500<=budget.xp<=999999999,'预算需至少 1 件、10 调谐器和 4500 经验。最多 999 件。')
            tag=self.tag.get()
            ticket=self.last
            if mode=='run':
                check(ticket and time.monotonic()-ticket[0]<180,'请在最近三分钟内完成一次背包检查')
                msg=(f"角色：{self.pick.get()}\n目标：{cfg['target']:g} 分\n上限：{budget.pieces} 件，{budget.tuners} 调谐器，约 {budget.xp:,} 经验\n"
                     f"失败：{'按 Z 标弃' if tag else '不标弃'}　达标：按 C 锁定后停止\n\n"
                     "会向前台游戏发送鼠标和按键，消耗材料，可能违反游戏规则或导致账号受罚。请确认已筛好套装与主词条、等级升序、只投经验材料、开启阶段放入和同步调谐。助手不会核对筛选条件或库存。继续吗？")
                if not messagebox.askyesno('确认本轮自动操作',msg,default='no',icon='warning'):return
            if mode in ('check','run'):self.last=None
        except (ValueError,Stop) as e:
            self.write(str(e) if isinstance(e,Stop) else '请填写有效的目标和整数预算');return
        self.cancel.clear();self.toggle(True)
        self.head.config(text='准备中');self.info.config(text='正在载入策略…')
        self.write(f"{p['name']} / {p['variant']} · {GROUP[p['scoring']]} · 目标 {cfg['target']:g} 分")
        self.job=threading.Thread(target=self.worker,args=(mode,path,cfg,budget,tag,ticket),daemon=True)
        self.job.start()
    def worker(self,mode,path,cfg,budget,tag,ticket):
        solver=None
        def post(what,*args):self.q.put((what,args))
        def log(s):post('log',s)
        def stop():check(not self.cancel.is_set(),'任务已停止')
        def show(rows,r):
            log(render(rows,r))
            a=r['resources']
            post('card',LABEL[r['decision']],f"当前 {r['preview']['score']:.2f} 分   ·   达标率 {r['current_probability']:.2%}\n{describe(rows)}\n预计每件达标消耗 {a['echoes']:.1f} 个胚子、{a['tuners']:.1f} 个调谐器")
        try:
            solver=Solver(cfg,stop)
            baseline=solver.solve(())
            if mode=='empty':show((),baseline);return
            if mode=='demo':
                log('视频示例使用固定预设「心 / 4C 双暴」与 35 分目标')
                for rows in DEMO:show(rows,solver.solve(rows))
                return
            if self.reader is None:self.reader=Reader()
            r=self.reader
            if mode=='file':
                with Image.open(path) as im:rows=r.preview(canonical(im))
                show(rows,solver.solve(rows));return
            for sec in range(6,0,-1):
                post('card',f'{sec} 秒后读取游戏','请切回鸣潮并保持前台。不需要点击。F8 停止。')
                self.cancel.wait(1);stop()
            w=Window(mode=='run',stop)
            session=Session(w,r,solver,budget,log,show,tag)
            if mode=='screen':
                rows=session.stable(r.preview);show(rows,solver.solve(rows));return
            session.stable(session.bag)
            if mode=='check':
                check(session.stable(r.zero),'请选中零级声骸，确认等级升序并回到列表首格')
                post('ticket',(time.monotonic(),w.h,w.pid,w.rect))
                post('card','背包检查通过','已确认零级胚子和等级排序。请自行核对筛选条件、升序和材料设置。三分钟内可确认启动。')
                log('只读检查完成，没有发送按键或点击');return
            check(ticket and ticket[1:]==(w.h,w.pid,w.rect) and time.monotonic()-ticket[0]<180,'窗口改变或检查已过期，请重新检查背包')
            check(session.stable(r.zero),'请重新选中首个零级胚子')
            session.run()
        except Exception as e:
            post('card','已停止',str(e));log('已停止  '+str(e))
        finally:
            if solver:
                try:solver.close()
                except Exception:pass
            if mode=='run':log('本轮预留统计  '+str(budget))
            post('done')
    def poll(self):
        if self.busy and api.GetAsyncKeyState(0x77)&0x8000:self.cancel.set()
        while not self.q.empty():
            k,a=self.q.get()
            if k=='done':self.toggle(False)
            if k=='log':self.write(*a)
            if k=='card':self.head.config(text=a[0]);self.info.config(text=a[1])
            if k=='ticket':self.last=a[0]
        self.root.after(30,self.poll)
    def quit(self):
        self.cancel.set()
        if self.busy:self.root.after(100,self.quit)
        else:self.root.destroy()

def main():
    dpi()
    if len(sys.argv)>1 and sys.argv[1]=='--verify':
        result=[]
        try:
            r=Reader()
            s=Solver(PRESETS[DEFAULT]['config'],lambda:None)
            for row in DEMO:
                result.append(render(row,s.solve(row)))
            for path in sys.argv[2:]:
                with Image.open(path) as im:
                    rows=r.preview(canonical(im))
                    result.append(render(rows,s.solve(rows)))
            s.close()
            ui=tk.Tk();ui.withdraw();app=App(ui);ui.update_idletasks()
            result.append(f'UI {ui.winfo_reqwidth()}×{ui.winfo_reqheight()} / {app.pick.get()}')
            ui.destroy()
        except Exception:result.append(traceback.format_exc())
        (ROOT/'自检结果.txt').write_text('\n'.join(result),encoding='utf8')
        return
    root=tk.Tk();App(root);root.mainloop()

if __name__=='__main__':main()

