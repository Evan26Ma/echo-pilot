"""Local policy engine and fail-closed progression rules."""
import json, sys, subprocess, threading, queue, math
from pathlib import Path
from dataclasses import dataclass

ROOT = Path(sys.executable).resolve().parent.parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
ENGINE = ROOT / 'engine'
STATS, PRESETS = [json.loads((ENGINE / f'{n}.json').read_text(encoding='utf-8-sig')) for n in ('stats','presets')]
COST = (4500,12000,23500,39500,63500)
DEMO = (((0,99),(1,174),(7,430),(3,100)),((0,75),(1,150),(7,430),(3,100)))
LABEL = dict(keep='保留', upgrade='继续强化', abandon='停止投入')
class Stop(Exception): pass
class BudgetLimit(Stop): pass

def check(ok, msg):
    if not ok: raise Stop(msg)

def validate(rows):
    check(isinstance(rows,(tuple,list)) and 0<=len(rows)<=5,'词条数异常')
    seen=set()
    for k,v in rows:
        check(type(k)==int and 0<=k<len(STATS) and k not in seen,'属性重复或未知')
        check(type(v)==int and v in STATS[k]['values'],'词条数值不在游戏档位内')
        seen.add(k)
    return tuple(tuple(row) for row in rows)

def describe(rows):
    return '  ·  '.join(STATS[k]['name'].replace('百分比','')+' '+(str(v) if k in (5,6,7) else f'{v/10:g}%') for k,v in rows) or '零级胚子'

def progress(before,after):
    validate(after)
    check(len(after)==len(before)+1 and tuple(after[:-1])==tuple(before),
          '新词条数量或顺序异常，已停止。请检查是否漏识别、切换了声骸或一次强化了多段。')

@dataclass
class Budget:
    pieces:int
    tuners:int
    xp:int
    count:int=0
    used:int=0
    spent:int=0
    def allow(self,n):
        check(0<=n<5,'已满级')
        if self.used+10>self.tuners:raise BudgetLimit('本轮调谐器预算不足以再升一段')
        if self.spent+COST[n]>self.xp:raise BudgetLimit('本轮经验预算不足以再升一段')
    def begin(self):
        self.allow(0)
        check(self.count<self.pieces,'达到本轮胚子数上限')
        self.count+=1
    def reserve(self,n):
        self.allow(n)
        self.used+=10
        self.spent+=COST[n]
    def __str__(self):
        return f'已选 {self.count}/{self.pieces} 件   ·   调谐器 {self.used}/{self.tuners}   ·   估算经验 {self.spent:,}/{self.xp:,}'

class Solver:
    def __init__(self,config,stop):
        self.stop=stop
        self.config=config
        self.q=queue.Queue()
        self.closed=False
        self.p=subprocess.Popen([str(ENGINE/'echo-solver.exe')],cwd=ENGINE,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        threading.Thread(target=self._read,daemon=True).start()
    def _read(self):
        try:
            for s in self.p.stdout:self.q.put(s)
        finally:self.q.put(b'')
    def solve(self,rows):
        validate(rows)
        check(self.config.get('mode')=='upgrade','仅允许强化模式')
        self.p.stdin.write((json.dumps(dict(config=self.config,echo=rows))+'\n').encode())
        self.p.stdin.flush()
        for _ in range(600):
            self.stop()
            try:raw=self.q.get(timeout=.1)
            except queue.Empty:continue
            check(raw,'求解进程已退出')
            r=json.loads(raw)
            if 'error' in r:raise Stop(str(r['error'].get('message',r['error'])))
            d=r['decision']
            check(d in LABEL and not (d=='upgrade' and len(rows)==5),'求解结果与词条数量矛盾')
            check(0<=r['current_probability']<=1 and math.isfinite(r['preview']['score']),'求解结果无效')
            return r
        raise Stop('求解超时')
    def close(self):
        if self.closed: return
        self.closed=True
        if self.p.poll() is None:self.p.kill()
        self.p.wait(timeout=3)
        self.p.stdin.close()
        self.p.stdout.close()

