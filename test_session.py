"""No real game is accessed. Exercise the controller against deterministic transitions."""
import time
import unittest
import os
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import session
from session import Session, _bag_data, _bag_sonata
from core import DEMO, Stop, Budget
from reader import Reader, canonical, marks

ECHO='影烁者'
SET='长路启航之星'
ROWS=DEMO[0]+((2,116),)
FIX=Path(os.environ.get("ECHO_PILOT_BUILD", r"F:\AI\tmp\echopilot2")) / 'win/fixtures'

class FakeWindow:
    h,pid,armed,navigation_only=6,23,False,False
    stage=False
    level=0
    page='bag'
    locked=False
    discarded=False
    ignore=False
    skip=False
    wrong_step=False
    wrong_button=False
    dirty=False
    unexpected=False
    order='等级顺序'
    def __init__(self):
        self.sent=[]
        self.frames=0
    def binding(self):return (self.h,self.pid,500,88,(10,20,1930,1100))
    def frame(self):self.frames+=1;return self
    def wait(self,seconds):pass
    def click(self,x,y):
        assert self.armed
        self.sent.append((x,y))
        if self.ignore:return
        if x==1718:
            assert self.page=='bag' and self.level==0
            self.page='enhance'
        elif x==526:
            assert self.page=='enhance' and not self.stage
            self.stage=True
        elif x==433:
            assert self.page=='enhance' and self.stage
            self.stage=False
            self.level+=10 if self.skip else 5
            if self.unexpected:self.page='unknown'
        elif x==264:
            assert self.page=='bag'
            self.discarded=False;self.level=0
        else:raise AssertionError((x,y))
    def key(self,k):
        assert self.armed and not self.navigation_only
        self.sent.append(k)
        if k==27:self.page='bag'
        elif k==90:self.discarded=True
        elif k==67:self.locked=True
        else:raise AssertionError('unexpected key')

class ReadGame:
    def bag(self,i):return i.page=='bag'
    def zero(self,i):return i.level==0
    def header(self,i):return i.page=='enhance'
    def text(self,i,rect,*args):
        return {285:i.order,201:ECHO,247:'攻击',321:'强化' if i.wrong_button else '强化并调谐',
                464:'取消放入' if i.dirty else '阶段放入'}.get(rect[0],'')
    def target(self,i,n):return i.stage and not i.wrong_step and i.level==5*n
    def rows(self,i):return ROWS[:i.level//5]

class Policy:
    decisions=('upgrade',)*5+('keep',)
    def solve(self,rows):return {'decision':self.decisions[len(rows)]}

class SessionTests(unittest.TestCase):
    def setUp(self):
        self.g=FakeWindow()
        self.s=Policy()
        self.log=[];self.results=[]
        self.b=Budget(1,50,143000)
        self.session=Session(self.g,ReadGame(),self.s,self.b,self.log.append,
             lambda rows,d:self.results.append((rows,d)),cost=1,main='攻击',sets=[SET])
        self.patch=patch.multiple(session,_bag_data=lambda r,i,strict:(ECHO,1,'攻击'),_bag_sonata=lambda r,i:SET,
                 _enhance_data=lambda r,i,strict:(ECHO,1,'攻击',i.level),marks=lambda i:(i.locked,i.discarded))
        self.patch.start()
        self.addCleanup(self.patch.stop)
    def prepare(self):
        t=self.session.preflight()
        self.assertEqual(self.g.frames,2)
        self.assertEqual(self.g.sent,[])
        self.g.armed=True
        return t
    def test_trial(self):
        t=self.prepare();self.g.navigation_only=True
        self.assertEqual(self.session.try_input(t),ECHO)
        self.assertEqual(self.g.sent,[(1718,987)])
        self.assertEqual(self.b,Budget(1,50,143000))
        with self.assertRaises(Stop):self.session.try_input(t)
        with self.assertRaises(Stop):self.session.run(t)
        self.assertEqual(len(self.g.sent),1)
    def test_zero_budget_navigation_has_no_spend_authority(self):
        # Public preflight and trial interface. No resource settings or solver needed.
        trial=Session(self.g,ReadGame(),None,None,self.log.append,lambda *_:None,
                      cost=1,main='攻击',sets=[SET])
        self.g.order='获得时间顺序'
        ticket=trial.preflight()
        self.assertEqual(self.g.sent,[])
        self.g.armed=True
        with self.assertRaises(Stop):self.session.run(dict(ticket))
        self.assertEqual(self.g.sent,[])
        self.g.navigation_only=True
        self.assertEqual(trial.try_input(ticket),ECHO)
        with self.assertRaises(Stop):trial.try_input(ticket)
        self.assertEqual(self.g.sent,[(1718,987)])
    def test_preflight_without_materials_can_only_open_once(self):
        from backend import App
        from contextlib import contextmanager
        from tempfile import TemporaryDirectory
        from core import ROOT
        @contextmanager
        def window(armed,stop,*,navigation_only=False):
            self.g.armed=armed
            self.g.navigation_only=navigation_only
            self.g.info=lambda:'本地样例'
            yield self.g
        req=dict(plan=dict(role='1210',team=0,slot=3,cost=1,main='攻击',scheme='xw',
                           target=35,objective='tuner'),sonata=SET,openOnly=True)
        with TemporaryDirectory(dir=ROOT) as tmp,patch.object(session,'Window',window):
            app=App(Path(tmp),self.log.append)
            app.reader=ReadGame()
            self.addCleanup(app.free)
            response=app.handle('preflight',req)
            self.assertTrue(response['openOnly'])
            self.assertEqual((response['pieces'],response['tuners'],response['xp']),(0,0,0))
            with self.assertRaisesRegex(Stop,'试按'):
                app.handle('start',dict(token=response['token'],spend=True))
            self.assertEqual(self.g.sent,[])
            for extra in [dict(spend=True),dict(tuners=10),dict(ready=True),dict(tag=True)]:
                with self.subTest(extra=extra),self.assertRaises(Stop):
                    app.handle('preflight',dict(req,**extra))
            response=app.handle('preflight',req)
            trial=dict(token=response['token'],openOnly=True)
            self.assertEqual(app.handle('tryInput',trial)['name'],ECHO)
            with self.assertRaises(Stop):app.handle('tryInput',trial)
            self.assertEqual(self.g.sent,[(1718,987)])
    def test_exact_five_stages_then_lock(self):
        self.session.run(self.prepare())
        self.assertEqual((self.b.spent,self.b.used,self.b.count),(143000,50,1))
        self.assertEqual(self.g.sent,[(1718,987)]+[(526,699),(433,990)]*5+[67])
        self.assertTrue(self.g.locked)
        self.assertEqual([len(rows) for rows,d in self.results],[1,2,3,4,5])
    def test_single_step_budget(self):
        self.b.tuners=10;self.b.xp=4500
        with self.assertRaisesRegex(Stop,'预算'):self.session.run(self.prepare())
        self.assertEqual((self.b.used,self.b.spent),(10,4500))
        self.assertEqual(self.g.sent,[(1718,987),(526,699),(433,990)])
    def test_fail_no_discard(self):
        self.s.decisions=('upgrade','abandon')
        self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699),(433,990),27])
        self.assertFalse(self.g.discarded)
    def test_multiple_and_optional_tag(self):
        self.s.decisions=('upgrade','abandon')
        self.b.pieces=2;self.session.tag=True
        self.session.run(self.prepare())
        one=[(1718,987),(526,699),(433,990),90,27]
        self.assertEqual(self.g.sent,one+[(264,211)]+one)
        self.assertEqual((self.b.count,self.b.used,self.b.spent),(2,20,9000))
    def test_readonly_or_expired_or_rebound(self):
        t=self.prepare();self.g.armed=False
        with self.assertRaises(Stop):self.session.run(dict(t))
        self.g.armed=True
        for patch_fields in [dict(at=time.monotonic()-500),dict(binding=()),dict(cost=3),dict(main='生命'),
                            dict(sets=('other',)),dict(limits=(1,100,20000,False)),dict(unused=False),dict(name='别的名称')]:
            with self.subTest(patch_fields=patch_fields),self.assertRaises(Stop):
                self.session.run(dict(t,**patch_fields))
        self.assertEqual(self.g.sent,[])
    def test_changing_frames(self):
        with patch.object(session,'_bag_data',side_effect=[(ECHO,1,'攻击'),('另一个',1,'攻击')]):
            with self.assertRaisesRegex(Stop,'识别结果不一致'):self.session.preflight()
        self.assertFalse(self.g.sent)
    def test_lead_species_required_for_all_pieces(self):
        self.session.lead='解形煞';self.session.primary=True
        with self.assertRaisesRegex(Stop,'首位要求'):self.session.preflight()
        self.session.lead='异相·'+ECHO
        self.assertEqual(self.session.preflight()['name'],ECHO)
        self.session.primary=False
        with self.assertRaisesRegex(Stop,'不同物种'):self.session.preflight()
        self.assertFalse(self.g.sent)
    def test_acquisition_order_only_for_single(self):
        self.g.order='获得时间顺序';self.b.pieces=2
        with self.assertRaisesRegex(Stop,'等级'):self.session.preflight()
        self.b.pieces=1
        self.assertEqual(self.session.preflight()['name'],ECHO)
    def test_ignored_message_does_not_retry(self):
        self.g.ignore=True
        with self.assertRaisesRegex(Stop,'不接收'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987)])
    def test_preselected_materials(self):
        self.g.dirty=True
        with self.assertRaisesRegex(Stop,'阶段放入'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987)])
    def test_wrong_stage(self):
        self.g.wrong_step=True
        with self.assertRaisesRegex(Stop,'不点击强化'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699)])
        self.assertEqual(self.b.used,0)
    def test_wrong_button(self):
        self.g.wrong_button=True
        with self.assertRaisesRegex(Stop,'强化并调谐'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699)])
    def test_unexpected_dialog(self):
        self.g.unexpected=True
        with self.assertRaisesRegex(Stop,'不重复发送'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699),(433,990)])
    def test_progress_skip(self):
        self.g.skip=True
        with self.assertRaisesRegex(Stop,'新词条数量'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699),(433,990)])
    def test_unknown_decision_no_more_clicks(self):
        self.s.decisions=('upgrade','unknown')
        with self.assertRaisesRegex(Stop,'求解结果'):self.session.run(self.prepare())
        self.assertEqual(self.g.sent,[(1718,987),(526,699),(433,990)])

@unittest.skipUnless((FIX/'echo_enhance.png').is_file(),'公开 OK-WW 样图未提供')
class PublicFixtures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r=Reader()
    def test_preflight_scaled_frames(self):
        g=FakeWindow()
        sess=Session(g,self.r,None,Budget(1,10,4500),lambda *a:None,None,cost=1,main='攻击',sets=[SET])
        with Image.open(FIX/'echo_enhance.png') as src:
            for h in (720,900,1080,1440):
                with self.subTest(height=h):
                    image=canonical(src.resize((h*16//9,h),Image.Resampling.LANCZOS))
                    g.frame=lambda:image
                    t=sess.preflight()
                    self.assertEqual((t['name'],t['cost'],t['main'],t['set']),(ECHO,1,'攻击',SET))
        self.assertFalse(g.sent)
    def test_reject_other_cost_main_sonata_or_many(self):
        g=FakeWindow()
        with Image.open(FIX/'echo_enhance.png') as src:
            view=canonical(src)
            g.frame=lambda:view
            for k,m,name,pieces in [(3,'攻击',SET,1),(1,'生命',SET,1),(1,'攻击','隐世回光',1),(1,'攻击',SET,2)]:
                sess=Session(g,self.r,None,Budget(pieces,10,4500),lambda *a:None,None,cost=k,main=m,sets=[name])
                with self.subTest(case=(k,m,name,pieces)),self.assertRaises(Stop):sess.preflight()
        self.assertFalse(g.sent)
    def test_armed_rejects_marked(self):
        g=FakeWindow()
        sess=Session(g,self.r,None,Budget(1,10,4500),None,None,cost=4,main='暴击伤害')
        for name,state in [('locked',(True,False)),('dropped',(False,True))]:
            with Image.open(FIX/(name+'.png')) as src:
                im=canonical(src)
                rows,actual=sess.inspect(im)
                self.assertEqual(actual,state)
                with self.assertRaises(Stop):sess.require(im,rows)
        self.assertFalse(g.sent)

if __name__=='__main__':unittest.main()
