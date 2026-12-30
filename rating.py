"""Offline loadouts, strict cost/main selection and Echo Studio scoring adapters."""
import json, re, math
from decimal import Decimal
from functools import lru_cache
from core import STATS, PRESETS, ROOT, check, validate, Stop

def source(name):
    return json.loads((ROOT/'data'/(name+'.json')).read_text(encoding='utf-8-sig'))

ROSTER=source('roster')
ROLES={c['id']:c for c in ROSTER}
WEIGHTS=source('xwuid')
SETS=source('sets')
FIRST=source('first')
@lru_cache(maxsize=1)
def echo_catalog():
    """Keep observed COST distinct. A class hint is available for scoring and lookup only."""
    rows=source('echoes')
    observed={}
    for rec in rows:
        if rec.get('cost') in (1,3,4):
            observed.setdefault(rec['rarity'],set()).add(rec['cost'])
    hints={k:next(iter(values)) for k,values in observed.items() if len(values)==1}
    return [dict(r,costHint=r.get('cost') or hints.get(r['rarity'])) for r in rows]
ELEMENTS=['冷凝','热熔','导电','气动','衍射','湮灭']
MAINS={4:['暴击','暴击伤害','攻击','生命','防御','治疗效果加成'],
       3:[s+'伤害加成' for s in ELEMENTS]+['攻击','生命','防御','共鸣效率'],
       1:['攻击','生命','防御']}
# Gold main roll at +25. Fixed second main is attack at 4/3C and HP at 1C.
ROLL={4:{'暴击':22,'暴击伤害':44,'攻击%':33,'生命%':33,'防御%':41.8,'治疗效果加成':26.4,'攻击':150},
      3:{'攻击%':30,'生命%':30,'防御%':38,'共鸣效率':32,'属性伤害加成':30,'攻击':100},
      1:{'攻击%':18,'生命%':22.8,'防御%':18,'生命':2280}}
OBJECTIVES={'tuner':[0,1,0,1000],'tube':[0,0,1,1000],'base':[1,0,0,1000],'mix':[1,1,5,1000]}
ALIAS={'雪豹':'凌阳','桃祁':'桃祈','赤霞':'炽霞','坎特雷拉':'坎特蕾拉'}
MAXES=[max(s['values']) for s in STATS]
def normalized(s):
    return str(s).replace('百分比','').replace('%','').replace('％','').strip()
def key_stat(main):
    if main in ('攻击','生命','防御'): return main+'%'
    if main in MAINS[3][:6]: return '属性伤害加成'
    return main
def weights(c):
    m=c['sub_props']
    v=[m.get(k,0) for k in ('暴击','暴击伤害','攻击%','防御%','生命%','攻击','防御','生命','共鸣效率')]
    return v+[float(Decimal(str(m.get('技能伤害加成',0)))*Decimal(str(s))) for s in c['skill_weight'][:4]]
def primary(id,cost,main):
    t=key_stat(main)
    m=WEIGHTS[id]['main_props'][str(cost)]
    value=m.get(t,0)
    if t=='属性伤害加成' and ROLES[id]['element']+'伤害加成'!=main:value=0
    fixed='生命' if cost==1 else '攻击'
    raw=Decimal(str(value))*Decimal(str(ROLL[cost][t]))+Decimal(str(m.get(fixed,0)))*ROLL[cost][fixed]
    return float(raw), bool(value>0)

# Use the single-Echo XW-UID reference caps. Keep the independent stats used
# for loadout summaries and the legacy Echo Studio presets unchanged.
XW_CAP={1:{'防御%':22.8},4:{'防御%':41.5,'治疗效果加成':26}}

@lru_cache(maxsize=256)
def xw_rolls(role,cost):
    template=WEIGHTS[role]
    pos=(1,3,4).index(cost)
    base=Decimal(str(template['score_max'][pos]))
    check(base.is_finite() and base>0,'小维计分基准无效')
    # All source values are nonnegative. Truncate each separate contribution,
    # never a weighted subtotal. Rank tables are tiny and common to all mains.
    table=[]
    for i,w in enumerate(weights(template)):
        factor=Decimal(str(w))*(5000 if i in (5,6,7) else 500)
        table.append(tuple(int(factor*v/base) for v in STATS[i]['values']))
    return base,tuple(table)

def xw_config(role,cost,main):
    base,table=xw_rolls(role,cost)
    stats=WEIGHTS[role]['main_props'][str(cost)]
    fixed='生命' if cost==1 else '攻击'
    parts=[]
    for key in (key_stat(main),fixed):
        cap=XW_CAP.get(cost,{}).get(key,ROLL[cost][key])
        parts.append(int(Decimal(str(cap))*Decimal(str(stats.get(key,0)))*5000/base))
    return dict(mode='upgrade',scoring='xwuid',weights=weights(WEIGHTS[role]),
                main_score=sum(parts)/100,max_score=50,
                xwuid=dict(base=float(base),main_cents=parts,rows=table))

def xw_preview(conf,rows):
    data=conf['xwuid']
    top=[r[-1] for r in data['rows']]
    used={i for i,_ in rows}
    cs=[data['rows'][i][STATS[i]['values'].index(v)] for i,v in rows]
    future=sorted((n for i,n in enumerate(top) if i not in used),reverse=True)[:5-len(rows)]
    main=sum(data['main_cents'])
    return dict(main_score=main/100,score=(main+sum(cs))/100,
                maximum=(main+sum(sorted(top,reverse=True)[:5]))/100,
                contributions=[v/100 for v in cs],ceiling=(main+sum(cs)+sum(future))/100,
                maxima=[v/100 for v in top],main_parts=[v/100 for v in data['main_cents']],
                sub_score=sum(cs)/100,base=data['base'])
def legacies(role):
    out=[]
    for idx,p in enumerate(PRESETS):
        if (ALIAS.get(p['name'],p['name']) or '-')!=role['preset'] or p['name']=='角色':continue
        sc=p['scoring']
        if sc=='qq_bot':
            m=re.fullmatch(r'(?:(.*?) · )?([431])C (.+)',p['variant'])
            if not m: continue
            mode,cost,mains=m.groups()
            out.append(dict(key='p'+str(idx),title='经典小维 · '+(mode or '原版'),value=50,cost=int(cost),target=p['config']['target'],
                    mains=mains.replace('属性伤害加成',role['element']+'伤害加成').split('/'),group='原版 50 分'))
        elif sc in ('wuwa_echo_tool','mc_boost_assistant'):
            out.append(dict(key='p'+str(idx),title=('Wuwa · '+p['variant'] if sc=='wuwa_echo_tool' else '漂泊者强化助手'),
                    value=p['config']['max_score'],target=p['config']['target'], group='Wuwa Echo Tool' if sc=='wuwa_echo_tool' else '漂泊者强化助手'))
    return out
LEGACY={id:legacies(c) for id,c in ROLES.items()}
def raw_rank(id):
    data=weights(WEIGHTS[id])
    v=[(w*MAXES[i]*(1 if i in (5,6,7) else .1),i) for i,w in enumerate(data)]
    return [i for w,i in sorted(v,key=lambda t:(-t[0],t[1])) if w>0]
def build_roles():
    out=[]
    for id,c in ROLES.items():
        choices={str(k):[m for m in mains if primary(id,k,m)[1]] for k,mains in MAINS.items()}
        out.append(dict(c,valid=choices,ranking=raw_rank(id),models=LEGACY[id],
                        grades={k:WEIGHTS[id]['props_grade'][i] for i,k in enumerate((1,3,4))}))
    return out

_PLANS=None
_BAND_STATS={'双暴':(0,1),'暴击':(0,),'暴伤':(1,),'攻击%':(2,),'防御%':(3,),'生命%':(4,),
             '小攻击':(5,),'小防御':(6,),'小生命':(7,),'共鸣效率':(8,),'普攻':(9,),'重击':(10,),
             '技能':(11,),'解放':(12,),'生存':(3,4,6,7),'先保生存':(3,4,6,7)}
def team_config(p):
    """Optional, transparent ordinal heuristic, separate from all imported scores."""
    global _PLANS
    if _PLANS is None:_PLANS=source('plans')
    teams=_PLANS[p['role']]['teams']
    index=p.get('team',0)
    check(type(index)==int and 0<=index<len(teams),'请重新选择配队')
    team=teams[index]
    ok=any(k==p['cost'] and normalized(p['main']) in opts
           for (k,_),opts in zip(team['slots'],team['options']))
    check(ok,'配队评分只适用于本队推荐的 COST 和主词条，请切换到小维单件评分')
    w=[0]*13
    for rank,band in enumerate(team['sub'].split('>')):
        for token in re.split('[/、≈]',band):
            for i in _BAND_STATS[token.strip()]:
                w[i]=max(w[i],(100,80,60,45,30,20)[min(rank,5)])
    # 10 pts for a recommended, matched primary, 40 pts split across the top five.
    return dict(mode='upgrade',scoring='wuwa_echo_tool',weights=w,
                main_score=sum(sorted(w,reverse=True)[:5])/4,max_score=50)

def config(p):
    check(isinstance(p,dict),'请先选择角色和声骸')
    id=p.get('role'); cost=p.get('cost'); main=normalized(p.get('main',''))
    check(id in ROLES,'未知角色')
    check(type(cost)==int and cost in MAINS,'只支持 4C、3C、1C')
    check(main in MAINS[cost],f'{cost}C 和主词条不匹配，请重新选择')
    key=p.get('scheme','xw')
    _,matched=primary(id,cost,main)
    if key=='xw':
        conf=xw_config(id,cost,main)
    elif key=='team':
        conf=team_config(p)
        matched=True
    else:
        model=next((m for m in LEGACY[id] if m['key']==key),None)
        check(model is not None,'评分模型不属于当前角色')
        if 'cost' in model:
            check(model['cost']==cost and main in model['mains'],'原版小维的 COST 或主词条与当前选择不同')
            matched=True
        conf=dict(PRESETS[int(key[1:])]['config'])
    tg=p.get('target')
    check(type(tg) in (int,float) and math.isfinite(tg) and 0<tg<=conf['max_score'],'目标分超出范围')
    objective=p.get('objective','tuner')
    check(objective in OBJECTIVES,'未知资源偏好')
    conf.update(target=tg,costs=OBJECTIVES[objective])
    return conf,matched

def quick_score(conf,rows):
    """Same cent quantization as the Rust engine. For bulk reviews without solving a policy."""
    rows=validate(rows)
    if conf['scoring']=='xwuid':
        return xw_preview(conf,rows)
    m=conf['scoring']; raw=conf['weights']
    w=[(v if i in (5,6,7) else .1*v)*MAXES[i] for i,v in enumerate(raw)] if m=='qq_bot' else list(raw)
    order=sorted(range(len(w)),key=lambda i:(-w[i],i))
    norm=sum(w[i] for i in order[:5])
    check(norm>0,'评分权重不可用')
    full=conf['max_score']
    main=50 if m=='mc_boost_assistant' else conf['main_score']/(norm+conf['main_score'])*full
    budget=int((full-main)*100+.5)
    exact=[x/norm*budget for x in w]
    amounts=[0]*13
    for i in order[:5]:amounts[i]=int(exact[i])
    bonus=sorted(order[:5],key=lambda i:(-(exact[i]-amounts[i]),i))
    for i in bonus[:budget-sum(amounts)]:amounts[i]+=1
    lowest=min(amounts[i] for i in order[:5])
    for i in order[5:]: amounts[i]=min(lowest,int(exact[i]+.5))
    cs=[(amounts[i]*v+MAXES[i]//2)//MAXES[i] for i,v in rows]
    possible=sorted((c for i,c in enumerate(amounts) if i not in {k for k,v in rows}),reverse=True)[:5-len(rows)]
    total=main+sum(cs)/100
    return dict(main_score=main,score=total,maximum=main+sum(amounts[i] for i in order[:5])/100,
                contributions=[v/100 for v in cs], ceiling=total+sum(possible)/100, maxima=[v/100 for v in amounts])
def finish_result(result,conf,rows,matched):
    q=quick_score(conf,rows)
    p=result['preview']
    if conf['scoring']=='xwuid':
        check(all(abs(p[k]-q[k])<1e-7 for k in ('score','main_score','maximum')) and
              p['contributions']==q['contributions'],'小维评分与求解器不一致，已停止')
        p.update(q)
    else:
        p['ceiling']=p['score']+q['ceiling']-q['score']
        p['maxima']=q['maxima']
    result['matched']=matched
    return result

def as_summary(p,rows):
    conf,matched=config(p)
    prev=quick_score(conf,rows)
    return {'preview':prev,'matched':matched,'decision':'review' if len(rows)<5 else
            ('keep' if int((conf['target']-prev['main_score'])*100+.5)<=sum(round(x*100) for x in prev['contributions']) else 'abandon')}

