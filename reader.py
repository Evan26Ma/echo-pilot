"""Screen analysis. No capture or input APIs in this module."""
from core import *
from PIL import Image
import numpy as np
import re, hashlib, unicodedata

def canonical(image):
    w,h=image.size
    check(w>=1280 and h>=720 and abs(w/h-16/9)<.012,'仅支持 16:9 游戏客户区，最低 1280×720。请裁掉标题栏和边框。')
    return image.convert('RGB').resize((1920,1080),Image.Resampling.LANCZOS)

def parse(name,val):
    name=name.rstrip('。、.')
    if not re.fullmatch(r'\d+(\.\d)?%|\d+',val):return None
    pct=val.endswith('%')
    if name in ('生命','防御','攻击') and pct:name+='百分比'
    for i,s in enumerate(STATS):
        if name!=s['name'] or pct==(i in (5,6,7)):continue
        n=round(float(val.rstrip('%'))*(10 if pct else 1))
        if n in s['values']:return (i,n)

def marks(im):
    rgb=np.array(im.crop((532,151,562,179)),dtype=int)
    red=((rgb[:,:,0]>155)&(rgb[:,:,1]<110)&(rgb[:,:,2]<120)).sum()
    white=(rgb.min(axis=2)>160).sum()
    check((red>135 and white<35) or (white>135 and red<35),'未能确认弃置图标，请检查显示比例或界面版本')
    a=np.asarray(im.crop((628,150,657,181)).convert('L'))
    check((a[12:22,6:22]>155).sum()>80 and (a[3:9,8:18]>150).sum()>8,'未能确认锁定图标')
    right=a[8:11,18:21].mean()
    check(right>155 or right<85,'无法确认锁钩状态')
    return bool(right>155),bool(red>135)

class Reader:
    def __init__(self):
        import onnxruntime as ort
        m=ROOT/'model'
        for name,h in [('inference.onnx','5435fd747c9e0efe15a96d0b378d5bd157e9492ed8fd80edf08f30d02fa24634'),('dictionary.txt','b5f2bfe2bdd9448429e3e82b51c789775d9b42f2403d082b00662eb77e401c5d')]:
            check(hashlib.sha256((m/name).read_bytes()).hexdigest()==h,'OCR 文件不完整')
        self.ch=['']+(m/'dictionary.txt').read_text(encoding='utf8').split('\n')+[' ']
        if self.ch[-2]=='':del self.ch[-2]
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=4
        opts.inter_op_num_threads=1
        opts.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.session=ort.InferenceSession(str(m/'inference.onnx'),sess_options=opts,providers=['CPUExecutionProvider'])
        self.key=self.session.get_inputs()[0].name
    def read(self,im,rect):
        crop=im.crop(rect)
        w=math.ceil(crop.width*48/crop.height)
        x=np.zeros((1,3,48,max(w,320)),dtype=np.float32)
        crop=crop.resize((w,48),Image.Resampling.BILINEAR)
        x[0,:,:,:w]=np.asarray(crop,dtype=np.float32).transpose(2,0,1)[::-1]/127.5-1
        y=self.session.run(None,{self.key:x})[0][0]
        check(y.shape[-1]==len(self.ch),'识别字典尺寸不匹配')
        last=0
        t=[]
        for line,i in zip(y,y.argmax(axis=1)):
            if i and last!=i:t.append((self.ch[i],float(line[i])))
            last=i
        text=unicodedata.normalize('NFKC',''.join(c for c,p in t))
        return ''.join(text.split()),sum(p for c,p in t)/max(1,len(t))
    def text(self,im,r,minscore=.85):
        a,b=self.read(im,r)
        return a if b>=minscore else ''
    def header(self,im):
        return self.text(im,(108,50,238,90))=='声骸强化'
    def bag(self,im):
        return self.text(im,(1660,947,1780,1022))=='培养' and '声骸' in self.text(im,(98,42,174,96))
    def zero(self,im):
        return self.bag(im) and self.text(im,(1290,539,1450,594))=='声骸技能' and any(self.text(im,b)=='+0' for b in ((1772,242,1838,283),(1780,243,1834,282),(1766,243,1840,285)))
    def level(self,im):
        for rect in [(203,195,270,232),(203,195,254,231),(196,193,274,232)]:
            v=self.text(im,rect)
            m=re.fullmatch(r'\+(0|5|10|15|20|25)(?:MAX)?',v)
            if m:return int(m[1])
        raise Stop('未能确认当前强化等级')
    def target(self,im,n):
        for rect in ((202,193,370,233),(200,191,354,231),(202,194,346,230)):
            s=self.text(im,rect)
            m=re.fullmatch(r'\+(\d{1,2})[>〉》→»›⟫]*\+(\d{1,2})',s)
            if m:return (int(m[1]),int(m[2]))==(n*5,n*5+5)
        return False
    def row(self,im,y,legacy=False,right=False):
        x,end=(1540,1857) if right else ((224,679) if legacy else (252,663))
        h=31 if right else 33
        label=self.text(im,(x,y,x+225,y+h))
        if label.startswith('强化至+') or (right and '声骸技能' in self.text(im,(1500,y,1720,y+40))):return None
        value=self.text(im,(end-103,y,end,y+h))
        pair=parse(label,value)
        if pair:return pair
        names={label}
        vals={value}
        for width in (50,97,193):names.add(self.text(im,(x,y,x+width,y+h)))
        for width in (82,64,44):
            r=end-(9 if not legacy and not right else 0)
            vals.add(self.text(im,(r-width,y,r,y+h)))
        choices={p for a in names for b in vals if (p:=parse(a,b))}
        check(len(choices)==1,f'词条不清晰或数值不合法（{label or "?"} {value or "?"}），请在动画结束后重试')
        return choices.pop()
    def rows(self,im,legacy=False,right=False):
        coords=(308,343,378,413,448) if right else ((322,364,406,448,490) if legacy else (344,387,430,473,516))
        data=[]
        for y in coords:
            r=self.row(im,y,legacy,right)
            if r is None:break
            data.append(r)
        return validate(data)
    def preview(self,im):
        if self.header(im):
            try:
                rows=self.rows(im)
                check(len(rows)*5==self.level(im),'等级和副词条数不匹配')
                return rows
            except Stop as e:
                if self.text(im,(365,973,546,1021))=='已完成全部调谐':
                    rows=self.rows(im,legacy=True)
                    check(len(rows)==5,'满级词条不全')
                    return rows
                raise e
        if self.zero(im):return ()
        if 'COST' in self.text(im,(1504,186,1604,219)) and self.text(im,(1534,976,1639,1015)) in ('装配','替换','卸下'):
            rows=self.rows(im,right=True)
            check(rows,'装备页没有可读的副词条')
            return rows
        raise Stop('未找到可识别的声骸。请使用简中强化页、装备页或背包零级胚子截图。')

