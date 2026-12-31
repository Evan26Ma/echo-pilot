"""Tests are isolated from the real library, real client, and the user's input devices."""
import json, sys, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from core import ROOT, STATS, Solver, Stop, DEMO, COST, Budget, progress
from backend import App, automation_limits, import_batch
from rating import MAINS, SETS, LEGACY, ROLES, config, source, as_summary, quick_score, MAXES, echo_catalog
from vault import Vault, make_card, clean_plan
from plans import generate
from loadout import recommend, echo_stats, species as species_key

PLANS=source('plans')
def sample(**change):
    p=dict(role='1311',team=0,slot=0,cost=4,main='暴击',target=35,scheme='xw',objective='tuner')
    p.update(change)
    return p
def card(name='共鸣回响·天演溯心',slot=0,rows=DEMO[0]+((2,116),),orig=30.15):
    t=PLANS['1311']['teams'][0]
    cost,main=t['slots'][slot]
    return dict(plan=sample(cost=cost,main=main,slot=slot),item=dict(rows=rows,score=orig,set=t['parts'][0]['name'],
            role='心',name=name,note='笔记',source='测试'))

class Scoring(unittest.TestCase):
    def test_catalog_hints_are_separate_and_match_every_lead(self):
        cat=echo_catalog()
        lookup={r['id']:r for r in cat}
        self.assertEqual(len(lookup),257)
        self.assertEqual(sum(r['cost'] is not None for r in cat),137)
        self.assertEqual([r['cost'] for r in cat],[r['cost'] for r in source('echoes')])
        for r in cat:
            self.assertEqual(r['costHint'],{0:1,1:3,2:4,3:4}[r['rarity']])
        for info in PLANS.values():
            for t in info['teams']:
                self.assertEqual(t['firstCost'],lookup[str(t['firstId'])]['costHint'])

    def test_every_guide_has_five_distinct_species_in_catalog(self):
        for uid,info in PLANS.items():
            for i,t in enumerate(info['teams']):
                plan=sample(role=uid,team=i,slot=t['lead'],cost=t['firstCost'],
                            main=t['slots'][t['lead']][1],scheme='team')
                cards=[]
                for species in echo_catalog():
                    for cost,main in set((k,m) for k,m in t['slots']):
                        if species['costHint']!=cost:continue
                        for part in t['parts']:
                            if part['name'] in species['sets']:
                                cards.append(dict(uid=str(len(cards)),plan=dict(cost=cost,main=main),
                                         item=dict(rows=DEMO[0]+((8,100),),name=species['name'],set=part['name'])))
                result=recommend(cards,PLANS,dict(plan=plan,strict=True,erMin=50))
                self.assertEqual(result['count'],5,(uid,t['name']))
                self.assertEqual(result['erMissing'],0)
                chosen=[species_key(cards[int(x['uid'])]['item']['name']) for x in result['picks']]
                self.assertEqual(len(set(chosen)),5)
                self.assertEqual(chosen[t['lead']],species_key(t['first']))
                self.assertEqual(result['counts'],tuple(x['count'] for x in t['parts']))

    def test_roster_plans_and_assets(self):
        self.assertEqual(PLANS,generate())
        self.assertEqual(len(ROLES),63)
        self.assertEqual(set(PLANS),set(ROLES))
        n=der=0
        for uid,info in PLANS.items():
            c=ROLES[uid]
            for key in ('avatar','portrait','maleAvatar','malePortrait'):
                if key in c:self.assertTrue((ROOT/c[key]).is_file())
            for j,t in enumerate(info['teams']):
                n+=1
                der+=int(t['inferred'])
                self.assertEqual(len(set(t['members'])),3,(c['name'],t['members']))
                self.assertEqual(sum(k for k,_ in t['slots'])<=12,True)
                self.assertTrue((ROOT/'art'/'echoes'/(str(t['firstId'])+'.webp')).is_file())
                self.assertTrue(t['skill'] and t['sub'] and t['why'])
                self.assertEqual(t['firstCost'],t['slots'][t['lead']][0])
                self.assertEqual(t['layout'],''.join(str(k) for k,_ in t['slots']))
                for i,(k,main) in enumerate(t['slots']):
                    for m in t['options'][i]:
                        p=sample(role=uid,cost=k,main=m,team=j,slot=i,scheme='team')
                        conf,ok=config(p);self.assertTrue(ok)
                        prev=quick_score(conf,[])
                        self.assertAlmostEqual(prev['main_score'],10)
                        self.assertAlmostEqual(prev['maximum'],50)
                        self.assertAlmostEqual(prev['ceiling'],50)
                        p['scheme']='xw'
                        self.assertLessEqual(as_summary(p,DEMO[0])['preview']['score'],50.01)
        self.assertEqual((n,der),(170,6))

    def test_video_decisions_and_all_scales(self):
        s=Solver(None,lambda:None)
        try:
            s.config=config(sample())[0]
            h,l=(s.solve(echo) for echo in DEMO)
            self.assertEqual(h['decision'],'upgrade')
            self.assertEqual(round(h['preview']['score'],2),30.14)
            self.assertEqual(round(h['current_probability']*100,2),10.46)
            self.assertEqual(l['decision'],'abandon')
            self.assertEqual(s.solve(DEMO[0]+((2,116),))['decision'],'keep')
            legacy=next((k,v) for k,vm in LEGACY.items() for v in vm if v['value']==120)
            examples=[sample(),sample(scheme='team'),sample(scheme='p11',target=70),
                      sample(role=legacy[0],scheme=legacy[1]['key'],target=legacy[1]['target'])]
            for p in examples:
                s.config=config(p)[0]
                for k in range(0,13,5):
                    rows=[(i,MAXES[i]) for i in range(k,min(13,k+5))]
                    fast=quick_score(s.config,rows)
                    slow=s.solve(rows)['preview']
                    self.assertEqual(fast['contributions'],slow['contributions'])
                    for key in ('main_score','score','maximum'):
                        self.assertAlmostEqual(fast[key],slow[key])
        finally:s.close()

    def test_xw_single_echo_contributions_and_cent_boundaries(self):
        p=sample(role='1213',cost=1,main='攻击')
        rows=[(0,99),(1,186),(2,101),(9,94),(5,50)]
        preview=as_summary(p,rows)['preview']
        self.assertEqual(preview['main_parts'],[6.0,0])
        self.assertEqual(preview['contributions'],[12.73,9.97,7.52,4.93,3.75])
        self.assertEqual((preview['sub_score'],preview['score'],preview['ceiling']),(38.9,44.9,44.9))
        self.assertEqual(as_summary(p,[])['preview']['score'],6)
        s=Solver(None,lambda:None)
        try:
            for goal,decision in [(44.89,'keep'),(44.90,'keep'),(44.91,'abandon')]:
                p['target']=goal
                s.config=config(p)[0]
                self.assertEqual(s.solve(rows)['decision'],decision)
                self.assertEqual(as_summary(p,rows)['decision'],decision)
        finally:s.close()

    def test_xw_cost_bases_and_non_matching_main(self):
        for k,m,base in [(1,'攻击',82.181),(3,'导电伤害加成',82.882),(4,'暴击',86.132)]:
            q=as_summary(sample(cost=k,main=m),DEMO[0])['preview']
            self.assertEqual(q['base'],base)
        q=as_summary(sample(),DEMO[0])['preview']
        self.assertEqual(q['main_parts'],[6.38,2.17])
        self.assertEqual((q['score'],q['sub_score'],q['ceiling']),(30.14,21.59,37.88))
        different=as_summary(sample(cost=3,main='冷凝伤害加成'),DEMO[0])
        self.assertFalse(different['matched'])
        self.assertEqual(different['preview']['score'],as_summary(sample(cost=3,main='导电伤害加成'),DEMO[0])['preview']['score'])
        zero=as_summary(sample(role='1213',cost=1,main='防御'),DEMO[0])
        self.assertFalse(zero['matched'])
        self.assertEqual(zero['preview']['main_score'],0)
        self.assertEqual(zero['preview']['score'],22.05)

    def test_validation(self):
        for kw in [dict(cost=2),dict(cost=3),dict(main='冷凝伤害加成'),dict(scheme='p5',role='1505'),
                   dict(team=-1),dict(slot=5),dict(role='0'),dict(target=float('inf')),dict(target=0),dict(target=51),
                   dict(objective='test'),dict(scheme='team',cost=1,main='生命')]:
            with self.subTest(kw),self.assertRaises(Stop):clean_plan(sample(**kw),PLANS)
        for rows in (((0,63),(0,69)),((5,0),),((9,1160),),((0,10.5),),((7,520),)):
            with self.assertRaises(Stop):as_summary(sample(),rows)

class Storage(unittest.TestCase):
    def setUp(self):
        base=Path(os.environ.get('TEMP',''))
        if base.drive.upper()!='F:':base=ROOT/'diagnostics'
        base.mkdir(exist_ok=True,parents=True)
        self.temp=tempfile.TemporaryDirectory(dir=base)
        self.folder=Path(self.temp.name)
        self.app=App(self.folder,lambda m:None,True)
        self.v=self.app.vault
    def tearDown(self):
        self.app.free()
        self.temp.cleanup()

    def test_vault_round_trip(self):
        docs=[card(),card(rows=(),orig=0)]
        first,external=self.v.add(docs)
        self.assertIsNone(external['total'])
        self.assertEqual(external['item']['score'],0)
        self.assertEqual(first['total'],37.88)
        self.assertEqual(first['xwScore'],37.88)
        self.assertEqual(first['item']['score'],30.15)
        self.assertIsNone(external['xwScore'])
        self.v.preferences(dict(plan=sample(),favorites=['1311','1311','bogus'],male=True,teams={'1311':1,'1310':-4}))
        uid=first['uid']
        self.v.add([card('修改后')],uid)
        self.assertEqual(self.v.cards[0]['item']['name'],'修改后')
        self.v.remove(uid);self.assertEqual(len(self.v.cards),1)
        self.v.undo(uid);self.assertEqual(len(self.v.cards),2)
        path=Path(self.v.export());out=import_batch(path.read_text('utf-8'),PLANS)
        self.assertEqual(len(out),2)
        self.assertEqual(out[0]['note'],'笔记')
        self.assertEqual(out[1]['score'],0)
        v2=Vault(self.folder,PLANS)
        self.assertEqual(v2.cards,self.v.cards)
        self.assertEqual(v2.prefs['favorites'],['1311'])
        self.assertEqual(v2.prefs['teams'],{'1311':1})
        self.assertFalse(v2.notice)

    def anna_group(self):
        items=json.loads((ROOT/'examples'/'04-安娜-逆光跃彩之约.json').read_text('utf-8-sig'))['items']
        saved=self.app.handle('save',dict(items=items))
        return dict(name='逆光 · 日常',role='1213',team=0,uids=[c['uid'] for c in saved[:5]])

    def test_saved_groups_reopen_rescore_and_swap_without_copies(self):
        g=self.anna_group()
        call=self.app.handle
        result=call('groupScore',g)
        self.assertEqual([x['score'] for x in result['picks']],[41.81,41.37,41.85,44.13,39.92])
        self.assertEqual((result['total'],result['stats']['共鸣效率'],result['warnings']),(209.08,10,[]))
        rec=call('saveGroup',g)
        self.assertEqual(Vault(self.folder,PLANS).groups,[rec])
        self.assertEqual(call('bootstrap',{})['groups'],[rec])
        rec=dict(rec,uids=rec['uids'][:])
        rec['uids'][3]=self.v.cards[5]['uid']
        self.assertEqual(call('groupScore',rec)['total'],202.63)
        self.assertEqual(call('groupScore',rec)['stats']['共鸣效率'],20)
        self.assertEqual(self.v.groups[0]['uids'],g['uids'])
        updated=call('saveGroup',rec)
        self.assertEqual((len(self.v.cards),len(self.v.groups)),(7,1))
        self.assertEqual(updated['uid'],rec['uid'])
        self.assertEqual(Vault(self.folder,PLANS).groups,[updated])
        other=call('groupScore',dict(rec,role='1311'))
        self.assertNotEqual(other['total'],202.63)
        self.assertEqual([p['uid'] for p in other['picks']],rec['uids'])
        # Editing the same item changes the group without taking new screenshots.
        changed=self.v.cards[5]
        call('save',dict(items=[dict(changed,item=dict(changed['item'],rows=[] ,score=987))],uid=changed['uid']))
        result=call('groupScore',updated)
        self.assertEqual((result['scored'],result['total']),(4,164.95))
        self.assertIsNone(result['picks'][3]['score'])
        self.assertTrue(any('原分' in w for w in result['warnings']))

    def test_groups_removal_and_undo_do_not_discard_other_edits(self):
        g=self.anna_group()
        call=self.app.handle
        a=call('saveGroup',g)
        b=call('saveGroup',dict(g,name='另一套'))
        orig=self.v.cards[:]
        deleted=call('deleteMany',dict(uids=g['uids'][::2]))
        self.assertEqual(len(self.v.cards),4)
        self.assertEqual([x['uids'] for x in Vault(self.folder,PLANS).groups],[g['uids'][1::2]]*2)
        revised=call('saveGroup',dict(b,uids=[orig[6]['uid']]))
        restored=call('restoreMany',dict(token=deleted['token']))
        self.assertEqual(restored['positions'],[0,2,4])
        self.assertEqual(self.v.cards,orig)
        self.assertEqual(self.v.groups,[revised,a])
        with self.assertRaises(Stop):call('restoreMany',dict(token=deleted['token']))
        self.assertEqual(call('deleteGroup',a),[revised])
        self.assertEqual(len(self.v.cards),7)
        self.assertEqual(call('restoreGroup',a),[a,revised])
        call('deleteMany',dict(uids=g['uids']))
        self.assertEqual(call('groupScore',self.v.groups[0])['scored'],0)
        self.assertEqual(Vault(self.folder,PLANS).groups[0]['uids'],[])

    def test_ownership_old_database_and_pool_filters(self):
        g=self.anna_group()
        call=self.app.handle
        self.assertTrue(all(x['item']['owner']=='reference' for x in self.v.cards))
        rules=dict(plan=self.v.cards[0]['plan'],owner='mine')
        self.assertEqual(call('recommend',rules)['count'],0)
        chosen=call('setOwner',dict(uids=g['uids'],owner='mine',label='主号'))
        self.assertEqual(len(chosen),5)
        self.assertEqual(call('recommend',rules)['total'],209.08)
        self.assertEqual(self.v.cards[5]['item']['owner'],'reference')
        self.assertEqual(Vault(self.folder,PLANS).cards[2]['item']['label'],'主号')
        raw=json.loads(self.v.path.read_text('utf8'))
        raw.pop('groups')
        for x in raw['cards']:
            x['item'].pop('owner');x['item'].pop('label')
        raw['cards'][0]['item']['source']='旧版手动录入'
        self.v.path.write_text(json.dumps(raw),'utf8')
        v=Vault(self.folder,PLANS)
        self.assertEqual(v.groups,[])
        self.assertEqual([x['item']['owner'] for x in v.cards[:2]],['unknown','reference'])

    def test_group_validation_and_backup_round_trip(self):
        g=self.anna_group();call=self.app.handle
        call('setOwner',dict(uids=g['uids'],owner='mine',label='自用'))
        original=call('saveGroup',g)
        before=self.v.path.read_bytes()
        for bad in (g,dict(g,name=' '),dict(g,name={}),dict(g,role='x'),dict(g,team=-1),
                    dict(g,uids=[]),dict(g,uids=['a'*18]),dict(g,uids=g['uids'][:1]*2),
                    dict(g,uids=g['uids']+[self.v.cards[6]['uid']])):
            with self.assertRaises(Stop):call('saveGroup',bad)
        exported=Path(call('export',{})).read_text('utf8')
        self.assertEqual(import_batch(exported)[0]['label'],'自用')
        self.assertEqual(import_batch(before.decode())[0]['owner'],'mine')
        for bad in ({'uids':['b'*18]},{'uids':g['uids'][:1]*2},{'name':None}):
            obj=json.loads(exported);obj['groups'][0].update(bad)
            with self.assertRaises(Stop):call('appendArchive',dict(text=json.dumps(obj)))
        self.assertEqual(before,self.v.path.read_bytes())
        copy=call('appendArchive',dict(text=exported))
        group=copy['groups'][0]
        self.assertNotEqual(group['uid'],original['uid'])
        self.assertEqual(group['name'],original['name']+' (2)')
        self.assertFalse(set(group['uids']).intersection(g['uids']))
        self.assertEqual(group['uids'],[c['uid'] for c in copy['cards'][:5]])
        self.assertEqual(call('groupScore',group)['total'],209.08)
        self.assertEqual(Vault(self.folder,PLANS).groups,self.v.groups)
        clone=call('appendArchive',dict(text=before.decode()))
        self.assertEqual(clone['groups'][0]['name'],original['name']+' (3)')

    def test_old_schemes_keep_their_plan_and_do_not_control_xw_scores(self):
        old=card(orig=0)
        old['plan']['scheme']='team'
        rec=self.v.add([old])[0]
        self.assertNotEqual(rec['total'],rec['xwScore'])
        data=json.loads(self.v.path.read_text('utf8'))
        data['cards'][0].update(xwScore=99,total=999)
        self.v.path.write_text(json.dumps(data),encoding='utf8')
        snap=self.v.path.read_bytes()
        loaded=Vault(self.folder,PLANS).cards[0]
        self.assertEqual(loaded['plan']['scheme'],'team')
        self.assertEqual(loaded['item']['score'],0)
        self.assertEqual(loaded['xwScore'],37.88)
        self.assertEqual(loaded,rec)
        self.assertEqual(snap,self.v.path.read_bytes())

    def test_invalid_batch_never_partially_writes(self):
        self.v.add([card()])
        before=self.v.path.read_bytes()
        for batch in ([card(),card(rows=(),orig=None)],[card(orig=-1)],[card(rows=[[12,10]])],[card()]*501):
            with self.assertRaises(Stop):self.v.add(batch)
            self.assertEqual(before,self.v.path.read_bytes())
        fake=card();fake['plan'].update(running=True,view='auto',token='xyz')
        cleaned=import_batch(json.dumps({'format':'EchoPilot/2','items':[fake]}))[0]
        self.assertEqual(cleaned['plan'],sample())
        fake['plan']['team']=1000
        with self.assertRaises(Stop):import_batch(json.dumps({'format':'EchoPilot/2','items':[fake]}))

    def test_corrupted_main_recovers_last_backup(self):
        self.v.add([card()]);self.v.add([card()])
        self.v.path.write_text('{bad json','utf-8')
        v=Vault(self.folder,PLANS)
        self.assertTrue(v.notice)
        self.assertEqual(len(v.cards),1)
        self.assertTrue(list(self.folder.glob('damaged-*.json')))
        self.assertEqual(Vault(self.folder,PLANS).cards,v.cards)
        self.assertFalse(Vault(self.folder,PLANS).notice)

    def test_library_rebuilds_scores_and_filters_preferences(self):
        record,=self.v.add([card()])
        data=json.loads(self.v.path.read_text('utf-8'))
        data['cards'][0].update(total=50000,extra='ignore')
        data['prefs']=dict(favorites=['1311',{},'1311','x'],teams={'1311':-1,'x':0},plan={'role':'bad'},male='false')
        self.v.path.write_text(json.dumps(data),'utf-8')
        v=Vault(self.folder,PLANS)
        self.assertEqual(v.cards,[record])
        self.assertEqual(v.prefs,dict(favorites=['1311'],teams={},male=False,condensed=False))
        self.assertFalse(v.notice)

    def test_corrupt_metadata_never_overwrites_both_copies(self):
        self.v.add([card(),card()])
        src=json.loads(self.v.path.read_text('utf-8'))
        for key,invalid in [('created','<u>invalid</u>'),('uid','broken'),('uid',src['cards'][1]['uid'])]:
            with self.subTest(key=key,value=invalid):
                data=json.loads(json.dumps(src))
                data['cards'][0][key]=invalid
                content=json.dumps(data).encode()
                for path in (self.v.path,self.v.backup):path.write_bytes(content)
                with self.assertRaises(Stop):Vault(self.folder,PLANS)
                for path in (self.v.path,self.v.backup):self.assertEqual(path.read_bytes(),content)

    def test_duplicate_species_and_missing_lead(self):
        self.v.add([card(),card('绝息魄',1),card('异相·绝息魄',2),card('霁息兽尊·首',3),card('玉冥蛇',4)])
        params={'plan':sample()}
        result=self.app.handle('recommend',params)
        self.assertEqual(result['count'],4)
        self.v.add([card('解形煞',2)])
        result=self.app.handle('recommend',params)
        self.assertEqual(result['count'],5)
        self.assertEqual(len(set(x['uid'] for x in result['picks'])),5)
        self.v.remove(result['picks'][0]['uid'])
        self.assertIsNone(self.app.handle('recommend',params)['picks'][0])
        with self.assertRaises(Stop):self.app.handle('recommend',dict(params,mains=['攻击']*5))

    def test_minimum_energy_changes_pick_and_totals(self):
        docs=[card(),card('绝息魄',1),card('解形煞',2),card('霁息兽尊·首',3),card('玉冥蛇',4)]
        docs+=[card('玉冥蛇',4,rows=((0,63),(1,126),(7,430),(3,100),(8,124)))]
        added=self.v.add(docs)
        def get(er):
            return self.app.handle('recommend',dict(plan=sample(),erMin=er))
        a,b,c=get(0),get(12.4),get(12.5)
        self.assertGreater(a['total'],b['total'])
        self.assertEqual(a['stats']['暴击'],71.5)
        self.assertEqual(a['stats']['攻击%'],94)
        self.assertEqual(a['stats']['攻击'],350)
        self.assertEqual(a['stats']['生命'],6710)
        self.assertEqual(a['stats']['导电伤害加成'],60)
        self.assertNotIn(added[-1]['uid'],{x['uid'] for x in a['picks']})
        self.assertIn(added[-1]['uid'],{x['uid'] for x in b['picks']})
        self.assertEqual(b['stats']['共鸣效率'],12.4)
        self.assertEqual(b['erMissing'],0)
        self.assertEqual(c['erMissing'],.1)
        self.assertEqual(b['picks'],c['picks'])
        for n in [-.1,126.1,1.23,'10',True,float('nan')]:
            with self.assertRaises(Stop):get(n)
        er=card('解形煞',1,rows=((0,63),(1,126),(7,430),(3,100),(8,124)))
        er['plan']['main']='共鸣效率'
        self.assertEqual(echo_stats([er])['共鸣效率'],44.4)

    def test_anna_practice_keeps_the_vault_unchanged(self):
        self.v.add([card()])
        self.app.ticket=object()
        before={p.name:p.read_bytes() for p in self.folder.iterdir() if p.is_file()}
        old=self.app.ticket
        data=self.app.handle('practice',{})
        self.assertEqual(len(data['cards']),7)
        self.assertEqual([(r['erMin'],r['stats']['共鸣效率'],r['erMissing']) for r in data['plans']],
                         [(0,10,0),(20,20,0),(25,20,5)])
        for r in data['plans']:
            self.assertEqual((r['count'],list(r['counts']),r['skipped']),(5,[5],{'其他套装':1}))
            self.assertTrue(all(c['uid']!=self.v.cards[0]['uid'] for c in r['picks']))
        self.assertGreater(data['plans'][0]['total'],data['plans'][1]['total'])
        self.assertEqual(len(self.v.cards),1)
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.folder.iterdir() if p.is_file()})
        self.assertIs(self.app.ticket,old)
        self.assertIsNone(self.app.reader)
        self.assertIsNone(self.app.solver)

    def test_anna_example_switches_only_within_reverse_light(self):
        text=(ROOT/'examples'/'04-安娜-逆光跃彩之约.json').read_text(encoding='utf8')
        parts=self.app.handle('parse',dict(text=text))
        self.assertEqual(len(parts),7)
        added=self.app.handle('save',dict(items=[dict(plan=i['plan'],item=i) for i in parts]))
        self.assertTrue(all(i['plan']['role']=='1213' for i in added))
        p=sample(role='1213',team=0,cost=3,slot=1,main='热熔伤害加成')
        for threshold,expected,missing in [(0,10,0),(20,20,0),(25,20,5)]:
            with self.subTest(er=threshold):
                r=self.app.handle('recommend',dict(plan=p,erMin=threshold))
                self.assertEqual((r['count'],r['stats']['共鸣效率'],r['erMissing']),(5,expected,missing))
                self.assertEqual(r['skipped'],{'其他套装':1})
                names=[next(a['item']['name'] for a in added if a['uid']==pick['uid']) for pick in r['picks']]
                self.assertEqual(names[0],'海维夏')
                self.assertEqual(set(names[1:3]),{'重工铁蹄','锯袭铁影'})
                self.assertEqual(set(names[3:]),{'莳植熊蜂','岩蛛S4型'})

    def test_diagnostics_never_touches_real_client(self):
        for op in ('preflight','start','capture','tryInput','windowStatus'):
            with self.assertRaisesRegex(Stop,'自检禁止'):self.app.handle(op,{})
        self.assertTrue(self.app.handle('bootstrap',{})['test'])
        self.assertTrue(self.app.handle('invalidate',{}))

    def test_reverse_match_by_main_cost_sonata_and_lead(self):
        docs=card('解形煞',1)
        res=self.app.handle('suitable',docs)
        self.assertTrue(res['known'] and res['setKnown'])
        self.assertIn('1311',[g['role'] for g in res['groups']])
        self.assertFalse(self.v.cards)
        docs['plan']['main']='共鸣效率';docs['item']['set']='茜染怀想之花'
        res=self.app.handle('suitable',docs)
        group=next(g for g in res['groups'] if g['role']=='1505')
        self.assertTrue(any(x['plan']['team']==1 and x['slots']==[1] and x['lead'] for x in group['choices']))
        docs['item']['set']='隐世回光'
        with self.assertRaises(Stop):self.app.handle('suitable',docs)
        with self.assertRaises(Stop):self.app.handle('suitable',card('解形煞',0))
        with self.assertRaises(Stop):self.app.handle('suitable',card(rows=[]))

    def test_inferred_cost_is_disclosed_and_conflicts_are_rejected(self):
        doc=card('惊蛰猎手',3)
        doc['item']['set']='彻空冥雷'
        result=self.app.handle('suitable',doc)
        self.assertTrue(result['inferred'] and result['known'])
        with self.assertRaisesRegex(Stop,'推算'):
            self.app.handle('suitable',card('惊蛰猎手',0))

    def test_one_piece_lead_sonata_exclusion(self):
        t=PLANS['1308']['teams'][0]
        self.assertEqual(t['slotSets'][t['lead']],['碎梦亡鬼之魇'])
        self.assertTrue(all('碎梦亡鬼之魇' not in x for i,x in enumerate(t['slotSets']) if i!=t['lead']))
        for i,(cost,main) in enumerate(t['slots']):
            p=sample(role='1308',slot=i,cost=cost,main=main,scheme='team')
            d=dict(plan=p,pieces=1,tuners=10,xp=4500,tag=False,ready=True,sonata=t['slotSets'][i][0])
            automation_limits(d,PLANS)
            self.assertEqual(self.app.slot_spec(p,d['sonata'])['primary'],i==t['lead'])
            d['sonata']='彻空冥雷' if i==t['lead'] else '碎梦亡鬼之魇'
            with self.assertRaises(Stop):automation_limits(d,PLANS)

class Guards(unittest.TestCase):
    def test_budget_and_progress(self):
        b=Budget(1,10,4500);b.begin();b.reserve(0)
        self.assertEqual((b.used,b.spent,b.count),(10,4500,1))
        for n in (1,5):
            with self.assertRaises(Stop):b.reserve(n)
        self.assertEqual((b.used,b.spent),(10,4500))
        b=Budget(1,50,143000);b.begin()
        for n in range(5):b.reserve(n)
        self.assertEqual(b.spent,sum(COST))
        progress(DEMO[0][:2],DEMO[0][:3])
        for after in (DEMO[0][:2],DEMO[0],DEMO[1][:3]):
            with self.assertRaises(Stop):progress(DEMO[0][:2],after)

    def test_limits(self):
        d=dict(plan=sample(),pieces=1,tuners=10,xp=4500,tag=False,ready=True,sonata='衔梦照世之心')
        plan,conf,sonata,budget,tag=automation_limits(d,PLANS)
        self.assertFalse(tag)
        for change in [dict(ready=False),dict(plan=sample(slot=3)),dict(plan=sample(cost=1,main='攻击')),
                       dict(sonata='隐世回光'),dict(tuners=0),dict(pieces=True),dict(xp=4499),
                       dict(plan=sample(main='生命')),dict(plan=sample(main='暴击伤害',slot=2))]:
            with self.subTest(change),self.assertRaises(Stop):automation_limits(dict(d,**change),PLANS)

    def test_cloud_window_can_use_budget_after_explicit_selection(self):
        d=dict(plan=sample(),sonata='衔梦照世之心',openOnly=True,windowTarget='cloud')
        plan,conf,sonata,budget,tag=automation_limits(d,PLANS)
        self.assertEqual((plan['role'],sonata,budget,tag),('1311','衔梦照世之心',None,False))
        spending=dict(d)
        spending.pop('openOnly')
        spending.update(pieces=1,tuners=10,xp=4500,ready=True,tag=False)
        plan,conf,sonata,budget,tag=automation_limits(spending,PLANS)
        self.assertEqual((plan['role'],sonata,budget.pieces,budget.tuners,budget.xp,tag),
                         ('1311','衔梦照世之心',1,10,4500,False))
        with self.assertRaises(Stop):
            automation_limits(dict(d,windowTarget='unknown'),PLANS)
if __name__=='__main__':unittest.main()

