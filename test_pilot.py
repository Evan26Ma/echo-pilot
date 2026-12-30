"""Runs against a simulated screen with a real solver. No game or input required."""
import unittest, os
from unittest.mock import patch
import session
from session import Session,Window
from reader import Reader,canonical,marks,parse
from core import *
from PIL import Image

class Fake:
    def __init__(self,items):
        self.items=iter(items)
        self.page='bag';self.keys=[];self.inputs=[]
        self.mark=(False,False);self.data=();self.fail=False
    def frame(self):return self
    def wait(self,t):pass
    def key(self,v):
        self.keys.append(v)
        if v==27:self.page='bag';self.data=();self.mark=(False,False)
        elif v==67:self.mark=(True,False)
        elif v==90:self.mark=(False,True)
        else:raise AssertionError(v)
    def click(self,x,y):
        self.inputs.append(x)
        if x==264:assert self.page=='bag'
        elif x==1718:
            self.next=iter(next(self.items));self.page='ready'
        elif x==526:
            assert self.page=='ready';self.page='staged'
        elif x==433:
            assert self.page=='staged';self.data+= (next(self.next),)
            self.page='dialog' if self.fail else 'ready'
        else:raise AssertionError(x)

class MockReader:
    def text(self,i,b):
        return {285:'等级顺序',201:'测试声骸',464:'阶段放入',321:'强化并调谐'}.get(b[0],'')
    def bag(self,i):return i.page=='bag'
    def header(self,i):return i.page in ('ready','staged')
    def level(self,i):return 5*len(i.data)
    def rows(self,i):return i.data
    def target(self,i,n):return i.page=='staged' and n==len(i.data)
    def zero(self,i):return i.page=='bag'

class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cfg=next(p['config'] for p in PRESETS if p['name']=='心' and p['variant']=='4C 暴击/暴击伤害' and p['scoring']=='qq_bot')
        cls.s=Solver(cfg,lambda:None)
    @classmethod
    def tearDownClass(cls):cls.s.close()
    def setUp(self):
        self.f=Fake([DEMO[0]+((2,116),)])
        self.b=Budget(1,50,143000)
        self.runloop=Session(self.f,MockReader(),self.s,self.b,lambda x:None,lambda a,b:None)
        mark=patch.object(session,'marks',lambda im:im.mark)
        mark.start();self.addCleanup(mark.stop)
    def test_complete(self):
        self.runloop.run()
        self.assertEqual(self.f.keys,[67])
        self.assertEqual((self.b.used,self.b.spent),(50,143000))
    def test_reject_without_tag(self):
        self.f.items=iter([[(7,430)]])
        self.runloop.run()
        self.assertEqual(self.f.keys,[27])
    def test_multiple(self):
        self.f.items=iter([[(7,430)],[(6,70)]])
        self.b.pieces=2;self.runloop.tag=True
        self.runloop.run()
        self.assertEqual(self.f.keys,[90,27,90,27])
    def test_budget(self):
        self.b.tuners=10
        with self.assertRaises(Stop):self.runloop.run()
        self.assertEqual(self.f.inputs.count(433),1)
    def test_xp(self):
        self.b.xp=16499
        with self.assertRaises(Stop):self.runloop.run()
        self.assertEqual(self.f.inputs.count(433),1)
    def test_bad_target(self):
        self.runloop.r.target=lambda i,n:False
        with self.assertRaises(Stop):self.runloop.run()
        self.assertNotIn(433,self.f.inputs)
    def test_already_locked(self):
        self.f.mark=(True,False)
        with self.assertRaises(Stop):self.runloop.run()
        self.assertNotIn(526,self.f.inputs)
    def test_popup(self):
        self.f.fail=True
        with self.assertRaises(Stop):self.runloop.run()
        self.assertEqual(self.f.inputs.count(433),1)
        self.assertFalse(self.f.keys)
    def test_empty_ocr(self):
        self.runloop.r.rows=lambda i:()
        with self.assertRaises(Stop):self.runloop.run()
        self.assertEqual(self.f.inputs.count(433),1)
    def test_invalid(self):
        for rows in [(),((0,99),),((1,150),(0,99)),((0,99),(0,99)),((0,99),(1,175)),((0,99),(8,68),(1,150))]:
            with self.assertRaises(Stop):progress(((0,99),),rows)
    def test_parse(self):
        for n,v in [('攻击','11.6'),('防御','10'),('生命','520'),('暴击','69'),('攻击','99%')]:
            self.assertIsNone(parse(n,v))
        self.assertEqual(parse('防御','10%'),(3,100))
        self.assertEqual(parse('防御','50'),(6,50))
    def test_conflict(self):
        it=iter([1,2])
        with self.assertRaises(Stop):self.runloop.stable(lambda im:next(it))
    def test_preview_inert(self):
        obj=object.__new__(Window);obj.armed=False
        with self.assertRaises(Stop):obj.key(90)
        with self.assertRaises(Stop):obj.click(0,0)
    def test_all_stages(self):
        from PIL import ImageDraw,ImageFont
        r=Reader()
        font=ImageFont.truetype('msyhbd.ttc',26)
        for n in range(5):
            im=Image.new('RGB',(1920,1080),'#121d34')
            d=ImageDraw.Draw(im)
            d.text((208,196),f'+{n*5}  »  +{n*5+5}',font=font,fill='white')
            d.text((366,966),'强化并调谐',font=font,fill='white')
            self.assertTrue(r.target(im,n))
            self.assertFalse(r.target(im,n+1))
            self.assertEqual(r.text(im,(321,961,546,1019)),'强化并调谐')
    def test_only_enhance(self):
        original=self.runloop.r.text
        self.runloop.r.text=lambda i,b:'强化' if b[0]==321 else original(i,b)
        with self.assertRaises(Stop):self.runloop.run()
        self.assertNotIn(433,self.f.inputs)
    def test_demo(self):
        self.assertEqual([self.s.solve(x)['decision'] for x in DEMO],['upgrade','abandon'])
    def test_stop(self):
        self.s.stop=lambda:check(False,'stopped')
        try:
            with self.assertRaises(Stop):self.s.solve(())
        finally:
            self.s.close()
            type(self).setUpClass()
    @unittest.skipUnless(os.environ.get('ECHO_TEST_IMAGES'),'No optional OK-WW fixtures')
    def test_ocr(self):
        r=Reader()
        def im(n):
            with Image.open(Path(os.environ['ECHO_TEST_IMAGES'])/(n+'.png')) as src:return canonical(src)
        self.assertTrue(r.zero(im('echo_enhance')))
        self.assertNotIn('等级',r.text(im('echo_enhance'),(285,961,580,1012)))
        self.assertEqual(r.preview(im('locked')),((10,71),))
        self.assertEqual(marks(im('locked')),(True,False))
        self.assertEqual(marks(im('dropped')),(False,True))
        self.assertEqual(r.preview(im('find_add_mat')),((1,150),(12,101),(8,116),(3,100),(6,50)))
        for n in ['confirm','find_confirm','success','enhance','stage']:
            with self.assertRaises(Stop):r.preview(im(n))

if __name__=='__main__':unittest.main()


