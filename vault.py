"""Private, portable local archive. Only structured ratings and preferences are saved."""
import datetime, json, os, math, secrets, time, re
from core import check, validate, Stop
from rating import MAINS, ROLES, as_summary, normalized, config

OWNERS = ('mine','reference','unknown')
MAX_GROUPS = 1000
MAX_LIBRARY_BYTES = 16*1024**2

def owner_of(item):
    owner=item.get('owner')
    if owner in OWNERS:return owner
    source=short(item.get('source'))
    return 'reference' if any(s in source for s in ('示例','样例','模拟')) else 'unknown'

def valid_id(v):
    return isinstance(v,str) and bool(re.fullmatch('[0-9a-f]{18}',v))

def valid_time(v):
    return isinstance(v,str) and len(v)==19 and datetime.datetime.fromisoformat(v).isoformat(timespec='seconds')==v

def check_ids(ids,known,lo=1,hi=5):
    check(isinstance(ids,list) and lo<=len(ids)<=hi and all(valid_id(k) for k in ids),
          f'请选择 {lo} 至 {hi} 件声骸')
    check(len(set(ids))==len(ids),'同一件声骸不能重复使用')
    check(all(k in known for k in ids),'部分声骸已移出库，请重新选择')

def group_fields(data,plans,known,allow_empty=False):
    check(isinstance(data,dict),'组合格式错误')
    role,team=data.get('role'),data.get('team')
    check(isinstance(role,str) and role in plans and type(team)==int and 0<=team<len(plans[role]['teams']),
          '请为组合选择角色和队伍')
    ids=data.get('uids')
    check_ids(ids,known,0 if allow_empty else 1)
    return dict(role=role,team=team,uids=ids[:])

def read_groups(raw,plans,known):
    check(isinstance(raw,list) and len(raw)<=MAX_GROUPS,'组合数量或格式异常')
    groups=[];seen=set()
    for g in raw:
        fields=group_fields(g,plans,known,True)
        uid,stamp,name=g.get('uid'),g.get('updated'),short(g.get('name'),40)
        check(valid_id(uid) and uid not in seen and valid_time(stamp) and isinstance(g.get('name'),str) and name,
              '组合标识或名称异常')
        seen.add(uid)
        groups.append(dict(fields,uid=uid,name=name,updated=stamp))
    return groups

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
                    'role':short(item.get('role')),'note':short(item.get('note'),120),
                    'owner':owner_of(item),'label':short(item.get('label'),24)})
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
    check(path.stat().st_size<=MAX_LIBRARY_BYTES,'声骸库大小异常')
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    check(data.get('version')==2 and isinstance(data['cards'],list) and len(data['cards'])<=5000,'声骸库格式错误')
    cards=[];seen=set()
    for c in data['cards']:
        uid,stamp=c['uid'],c['created']
        check(valid_id(uid) and uid not in seen,'声骸记录编号异常')
        check(valid_time(stamp),'声骸保存时间异常')
        seen.add(uid)
        # Restore only the schema we write. Never trust stored totals or extra fields.
        rebuilt=make_card(c,plans)
        rebuilt.update(uid=uid,created=stamp)
        cards.append(rebuilt)
    return cards,clean_prefs(data.get('prefs',{}),plans),read_groups(data.get('groups',[]),plans,seen)

def dump(path,obj):
    tmp=path.with_suffix('.new')
    with tmp.open('w',encoding='utf-8') as fp:
        json.dump(obj,fp,ensure_ascii=False,allow_nan=False,separators=(',',':'))
        fp.flush()
        os.fsync(fp.fileno())
    if tmp.stat().st_size>MAX_LIBRARY_BYTES:
        tmp.unlink()
        raise Stop('存档超过 16 MB，请先导出并整理声骸库')
    os.replace(tmp,path)

class Vault:
    def __init__(self,folder,plans):
        self.plans=plans
        self.base=folder
        folder.mkdir(parents=True,exist_ok=True)
        self.path=folder/'echoes.json'
        self.backup=folder/'echoes.previous.json'
        self.cards=[]; self.groups=[]; self.prefs={}; self.notice=''
        self.trash=None
        self.last_group=None
        if not self.path.exists() and not self.backup.exists():return
        for path in (self.path,self.backup):
            try:
                self.cards,self.prefs,self.groups=read_library(path,plans)
                if path!=self.path:
                    self.notice='已从上次备份恢复声骸库。'
                    if self.path.exists():
                        self.path.rename(folder/('damaged-'+secrets.token_hex(4)+'.json'))
                        self.notice+='已将损坏的主文件另存为 damaged 开头的文件。'
                    dump(self.path,dict(version=2,cards=self.cards,prefs=self.prefs,groups=self.groups))
                return
            except (OSError,ValueError,KeyError,TypeError,AttributeError,OverflowError,RecursionError,Stop):pass
        raise Stop('声骸库和备份都无法读取，请先保留 user 下的两个 JSON 文件，不会覆盖。')

    def put(self,cards,prefs,groups=None):
        if groups is None:groups=self.groups
        check(len(cards)<=5000,'声骸库已达到 5000 件，请先导出后整理')
        check(len(groups)<=MAX_GROUPS,'组合已达到 1000 套，请先整理')
        obj=dict(version=2,cards=cards,prefs=prefs,groups=groups)
        if self.path.exists() and (self.cards!=cards or self.groups!=groups):
            dump(self.backup,dict(version=2,cards=self.cards,prefs=self.prefs,groups=self.groups))
        dump(self.path,obj)
        self.cards=cards; self.prefs=prefs; self.groups=groups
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
            news[0]['created']=before['created']
            rows=[news[0] if c['uid']==uid else c for c in self.cards]
        else:rows=news+self.cards
        self.put(rows,self.prefs)
        return news
    def set_owner(self,ids,owner,label=None):
        check_ids(ids,{c['uid'] for c in self.cards},hi=500)
        check(owner in OWNERS,'请选择归属')
        chosen=set(ids);news=[]
        for c in self.cards:
            if c['uid'] not in chosen:continue
            a=dict(c['item'],owner=owner)
            if label is not None:a['label']=short(label,24)
            news.append(dict(c,item=a))
        by_id={c['uid']:c for c in news}
        self.put([by_id.get(c['uid'],c) for c in self.cards],self.prefs)
        return news
    def save_group(self,data):
        fields=group_fields(data,self.plans,{c['uid'] for c in self.cards})
        uid=data.get('uid')
        check(uid is None or uid=='' or valid_id(uid),'组合标识异常')
        if uid:check(any(g['uid']==uid for g in self.groups),'这套组合已删除')
        name=short(data.get('name'),40)
        check(isinstance(data.get('name'),str) and name,'请输入组合名称')
        check(not any(g['name']==name and g['role']==fields['role'] and g['uid']!=uid for g in self.groups),
              '该角色已有同名组合，请换个名称或打开原组合修改')
        new=dict(fields,uid=uid or secrets.token_hex(9),updated=today(),name=name)
        self.put(self.cards,self.prefs,[new]+[g for g in self.groups if g['uid']!=uid])
        return new
    def delete_group(self,uid):
        g=next((v for v in self.groups if v['uid']==uid),None)
        check(g,'这套组合已删除')
        self.put(self.cards,self.prefs,[v for v in self.groups if v['uid']!=uid])
        self.last_group=g
        return self.groups
    def restore_group(self,uid):
        g=self.last_group
        check(g and g['uid']==uid,'本次删除已失效')
        check(not any(x['name']==g['name'] and x['role']==g['role'] for x in self.groups),'同名组合已存在')
        known={c['uid'] for c in self.cards}
        self.put(self.cards,self.prefs,[dict(g,uids=[k for k in g['uids'] if k in known])]+self.groups)
        self.last_group=None
        return self.groups
    def remove_many(self,ids):
        check_ids(ids,{c['uid'] for c in self.cards},hi=500)
        chosen=set(ids)
        removed=[(i,c) for i,c in enumerate(self.cards) if c['uid'] in chosen]
        changes={};groups=[]
        for g in self.groups:
            if chosen.intersection(g['uids']):
                new=dict(g,uids=[k for k in g['uids'] if k not in chosen],updated=today())
                changes[g['uid']]=(g,new)
                groups.append(new)
            else:groups.append(g)
        self.put([c for c in self.cards if c['uid'] not in chosen],self.prefs,groups)
        token=ids[0] if len(ids)==1 else secrets.token_hex(9)
        self.trash=(token,removed,changes)
        return dict(token=token,groups=groups)
    def restore_many(self,token):
        check(self.trash and self.trash[0]==token,'本次移除记录已失效')
        _,removed,changes=self.trash
        cards=self.cards[:]
        for index,card in removed:cards.insert(index,card)
        groups=[]
        for g in self.groups:
            pair=changes.get(g['uid'])
            # Do not overwrite a group edited or removed after the deletion.
            groups.append(pair[0] if pair and g==pair[1] else g)
        self.put(cards,self.prefs,groups)
        self.trash=None
        return dict(cards=[c for _,c in removed],groups=groups,positions=[i for i,_ in removed])
    def remove(self,uid):
        self.remove_many([uid])
        return True
    def undo(self,uid):
        return self.restore_many(uid)['cards'][0]
    def append_archive(self,text):
        """Append an exported library atomically and remap every group to new IDs."""
        check(isinstance(text,str) and len(text.encode())<=MAX_LIBRARY_BYTES,'备份超过 16 MB')
        try:
            obj=json.loads(text.lstrip('\ufeff'))
            check(isinstance(obj,dict) and (obj.get('format')=='EchoPilot/2' or obj.get('version')==2),'请选择工坊备份')
            items=obj.get('items') if obj.get('format')=='EchoPilot/2' else obj.get('cards')
            check(isinstance(items,list) and len(items)<=5000 and (items or obj.get('groups')),'备份内容为空或超限')
            check(len(self.cards)+len(items)<=5000,'追加后将超过 5000 件，请改为勾选导入')
            lookup={};news=[]
            for original in items:
                key=original.get('uid')
                check(valid_id(key) and key not in lookup,'备份中有无效或重复的编号')
                card=make_card(original,self.plans)
                lookup[key]=card['uid']
                if valid_time(original.get('created')):card['created']=original['created']
                news.append(card)
            incoming=read_groups(obj.get('groups',[]),self.plans,lookup)
            names={(g['role'],g['name']) for g in self.groups};fresh=[]
            for g in incoming:
                name=g['name'];idx=2
                while (g['role'],name) in names:
                    suffix=f' ({idx})';idx+=1
                    name=g['name'][:40-len(suffix)]+suffix
                names.add((g['role'],name))
                fresh.append(dict(g,name=name,uid=secrets.token_hex(9),uids=[lookup[k] for k in g['uids']]))
        except (TypeError,KeyError,AttributeError,ValueError,OverflowError,RecursionError):
            raise Stop('备份格式异常，未改动声骸库') from None
        self.put(news+self.cards,self.prefs,fresh+self.groups)
        return dict(cards=news,groups=fresh)
    def export(self):
        check(self.cards or self.groups,'声骸库为空')
        name='EchoPilot-'+time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(2)+'.json'
        path=self.base/'exports'/name
        path.parent.mkdir(exist_ok=True)
        dump(path,dict(format='EchoPilot/2',date=today(),items=self.cards,groups=self.groups))
        return str(path)

