"""Compile reviewed guide notes to validated, ordered slots. Run after editing the notes."""
import json, re, sys
from rating import ROOT, ROLES, SETS, FIRST, MAINS, ELEMENTS, build_roles, source
from core import STATS

ECHOES={e['id']:e for e in source('echoes')}
SKILLS=source('skills')
SONATAS={v['name']:v for v in SETS.values()}
# Lead-placement recommendations are separate from the witnessed inventory COST.
LEAD_3C={'6000195','6000198','6000216','6000224','6000223','6000179','6000104','6000120'}
NAMES={'暴伤':'暴击伤害','治疗':'治疗效果加成','治疗加成':'治疗效果加成','效率':'共鸣效率','充能':'共鸣效率','暴击率':'暴击',
       **{e:e+'伤害加成' for e in ELEMENTS}}

def parse_parts(sonata):
    parts=[]
    for raw in re.split(r'\s*[+＋]\s*',sonata.strip()):
        m=re.fullmatch(r'\s*(.+?)\s*[x×*]\s*([1-5])\s*',raw)
        assert m,sonata
        name,n=m.groups()
        assert name in SONATAS and n in SONATAS[name]['effects'],(name,n)
        parts.append({'name':name,'count':int(n)})
    assert sum(x['count'] for x in parts)==5,sonata
    assert len(set(p['name'] for p in parts))==len(parts),sonata
    return parts

def stat(token):
    t=token.strip().replace('％','').replace('%','')
    return NAMES.get(t,t)

def slot_options(b):
    layout=str(b['layout']).strip()
    assert layout in ('44111','43311'),layout
    if 'options' in b:
        choices=[[stat(x) for x in sl] for sl in b['options']]
    else:
        groups={}
        for part in re.split('[｜|]',b['main']):
            m=re.fullmatch(r'\s*([431])(?:C|费)?\s*(.+)',part)
            assert m,part
            k,raw=m.groups()
            vals=[]
            for term in re.split(r'\s*[+＋]\s*',raw):
                main=re.split('[，,]',term.strip())[0]
                count=re.search(r'\s*[×x*]\s*(\d+)$',main)
                options=[stat(x) for x in re.split(r'[/／]',main[:count.start()] if count else main)]
                if '攻击可替换' in term and '攻击' not in options:options.append('攻击')
                vals.extend([options]*int(count[1] if count else 1))
            if len(vals)==1:vals*=layout.count(k)
            assert len(vals)==layout.count(k),(b['main'],vals)
            groups[k]=vals
        choices=[groups[k].pop(0) for k in layout]
    assert len(choices)==5
    for k,opts in zip(layout,choices):
        assert opts and all(x in MAINS[int(k)] for x in opts),(b['mode'],b['main'],k,opts)
    return choices

def team(role,b):
    parts=parse_parts(b['set'])
    ids=list(map(str,b['teamIds']))
    assert role in ids and len(ids)==len(set(ids)) and 1<=len(ids)<=3 and all(i in ROLES for i in ids),(role,ids)
    first_id=str(b.get('firstId') or '')
    assert first_id in FIRST and FIRST[first_id]==b['first'],(role,first_id,b['first'],FIRST.get(first_id))
    first=ECHOES[first_id]
    allowed=[p['name'] for p in parts if p['name'] in first['sets']]
    assert allowed,(role,b['set'],b['first'],first['sets'])
    cost=int(b.get('firstCost') or first['cost'] or (3 if first_id in LEAD_3C else 4))
    assert first['cost'] in (None,cost),(role,b['first'])
    opts=slot_options(b)
    layout=str(b['layout'])
    slots=[[int(k),o[0]] for k,o in zip(layout,opts)]
    lead=layout.index(str(cost))
    # A single-piece set reserved exclusively for the lead cannot fill a second slot.
    ordinary=[p['name'] for p in parts if p['count']>1 or len(allowed)>1 or p['name'] not in allowed]
    slot_sets=[allowed if i==lead else ordinary for i in range(5)]
    assert all(slot_sets)
    inferred=b.get('inferred',False) or '资料预览' in b['mode']
    return dict(name=b['mode'],members=ids,why=b['why'].replace('；','。'),set=b['set'],parts=parts,
                layout=layout,first=b['first'],firstId=first_id,firstCost=cost,lead=lead,slotSets=slot_sets,
                skill=SKILLS[first_id],slots=slots,options=opts,mainText=b['main'],energy=b['ER'],sub=b['sub'],
                source='机制推导' if inferred else '攻略参考',sources=b.get('sources',[]),inferred=bool(inferred))

def generate(allow_partial=False):
    notes=source('guidenotes')
    if (ROOT/'data'/'older-guides.json').is_file():
        extra=source('older-guides')
        assert not notes.keys() & extra.keys()
        notes.update(extra)
    roles={}
    for c in build_roles():
        uid=c['id']
        if uid in notes:
            try: teams=[team(uid,b) for b in notes[uid]['builds']]
            except Exception as exc:
                raise ValueError(f"{uid} {c['name']} {exc}") from exc
            assert teams
        else:
            assert allow_partial,'尚无攻略 '+uid
            # Development preview only. Release builds require a real entry for every form.
            slots=[[int(n),c['valid'][n][0]] for n in '43311']
            teams=[dict(name='权重预览',members=[uid],why='待资料校对',set='',parts=[],layout='43311',first='',
                      firstId='',firstCost=4,lead=0,skill='',slots=slots,options=[[v] for _,v in slots],
                      energy='按循环调整',sub=' > '.join(STATS[i]['name'] for i in c['ranking'][:4]),source='预览',sources=[],inferred=True)]
        roles[uid]={'role':uid,'teams':teams}
    return roles

if __name__=='__main__':
    out=generate('--preview' in sys.argv)
    (ROOT/'data'/'plans.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(len(out),'forms,',sum(len(row['teams']) for row in out.values()),'plans')
