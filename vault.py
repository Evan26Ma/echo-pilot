"""Private, portable local archive. Only structured ratings and preferences are saved."""
import datetime, json, os, math, secrets, time, re
from core import check, validate, Stop
from rating import MAINS, ROLES, as_summary, normalized, config

def short(v,limit=48):return ''.join(c for c in str(v or '') if c.isprintable()).strip()[:limit]
def today():return datetime.datetime.now().isoformat(timespec='seconds')
def clean_plan(p,plans):
    conf,matched=config(p)
    role=p['role'];team=p.get('team',0);slot=p.get('slot',0)
    check(type(team)==int and 0<=team<len(plans[role]['teams']),'配队已变化，请重新选择')
    check(type(slot)==int and 0<=slot<5,'请选择声骸槽位')
    return dict(role=role,team=team,slot=slot,cost=p['cost'],main=normalized(p['main']),
                scheme=p.get('scheme','xw'),target=conf['target'],objective=p.get('objective','tuner'))

def make_card(data,plans):
    p=clean_plan(data['plan'],plans)
    item=data['item']
    rows=validate(item.get('rows',[]))
    original=item.get('score')
    check(original is None or (type(original) in (int,float) and math.isfinite(original) and 0<=original<=10000),'无效的外部评分')
    check(rows or original is not None,'至少录入一条副词条或一个已有评分，空胚可在评分页试算')
    card=dict(uid=secrets.token_hex(9),created=today(),plan=p,
              item={'rows':[list(r) for r in rows],'name':short(item.get('name')),'set':short(item.get('set')),
                    'score':original,'source':short(item.get('source')) or '手动录入',
                    'role':short(item.get('role')),'note':short(item.get('note'),120)})
    if rows:
        calc=as_summary(p,rows)
        card['total']=round(calc['preview']['score'],6)
        # Older records may use another strategy. Keep that choice and expose a
        # separate XW-UID score for consistent sorting regardless of its scale.
        xw=calc if p['scheme']=='xw' else as_summary(dict(p,scheme='xw',target=35),rows)
        card['xwScore']=xw['preview']['score']
        card['matched']=calc['matched']
        card['full']=config(p)[0]['max_score']
    else:
        card.update(total=None,xwScore=None,matched=None,full=None)
    return card

def clean_prefs(obj,plans):
    if not isinstance(obj,dict):return {}
    favorites=obj.get('favorites',[])
    if not isinstance(favorites,list):favorites=[]
    prefs={'favorites':list(dict.fromkeys(i for i in favorites if isinstance(i,str) and i in ROLES)),
           'male':obj.get('male') is True,'condensed':obj.get('condensed') is True}
    if obj.get('plan'):
        try:prefs['plan']=clean_plan(obj['plan'],plans)
        except (Stop,KeyError,TypeError,ValueError,AttributeError,OverflowError):pass
    if isinstance(obj.get('teams'),dict):
        prefs['teams']={k:v for k,v in obj['teams'].items() if k in ROLES and type(v)==int and 0<=v<len(plans[k]['teams'])}
    return prefs

def read_library(path,plans):
    check(path.stat().st_size<16*1024**2,'声骸库大小异常')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    check(data.get('version')==2 and isinstance(data['cards'],list) and len(data['cards'])<=5000,'声骸库格式错误')
    cards=[];seen=set()
    for c in data['cards']:
        uid,stamp=c['uid'],c['created']
        check(isinstance(uid,str) and re.fullmatch('[0-9a-f]{18}',uid) and uid not in seen,'声骸记录编号异常')
        check(isinstance(stamp,str) and len(stamp)==19 and datetime.datetime.fromisoformat(stamp).isoformat(timespec='seconds')==stamp,'声骸保存时间异常')
        seen.add(uid)
        # Restore only the schema we write. Never trust stored totals or extra fields.
        rebuilt=make_card(c,plans)
        rebuilt.update(uid=uid,created=stamp)
        cards.append(rebuilt)
    return cards,clean_prefs(data.get('prefs',{}),plans)

def dump(path,obj):
    tmp=path.with_suffix('.new')
    with tmp.open('w',encoding='utf-8') as fp:
        json.dump(obj,fp,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(tmp,path)

class Vault:
    def __init__(self,folder,plans):
        self.plans=plans
        self.base=folder
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/'echoes.json'
        self.backup=folder/'echoes.previous.json'
        self.cards=[]; self.prefs={}; self.notice=''
        self.trash={}
        if not self.path.exists() and not self.backup.exists():return
        for path in (self.path,self.backup):
            try:
                self.cards,self.prefs=read_library(path,plans)
                if path!=self.path:
                    self.notice='已从上次备份恢复声骸库。'
                    if self.path.exists():
                        self.path.rename(folder/('damaged-'+secrets.token_hex(4)+'.json'))
                        self.notice+='已将损坏的主文件另存为 damaged 开头的文件。'
                    dump(self.path,dict(version=2,cards=self.cards,prefs=self.prefs))
                return
            except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError,Stop):pass
        raise Stop('声骸库和备份都无法读取，请先保留 user 下的两个 JSON 文件，不会覆盖。')

    def put(self,cards,prefs):
        check(len(cards)<=5000,'声骸库已达到 5000 件，请先导出后整理')
        obj=dict(version=2,cards=cards,prefs=prefs)
        if self.path.exists() and self.cards!=cards:
            dump(self.backup,dict(version=2,cards=self.cards,prefs=self.prefs))
        dump(self.path,obj)
        self.cards=cards; self.prefs=prefs
    def preferences(self,obj):
        prefs=clean_prefs(obj,self.plans)
        if self.prefs!=prefs:self.put(self.cards,prefs)
        return True
    def add(self,items,uid=None):
        check(isinstance(items,list) and 0<len(items)<=500,'单次请保存 1 至 500 件声骸')
        news=[make_card(d,self.plans) for d in items]
        if uid:
            check(len(news)==1,'每次只能修改一件')
            before=next((c for c in self.cards if c['uid']==uid),None)
            check(before,'这件声骸已移出库')
            news[0]['uid']=uid
            rows=[news[0] if c['uid']==uid else c for c in self.cards]
        else:rows=news+self.cards
        self.put(rows,self.prefs)
        return news
    def remove(self,uid):
        record=next((c for c in self.cards if c['uid']==uid),None)
        check(record,'这件声骸已移出库')
        self.put([c for c in self.cards if c['uid']!=uid],self.prefs)
        self.trash={uid:record}
        return True
    def undo(self,uid):
        check(uid in self.trash,'本次移除记录已失效')
        record=self.trash[uid]
        self.put([record]+self.cards,self.prefs)
        del self.trash[uid]
        return record
    def export(self):
        check(self.cards,'声骸库为空')
        name='EchoPilot-'+time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(2)+'.json'
        path=self.base/'exports'/name
        path.parent.mkdir(exist_ok=True)
        dump(path,dict(format='EchoPilot/2',date=today(),items=self.cards))
        return str(path)

