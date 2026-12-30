"""Anna, 逆光跃彩之约. Offline label charts, no account data or game interaction."""
import os
import unittest
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from core import Stop
from reader import Reader,canonical
from session import Session,read_meta
from test_session import FakeWindow
from rating import source

FONT=Path(os.environ['WINDIR'])/'Fonts/msyh.ttc'
SONATA='逆光跃彩之约'
TEAM=source('plans')['1213']['teams'][0]
CASES=[(0,'海维夏',4,'暴击'),(1,'重工铁蹄',3,'热熔伤害加成'),(3,'莳植熊蜂',1,'攻击')]

def labels(screen,name,cost,main,sonata=SONATA,flat=None):
    """Text and geometry samples only, rendered at fixed 1080p reference positions."""
    im=Image.new('RGB',(1920,1080),'#151a20')
    d=ImageDraw.Draw(im)
    def text(x,y,s,size=25,fill='white'):
        d.text((x,y),s,anchor='lm',font=ImageFont.truetype(str(FONT),size),fill=fill)
    flat_label='生命' if cost==1 else '攻击'
    if flat is None:flat={1:'456',3:'20',4:'30'}[cost]
    if screen=='bag':
        text(108,68,'声骸',27)
        text(1692,984,'培养',28)
        text(323,985,'等级顺序')
        text(1305,145,name,27,'#f6c668')
        text(1711,222,'COST',23)
        text(1797,222,str(cost),23)
        text(1790,262,'+0',26)
        text(1384,444,main)
        text(1384,489,flat_label)
        text(1771,489,flat)
        text(1306,567,'声骸技能')
        text(1306,725,'合鸣效果')
        text(1306,765,sonata)
        d.rectangle((204,118,357,307),outline='white',width=5)
        for rect in [(1690,319,1714,343),(1798,331,1816,343),(1802,319,1812,324),(1799,322,1803,334)]:
            d.rectangle(rect,fill='white')
    else:
        text(114,70,'声骸强化')
        text(210,160,name,29)
        text(210,214,'+0',22)
        text(255,273,main,23)
        text(255,316,flat_label)
        text(568,316,flat)
        for rect in [(538,157,556,175),(634,162,649,174),(636,154,644,157)]:
            d.rectangle(rect,fill='white')
        text(257,360,'强化至+5',22)
    return im

@unittest.skipUnless(FONT.is_file(),'需要微软雅黑绘制本地测试用标签')
class AnnaScreens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.reader=Reader()

    def test_disagreed_bag_fields_never_reach_cultivate(self):
        for reason,fields in [
            ('错误套装',dict(sonata='流金溯真之式')),
            ('其他物种不具备该合鸣',dict(name='影烁者')),
            ('错误 COST',dict(cost=3,name='重工铁蹄')),
            ('错误主词条',dict(main='生命')),
            ('固定值错误',dict(flat='20')),
            ('合鸣空白',dict(sonata='')),
            ('缺少名称',dict(name='')),
        ]:
            with self.subTest(reason):
                data=dict(name='莳植熊蜂',cost=1,main='攻击')
                data.update(fields)
                window=FakeWindow()
                im=labels('bag',**data)
                window.frame=lambda:im
                s=Session(window,self.reader,None,None,lambda *_:None,None,
                          cost=1,main='攻击',sets=[SONATA],lead=TEAM['first'])
                with self.assertRaises(Stop):s.preflight()
                self.assertFalse(window.sent)

    def test_costs_and_matched_entry(self):
        self.assertEqual(TEAM['layout'],'43311')
        for slot,name,cost,main in CASES:
            self.assertIn(SONATA,TEAM['slotSets'][slot])
            self.assertEqual(TEAM['slots'][slot],[cost,main])
            for h in [1080,1440,720]:
                with self.subTest(cost=cost,height=h):
                    def frame():
                        im=labels(window.page,name,cost,main)
                        return canonical(im.resize((h*16//9,h),Image.Resampling.LANCZOS))
                    window=FakeWindow()
                    window.frame=frame
                    s=Session(window,self.reader,None,None,lambda *_:None,None,
                              cost=cost,main=main,sets=[SONATA],lead=TEAM['first'],primary=slot==0)
                    self.assertEqual(self.reader.preview(frame()),())
                    self.assertEqual(read_meta(self.reader,frame()),dict(name=name,cost=cost,main=main,set=SONATA))
                    ticket=s.preflight()
                    self.assertFalse(window.sent)
                    window.armed=window.navigation_only=True
                    self.assertEqual(s.try_input(ticket),name)
                    self.assertEqual(window.sent,[(1718,987)])

if __name__=='__main__':unittest.main(verbosity=2)
