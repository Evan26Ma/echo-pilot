"""Compare a local collection against a specific team's five slots without mixing score scales."""
from collections import Counter, defaultdict
import unicodedata
from core import check, STATS
from rating import config, quick_score, echo_catalog, key_stat, ROLL
from vault import clean_plan, group_fields

def species(name):
    normalized=unicodedata.normalize('NFKC',name).replace('・','·').replace('•','·').replace(' ','')
    return normalized.removeprefix('异相·')

def echo_stats(cards):
    """Sum only the displayed +25 main / fixed / sub rolls, in decipercent or flat units."""
    values=Counter()
    pct=set()
    for rec in cards:
        cost,main=rec['plan']['cost'],rec['plan']['main']
        label=main+'%' if main in ('攻击','防御','生命') else main
        pct.add(label)
        values[label]+=round(ROLL[cost][key_stat(main)]*10)
        fixed='生命' if cost==1 else '攻击'
        values[fixed]+=ROLL[cost][fixed]
        for k,value in rec['item']['rows']:
            name=STATS[k]['name'].replace('百分比','%')
            if k not in (5,6,7):pct.add(name)
            values[name]+=value
    return {key:(value/10 if key in pct else value) for key,value in values.items()}

def group_score(cards,plans,params):
    """Re-evaluate precisely the selected IDs in order. Never swap in recommendations."""
    lookup={c['uid']:c for c in cards}
    fields=group_fields(params,plans,lookup,True)
    role,team=fields['role'],fields['team']
    t=plans[role]['teams'][team]
    selected=[lookup[uid] for uid in fields['uids']]
    picks=[];warnings=[];points=0;scored=0
    sets=Counter();names=[];owners=set();costs=0;partial=0;other_main=0
    for rec in selected:
        p,a=rec['plan'],rec['item']
        cost,main=p['cost'],p['main']
        costs+=cost
        sets[a['set']]+=1
        names.append(species(a['name']))
        owners.add(a['owner'])
        score=None
        if a['rows']:
            conf,_=config(dict(role=role,team=team,cost=cost,main=main,scheme='xw',target=35))
            cents=round(quick_score(conf,a['rows'])['score']*100)
            score=cents/100;points+=cents;scored+=1
            if len(a['rows'])<5:partial+=1
        if not any(cost==k and main in t['options'][i] for i,(k,_) in enumerate(t['slots'])):other_main+=1
        picks.append(dict(uid=rec['uid'],score=score))
    n=len(selected)
    if n>scored:warnings.append(f'{n-scored} 件仅有外部原分，未计入小维分，请补录副词条')
    if partial:warnings.append(f'{partial} 件未开满五条，按已录副词条试算')
    if len(owners)>1:warnings.append('包含不同归属的声骸，请核对')
    if any(v>1 for k,v in Counter(names).items() if k):warnings.append('有同种声骸，合鸣件数可能不足')
    if costs>12:warnings.append(f'COST 合计 {costs}，超过 12')
    elif n==5 and sorted(r['plan']['cost'] for r in selected)!=sorted(k for k,_ in t['slots']):
        warnings.append('推荐 COST 配置为 '+t['layout'])
    if other_main:warnings.append(f'{other_main} 件主属性或 COST 不在推荐范围')
    if names and names[0]!=species(t['first']):warnings.append('推荐首位为'+t['first'])
    if '' in names or '' in sets:warnings.append('部分名称或合鸣未填，无法完整核对配装')
    required={a['name']:a['count'] for a in t['parts']}
    if any(k and v>required.get(k,0) for k,v in sets.items()):
        warnings.append('合鸣与当前配队不一致')
    return dict(picks=picks,count=n,scored=scored,total=points/100 if scored else None,
                average=round(points/scored)/100 if scored else None,cost=costs,
                stats=echo_stats(selected),warnings=warnings,partial=partial,
                sets=[dict(name=k,count=sets[k],need=v) for k,v in required.items()])

def recommend(cards,plans,params):
    p=clean_plan(params['plan'],plans)
    team=plans[p['role']]['teams'][p['team']]
    mains=params.get('mains') or [x[1] for x in team['slots']]
    check(isinstance(mains,list) and len(mains)==5 and
          all(m in team['options'][i] for i,m in enumerate(mains)),'主词条选项与方案不一致')
    options=[[m] for m in mains] if params.get('strict') is True else team['options']
    target=params.get('erMin',0)
    check(type(target) in (float,int) and 0<=target<=126 and abs(target*10-round(target*10))<1e-7,
          '声骸提供的共鸣效率下限应为 0 至 126%，最多一位小数')
    goal=round(target*10)
    parts=[x['name'] for x in team['parts']]
    quotas=tuple(x['count'] for x in team['parts'])
    lead=team['lead']
    first=species(team['first'])
    skipped=Counter()
    groups=defaultdict(list)
    matches=[[] for _ in range(5)]
    guide={species(c['name']):c for c in reversed(echo_catalog())}
    configs={}
    for rec in cards:
        a=rec['item']
        c,m=rec['plan']['cost'],rec['plan']['main']
        if len(a['rows'])!=5:
            skipped['未满五条']+=1;continue
        key=species(a['name'])
        if not key or not a['set']:
            skipped['缺名称或套装']+=1;continue
        if a['set'] not in parts:
            skipped['其他套装']+=1;continue
        if guide.get(key,{}).get('costHint') not in (None,c):
            skipped['名称与 COST 冲突']+=1;continue
        if guide.get(key,{}).get('sets') and a['set'] not in guide[key]['sets']:
            skipped['图鉴未收录该合鸣组合']+=1;continue
        valid=[i for i,(k,_) in enumerate(team['slots'])
               if c==k and m in options[i] and a['set'] in team['slotSets'][i] and (i==lead)==(key==first)]
        if not valid:
            skipped['首位或主词条不符']+=1;continue
        if (c,m) not in configs:
            configs[c,m]=config(dict(p,cost=c,main=m,scheme='xw',target=35))[0]
        value=round(quick_score(configs[c,m],a['rows'])['score'],2)
        er=(320 if m=='共鸣效率' else 0)+dict(a['rows']).get(8,0)
        pick={'uid':rec['uid'],'score':value,'er':er/10}
        for i in valid:matches[i].append(pick)
        groups[key].append((valid,parts.index(a['set']),pick,m,er))
    # Every transition reads from the previous species only. One physical echo and
    # one species can therefore occupy at most one slot, even with several copies.
    # Above the minimum, additional ER has no extra priority. For equally viable
    # copies of one species, keep only the highest-scoring piece per ER bucket.
    dp={(0,(0,)*len(parts),0):(0,0,(None,)*5)}
    for candidates in groups.values():
        nxt=dp.copy()
        best={}
        for slots,j,pick,m,er in candidates:
            key=(tuple(slots),j,m,min(goal,er))
            if key not in best or pick['score']>best[key]['score']:best[key]=pick
        for (mask,counts,energy),(total,preferred,chosen) in dp.items():
            for (slots,j,m,er),pick in best.items():
                if counts[j]>=quotas[j]:continue
                for i in slots:
                    if mask&(1<<i):continue
                    new_counts=counts[:j]+(counts[j]+1,)+counts[j+1:]
                    key=mask|(1<<i),new_counts,min(goal,energy+er)
                    pair=(total+round(pick['score']*100),preferred+int(m==mains[i]))
                    if key not in nxt or pair>nxt[key][:2]:
                        nxt[key]=(*pair,chosen[:i]+(pick,)+chosen[i+1:])
        dp=nxt
    (mask,counts,energy),(score,pref,picks)=max(dp.items(),key=lambda kv:
        (kv[0][0].bit_count(),bool(kv[0][0]&(1<<lead)),kv[0][2],kv[1][:2]))
    ids={x['uid'] for x in picks if x}
    stats=echo_stats(r for r in cards if r['uid'] in ids)
    return dict(count=mask.bit_count(),picks=picks,total=score/100,counts=counts,
                stats=stats,erMin=goal/10,erMissing=(goal-energy)/10,
                skipped=dict(skipped),unverified=sum(1 for k in groups if k not in guide),
                inferred=sum(1 for k in groups if k in guide and not guide[k].get('cost')),
                candidates=[len(items) for items in matches])


def suitable(plans,params):
    """Rank build fits for one actual echo. Nothing is written to the vault."""
    from core import validate
    from vault import short
    p=clean_plan(params['plan'],plans)
    item=params['item']
    rows=validate(item['rows'])
    check(rows,'需要至少一条已核对的副词条才能比较')
    name=species(short(item.get('name')))
    sonata=short(item.get('set'))
    cost,main=p['cost'],p['main']
    index={species(x['name']):x for x in reversed(echo_catalog())}
    rec=index.get(name)
    if rec:
        check(rec['costHint'] in (cost,None),'图鉴中的名称与 COST 不符，请先核对声骸' if rec['cost'] else
              '按图鉴类别推算的 COST 与录入不同，请核对名称或保留单件评分')
        check(not sonata or not rec['sets'] or sonata in rec['sets'],'名称与所选合鸣不符，请先核对')
    groups=[]
    for role,record in plans.items():
        choices=[]
        for j,t in enumerate(record['teams']):
            slots=[]
            for i,(k,default) in enumerate(t['slots']):
                if k!=cost or main not in t['options'][i]:continue
                if name and ((name==species(t['first']))!=(i==t['lead'])):continue
                if sonata and sonata not in t['slotSets'][i]:continue
                if rec and rec['sets'] and not set(rec['sets']).intersection(t['slotSets'][i]):continue
                slots.append(i)
            if not slots:continue
            slot=max(slots,key=lambda i:(i==t['lead'] and bool(name),main==t['slots'][i][1],i!=t['lead']))
            q=dict(role=role,team=j,slot=slot,cost=cost,main=main,scheme='xw',target=35,objective=p['objective'])
            preview=quick_score(config(q)[0],rows)
            choices.append(dict(plan=q,slots=slots,preferred=main==t['slots'][slot][1],score=round(preview['score'],2),
                                ceiling=round(preview['ceiling'],2),lead=slot==t['lead']))
        if choices:
            choices.sort(key=lambda m:(m['score'],m['preferred'],m['plan']['team']==p['team'] and role==p['role']),reverse=True)
            groups.append(dict(role=role,choices=choices))
    groups.sort(key=lambda g:(g['choices'][0]['score'],g['choices'][0]['preferred'],g['role']==p['role']),reverse=True)
    return dict(groups=groups,known=bool(rec),inferred=bool(rec and not rec['cost']),
                setKnown=bool(sonata),count=sum(len(g['choices']) for g in groups))
