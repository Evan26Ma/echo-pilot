"""Echo Pilot desktop companion. UTF-8 JSON Lines over two private inherited pipes."""
import base64, gc, io, json, os, queue, secrets, sys, threading, time, traceback
from core import ROOT, STATS, Solver, Stop, Budget, BudgetLimit, check, validate
from rating import ROLES, FIRST, SETS, MAINS, ROLL, build_roles, source, config, finish_result, as_summary, echo_catalog
from vault import Vault, short, clean_plan, make_card, MAX_LIBRARY_BYTES, OWNERS

TEST='--test' in sys.argv
MAX_IMAGE=20*1024*1024
WINDOW_TARGETS=frozenset(('local','cloud'))

def window_target(d):
    target=d.get('windowTarget','local')
    check(type(target)==str and target in WINDOW_TARGETS,'未知的鸣潮窗口类型')
    return target

def window_kwargs(target):
    # Keep the local call shape compatible with the test double and older host
    # builds.  The cloud profile is explicit because it changes identity rules.
    return {} if target=='local' else {'target':target}

def integer(x,lo,hi,label):
    check(type(x)==int and lo<=x<=hi,f'{label}应在 {lo} 至 {hi} 之间')
    return x

def automation_limits(d,plans):
    """Resolve the exact slot and a single sonata before attempting to open a game window."""
    target=window_target(d)
    p=clean_plan(d['plan'],plans)
    conf,matched=config(p)
    check(matched,'该主词条没有匹配角色的权重，只能单独评分')
    team=plans[p['role']]['teams'][p['team']]
    ix=p['slot']
    check(p['cost']==team['slots'][ix][0] and p['main'] in team['options'][ix],
          '当前槽位与所选 COST 或主词条不符，请回配装页选择要强化的槽位')
    selected=d.get('sonata')
    check(selected and selected in team['slotSets'][ix],'请选择与当前首位和槽位相符的合鸣套装')
    if 'openOnly' in d:
        check(d['openOnly'] is True and set(d).issubset({'openOnly','plan','sonata','windowTarget'}),
              '试按检查不能携带预算、材料确认或标记选项')
        return p,conf,selected,None,False
    check(target=='local','云·鸣潮当前仅支持只读窗口评分，不能进入强化流程')
    pieces=integer(d.get('pieces'),1,100,'件数')
    tuners=integer(d.get('tuners'),10,5000,'调谐器')
    xp=integer(d.get('xp'),4500,14300000,'总经验')
    check(d.get('ready') is True,'请确认游戏内筛选与材料设置')
    return p,conf,selected,Budget(pieces,tuners,xp),d.get('tag') is True

def import_batch(txt,plans=None):
    check(type(txt)==str and len(txt.encode())<=MAX_LIBRARY_BYTES,'文本超过 16 MB')
    try:
        obj=json.loads(txt.lstrip('\ufeff')) if txt.lstrip('\ufeff \t\n\r').startswith('{') else None
    except ValueError: obj=None
    if isinstance(obj,dict) and (obj.get('format')=='EchoPilot/2' or (obj.get('version')==2 and 'cards' in obj)):
        items=obj.get('items') if obj.get('format')=='EchoPilot/2' else obj.get('cards')
        check(isinstance(items,list) and 1<=len(items)<=5000,'备份文件件数异常')
        converted=[]
        plans=plans or source('plans')
        for x in items:
            x=make_card(x,plans)
            p=x['plan']
            rows=validate(x['item']['rows']); original=x['item'].get('score')
            check(rows or original is not None,'备份中发现空记录')
            it=x['item']
            converted.append(dict(cost=p['cost'],main=p['main'],name=short(it.get('name')),role=short(it.get('role')) or ROLES[p['role']]['name'],
                 set=short(it.get('set')),note=short(it.get('note'),120),rows=rows,score=original,source=short(it.get('source')) or '本地备份',
                 owner=it['owner'],label=it['label'],warnings=[],raw='',plan=p))
        return converted
    from imports import parse_text
    return parse_text(txt)

def game_image(r,im):
    from reader import canonical
    from session import read_meta
    im=canonical(im)
    rows=r.preview(im)
    try: meta=read_meta(r,im)
    except Stop:meta={}
    known=meta.get('cost') in MAINS and bool(meta.get('main'))
    return dict(rows=rows,cost=meta.get('cost'),main=meta.get('main',''),name=meta.get('name',''),
                role='',set=meta.get('set',''),score=None,source='鸣潮截图',raw='',
                warnings=[] if known else ['截图的 COST 或主词条不清晰，请核对后再评分。'])

def import_image(encoded,reader,kind):
    from PIL import Image, ImageOps
    from imports import parse_image
    check(isinstance(encoded,str) and len(encoded)<28*1024**2,'图片太大，请裁剪后导入')
    blob=base64.b64decode(encoded,validate=True)
    check(len(blob)<=MAX_IMAGE,'图片超过 20 MB')
    with Image.open(io.BytesIO(blob),formats=('PNG','JPEG','WEBP','BMP')) as src:
        check(100<=src.width<=24000 and 80<=src.height<=24000 and src.height*src.width<=30000000,'请使用 3000 万像素以内的清晰截图')
        im=ImageOps.exif_transpose(src).convert('RGB')
    if kind=='game':return [game_image(reader,im)]
    if kind!='card' and im.width>=1280 and abs(im.width/im.height-16/9)<.012:
        try:return [game_image(reader,im)]
        except Stop:
            from reader import canonical
            view=canonical(im)
            if reader.header(view) or reader.bag(view):raise
    return parse_image(im,reader)

class App:
    def __init__(self,store,emit,test=False):
        self.plans=source('plans')
        self.vault=Vault(store,self.plans)
        self.emit=emit
        self.cancel=threading.Event()
        self.die=threading.Event()
        self.reader=None
        self.solver=None
        self.ticket=None
        self.test=test
        self.busy=False
        self.at=time.monotonic()
        self.history=store/'强化记录.jsonl'
    def free(self):
        if self.solver:
            self.solver.close();self.solver=None
        if self.reader:
            self.reader=None;gc.collect()
    def stop(self):
        check(not self.cancel.is_set() and not self.die.is_set(),'操作已停止')
    def open_ocr(self):
        if self.reader is None:
            from reader import Reader
            self.reader=Reader()
        self.stop()
        return self.reader
    def open_solver(self,conf):
        if not self.solver or self.solver.p.poll() is not None:
            self.solver=Solver(conf,self.stop)
        self.solver.config=conf
        return self.solver
    def score(self,p,rows):
        conf,matched=config(p)
        rows=validate(rows)
        try: result=self.open_solver(conf).solve(rows)
        except Exception:
            self.free()
            raise
        return finish_result(result,conf,rows,matched)
    def bootstrap(self):
        return dict(roles=build_roles(),stats=STATS,mains=MAINS,rolls=ROLL,plans=self.plans,sets=SETS,first=FIRST,
                    echoes=echo_catalog(),prefs=self.vault.prefs,library=self.vault.cards,groups=self.vault.groups,
                    notice=self.vault.notice,test=self.test)
    def slot_spec(self,p,sonata):
        t=self.plans[p['role']]['teams'][p['team']]
        return dict(cost=p['cost'],main=p['main'],sets=[sonata],lead=t['first'],primary=p['slot']==t['lead'])
    def prepare(self,d):
        check(not self.test,'自检禁止访问真实游戏')
        self.ticket=None
        plan,conf,selected,budget,tag=automation_limits(d,self.plans)
        target=window_target(d)
        from session import Window,Session
        with Window(False,self.stop,**window_kwargs(target)) as w:
            ocr=self.open_ocr()
            sess=Session(w,ocr,None,budget,lambda x:None,lambda a,b:None,tag,**self.slot_spec(plan,selected))
            ticket=sess.preflight()
            info=w.info()
        if budget is not None:
            s=self.open_solver(conf)
            check(s.solve(())['decision']=='upgrade','当前目标不建议投入，请更换目标或资源偏好')
        self.stop()
        key=secrets.token_urlsafe(24)
        self.ticket=(key,ticket['at'],ticket,plan,budget,tag,target)
        return dict(token=key,info=info,name=ticket['name'],set=ticket['set'],cost=plan['cost'],main=plan['main'],
                    seconds=max(0,int(155-(time.monotonic()-ticket['at']))),openOnly=budget is None,
                    pieces=budget.pieces if budget else 0,tuners=budget.tuners if budget else 0,
                    xp=budget.xp if budget else 0,tag=tag,role=ROLES[plan['role']]['name'],target=plan['target'],
                    windowTarget=target)
    def try_input(self,d):
        check(not self.test,'自检禁止操作真实游戏')
        state,self.ticket=self.ticket,None
        check(state and state[0]==d.get('token') and d.get('openOnly') is True and set(d)=={'token','openOnly'},
              '请重新核对背包并确认试按')
        _,start,ticket,p,b,tag,target=state
        check(time.monotonic()-start<155,'检查结果已过期，请重新检查')
        check(target=='local','云·鸣潮当前仅支持只读窗口评分，未发送任何输入')
        from session import Window,Session
        try:
            ocr=self.open_ocr()
            with Window(True,self.stop,navigation_only=True,**window_kwargs(target)) as w:
                w.wait(.35)
                sess=Session(w,ocr,None,b,lambda x:None,lambda a,b:None,tag,
                             **self.slot_spec(p,ticket['set']))
                return dict(name=sess.try_input(ticket))
        finally:self.free()

    def run(self,d):
        check(not self.test,'自检禁止真实强化')
        state=self.ticket
        self.ticket=None
        check(state and state[0]==d.get('token') and d.get('spend') is True and set(d)=={'token','spend'},
              '请重新只读检查并明确确认本轮预算')
        key,start,ticket,p,b,tag,target=state
        check(b is not None and ticket.get('limits') is not None,'试按凭据不能用于正式强化，请核对材料和预算后重新检查')
        check(target=='local','云·鸣潮当前仅支持只读窗口评分，未发送任何输入')
        check(time.monotonic()-start<155,'检查结果已过期，请重新检查')
        from session import Window,Session
        conf,matched=config(p)
        s=self.open_solver(conf);ocr=self.open_ocr()
        def note(text,**kw):
            data=dict(event='progress',text=text,pieces=b.count,tuners=b.used,xp=b.spent,stamp=time.strftime('%H:%M:%S'),**kw)
            self.emit(data)
            try:
                if self.history.exists() and self.history.stat().st_size>1500000:self.history.replace(self.history.with_suffix('.previous.jsonl'))
                with self.history.open('a',encoding='utf-8') as fp:
                    fp.write(json.dumps(dict(data,plan=p,date=time.strftime('%Y-%m-%d')),ensure_ascii=False)+'\n')
            except OSError: pass
        def show(rows,result):
            # Only propagate a piece after a stable pair of frames and successful
            # progression checks. Keep the actual identity even on a later abort.
            note('副词条已更新',rows=rows,name=sess.name,sonata=sess.sonata,
                 result=finish_result(result,conf,rows,matched))
        try:
            with Window(True,self.stop,**window_kwargs(target)) as w:
                for seconds in range(3,0,-1):
                    note(f'{seconds} 秒后开始，按 F8 可随时停止')
                    w.wait(1.0)
                sess=Session(w,ocr,s,b,note,show,tag,**self.slot_spec(p,ticket['set']))
                sess.run(ticket)
            note('本轮已结束，未执行分解')
            return True
        except BudgetLimit as exc:
            reason=str(exc)+'，按预算停止。请在游戏内核对实际结果。'
            note(reason)
            return dict(reason=reason)
        except Exception as exc:
            note('已停止 · '+str(exc))
            raise
        finally:self.free()

    def handle(self,op,d):
        self.at=time.monotonic()
        if op=='bootstrap':return self.bootstrap()
        if self.test and op=='probe':
            # Load the real dynamic dependencies without enumerating/capturing windows.
            import ctypes
            from pathlib import Path
            from session import Session
            from window_io import _wgc_module
            mod=_wgc_module()
            check(callable(mod.NativeWindowsCapture) and callable(Session),'无法初始化捕获模块')
            get_path=ctypes.windll.kernel32.GetModuleFileNameW
            get_path.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_uint]
            get_path.restype=ctypes.c_uint
            path=ctypes.create_unicode_buffer(32768)
            check(get_path(ctypes.WinDLL('python3.dll')._handle,path,len(path))>0,'无法确认 Python 动态库')
            if getattr(sys,'frozen',False):
                check(Path(path.value).resolve().parent==Path(sys._MEIPASS).resolve(),'捕获模块意外依赖外部 Python')
            return dict(capture=True,ocr=self.open_ocr().session.get_providers(),dll=path.value,
                        frozen=bool(getattr(sys,'frozen',False)))
        if op=='prefs':return self.vault.preferences(d)
        if op=='save':return self.vault.add(d['items'],d.get('uid'))
        if op=='delete':return self.vault.remove(d['uid'])
        if op=='restore':return self.vault.undo(d['uid'])
        if op=='setOwner':return self.vault.set_owner(d['uids'],d['owner'],d.get('label'))
        if op=='saveGroup':return self.vault.save_group(d)
        if op=='deleteGroup':return self.vault.delete_group(d['uid'])
        if op=='restoreGroup':return self.vault.restore_group(d['uid'])
        if op=='deleteMany':return self.vault.remove_many(d['uids'])
        if op=='restoreMany':return self.vault.restore_many(d['token'])
        if op=='appendArchive':return self.vault.append_archive(d['text'])
        if op=='groupScore':
            from loadout import group_score
            return group_score(self.vault.cards,self.plans,d)
        if op=='export':return self.vault.export()
        if op=='score':return self.score(d['plan'],d['rows'])
        if op=='practice':
            # This pool is separate even when the real library is populated.
            from loadout import recommend
            file=ROOT/'examples'/'04-安娜-逆光跃彩之约.json'
            check(file.is_file() and file.stat().st_size<65536,'请恢复 examples 目录中的安娜样例')
            parts=import_batch(file.read_text(encoding='utf-8-sig'),self.plans)
            check(len(parts)==7 and all(i.get('plan',{}).get('role')=='1213' and i['plan']['team']==0 for i in parts),
                  '安娜样例内容已变化，请恢复原文件')
            cards=[make_card(dict(plan=i['plan'],item=i),self.plans) for i in parts]
            plans=[recommend(cards,self.plans,dict(plan=cards[0]['plan'],erMin=v)) for v in (0,20,25)]
            check(all(p['count']==5 for p in plans),'安娜样例不完整，请恢复原文件')
            return dict(cards=cards,plans=plans)
        if op=='recommend':
            from loadout import recommend
            owner=d.get('owner','')
            check(owner=='' or owner in OWNERS,'请选择声骸归属')
            pool=[c for c in self.vault.cards if not owner or c['item']['owner']==owner]
            return recommend(pool,self.plans,d)
        if op=='suitable':
            from loadout import suitable
            return suitable(self.plans,d)
        if op=='compare':
            check(isinstance(d['items'],list) and 0<len(d['items'])<=500,'单次最多比较 500 件')
            return [as_summary(i['plan'],i['rows']) for i in d['items']]
        if op=='parse':return import_batch(d['text'],self.plans)
        if op=='picture':return import_image(d['base64'],self.open_ocr(),d.get('kind'))
        if op=='windowStatus':
            check(not self.test,'自检禁止访问真实游戏')
            from window_io import Window
            target=window_target(d)
            with Window(False,self.stop,**window_kwargs(target)) as w:
                return w.status()
        if op=='capture':
            check(not self.test,'自检禁止读取真实游戏')
            from session import Window
            reader=self.open_ocr()
            target=window_target(d)
            with Window(False,self.stop,**window_kwargs(target)) as w:
                first=game_image(reader,w.frame())
                w.wait(.2)
                check(first==game_image(reader,w.frame()),'两次读屏结果不同，请等待动画结束')
                first['source']='云·鸣潮窗口' if target=='cloud' else '鸣潮窗口'
                return dict(info=w.info(),items=[first])
        if op=='preflight':return self.prepare(d)
        if op=='tryInput':return self.try_input(d)
        if op=='start':return self.run(d)
        if op=='invalidate':self.ticket=None;return True
        raise Stop('不支持的操作')

def serve():
    # A single worker serializes model state and game sessions. The reader thread can
    # always cancel. No network socket, shell, arbitrary path or script command exists.
    write=threading.Lock()
    def reply(data):
        raw=(json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode('utf8')
        with write:
            sys.stdout.buffer.write(raw);sys.stdout.buffer.flush()
    app=App(ROOT/('diagnostics' if TEST else 'user'),reply,TEST)
    inbox=queue.Queue(48)
    def worker():
        while not app.die.is_set():
            try:req=inbox.get(timeout=2)
            except queue.Empty:
                if time.monotonic()-app.at>60:app.free()
                if app.ticket and time.monotonic()-app.ticket[1]>155:app.ticket=None
                continue
            if req is None:break
            op=req.get('op');rid=req.get('id')
            try:
                app.busy=True
                app.cancel.clear()
                if req.get('epoch')!=epoch and op in ('start','tryInput','preflight','capture','picture','score'):raise Stop('操作已取消')
                reply(dict(id=rid,data=app.handle(op,req.get('data',{}))))
            except Stop as e:
                reply(dict(id=rid,error=str(e)))
            except Exception as e:
                if TEST:traceback.print_exc(file=sys.stderr)
                msg={'picture':'无法读取图片，请选择 PNG、JPG、WebP 或 BMP 截图','parse':'导入内容不完整或格式不兼容','score':'检查所选方案和副词条档位'}.get(op,'操作未完成')
                reply(dict(id=rid,error=msg+' · '+short(str(e),130)))
            finally:
                req=None
                if app.cancel.is_set():
                    app.ticket=None
                    app.free()
                app.at=time.monotonic()
                app.busy=False
        app.free()
    epoch=0
    thread=threading.Thread(target=worker,daemon=True)
    thread.start()
    try:
        for raw in sys.stdin.buffer:
            try:
                req=json.loads(raw)
                if not isinstance(req,dict) or type(req.get('id'))!=int:continue
                if req.get('op')=='stop':
                    epoch+=1;app.cancel.set();app.ticket=None
                    reply(dict(id=req['id'],data=True));continue
                # Initializing the Windows NumPy runtime while another thread is
                # blocked on stdin can stall it until EOF. Prime only on first
                # image operation, before returning to the pipe read.
                if req.get('op') in ('probe','picture','preflight','capture','tryInput','start') and 'numpy' not in sys.modules:
                    try:
                        os.environ['OPENBLAS_NUM_THREADS']='1'
                        import numpy
                    except Exception as exc:
                        reply(dict(id=req['id'],error='图像计算组件加载失败 · '+short(str(exc),130)))
                        continue
                req['epoch']=epoch
                inbox.put_nowait(req)
            except queue.Full:reply(dict(id=req['id'],error='正在处理上一项操作，请稍后再试'))
            except (ValueError,TypeError,RecursionError):continue
            finally:raw=req=None
    finally:
        app.die.set();app.cancel.set()
        try:inbox.put_nowait(None)
        except queue.Full:pass
        thread.join(.9)

if __name__=='__main__':
    # Do not import Pillow, NumPy or the window stack just to browse roles.
    import ctypes
    try:ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except AttributeError:pass
    serve()

