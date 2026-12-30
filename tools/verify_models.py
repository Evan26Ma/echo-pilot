"""Compare every reachable scoring configuration with the bundled original solver."""
import json, sys, time, collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Solver, DEMO, Stop, validate
from rating import LEGACY, ROLES, config, MAXES, quick_score, source

def all_configs():
    seen=set()
    for ident,guide in source('plans').items():
        for ti,team in enumerate(guide['teams']):
            for ix,(cost,_) in enumerate(team['slots']):
                for main in team['options'][ix]:
                    for scheme in ('xw','team'):
                        p=dict(role=ident,cost=cost,main=main,team=ti,target=35,scheme=scheme)
                        c,_=config(p)
                        tag=json.dumps(c,sort_keys=True)
                        if tag not in seen:
                            yield p,c
                            seen.add(tag)
        for legacy in LEGACY[ident]:
            p=dict(role=ident,cost=legacy.get('cost',4),main=legacy.get('mains',['暴击'])[0],team=0,
                   target=legacy['target'],scheme=legacy['key'])
            c,_=config(p)
            tag=json.dumps(c,sort_keys=True)
            if tag not in seen:
                yield p,c
                seen.add(tag)

def run():
    t=time.monotonic()
    s=Solver(None,lambda:None)
    bad=[];compared=0
    configs=list(all_configs())
    print(len(configs),'unique scoring configurations',flush=True)
    try:
        for n,(p,c) in enumerate(configs):
            s.config=c
            for k in range(0,13,5):
                rows=[(i,MAXES[i]) for i in range(k,min(k+5,13))]
                try:actual=s.solve(rows)['preview']
                except Stop as exc:
                    bad.append([p,str(exc)])
                    break
                q=quick_score(c,rows)
                if any(abs(actual[key]-q[key])>1e-7 for key in ('score','main_score','maximum')) or actual['contributions']!=q['contributions']:
                    bad.append([p,rows,actual,q])
                compared+=1
            if n%50==49:print(n+1,'of',len(configs),'issues',len(bad),'seconds',round(time.monotonic()-t,1),flush=True)
    finally:s.close()
    print('Compared',compared,'groups,',len(bad),'issues,',round(time.monotonic()-t,1),'seconds')
    for row in bad:print(json.dumps(row,ensure_ascii=False))
    return int(bool(bad))
if __name__=='__main__':sys.exit(run())

