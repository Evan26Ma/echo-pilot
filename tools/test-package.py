"""Smoke-test a frozen build in isolation. Never starts or reads the real game."""
import base64
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

TEMP = Path(r"F:\AI\tmp\echopilot2")
STAGE = Path(sys.argv[1] if len(sys.argv)>1 else TEMP/"EchoPilot").resolve()
SAMPLES = Path(sys.argv[2] if len(sys.argv)>2 else TEMP)
cur = 0

def rpc(op, accept=False, **args):
    global cur
    cur+=1
    proc.stdin.write(json.dumps(dict(id=cur,op=op,data=args),ensure_ascii=False).encode()+b'\n')
    proc.stdin.flush()
    raw=proc.stdout.readline()
    assert raw, f'worker exited on {op} ({proc.poll()})'
    packet=json.loads(raw)
    assert packet['id']==cur
    if accept:
        assert 'error' in packet and '自检禁止' in packet['error'],packet
        return
    assert 'error' not in packet,packet
    return packet['data']

def picture(blob):
    return rpc('picture',base64=base64.b64encode(blob).decode(),kind='auto')

def tests():
    obj=rpc('bootstrap')
    assert obj['test'] and len(obj['roles'])==63
    print('bootstrap OK')
    probe=rpc('probe')
    print('native components',probe)
    assert probe['frozen'] and probe['capture'] and 'CPUExecutionProvider' in probe['ocr']
    assert Path(probe['dll']).resolve()==(STAGE/'lib/_internal/python3.dll').resolve()
    for op in ('capture','start','preflight','tryInput'):
        rpc(op,True)
    print('all real-window operations blocked OK')
    p=dict(role='1311',team=0,slot=0,cost=4,main='暴击',target=35,scheme='xw',objective='tuner')
    rows=[[0,99],[1,174],[7,430],[3,100]]
    q=rpc('score',plan=p,rows=rows)
    print('solver',q['decision'],q['preview']['score'])
    assert q['decision']=='upgrade' and round(q['preview']['score'],2)==30.15
    assert round(100*q['current_probability'],2)==10.46
    for file in sorted((STAGE/'examples').glob('*')):
        if file.suffix in ('.json','.txt'):
            items=rpc('parse',text=file.read_text(encoding='utf-8-sig'))
            assert items
            print('example',file.name,len(items))
    path=SAMPLES/'imports/map_1.json'
    if path.exists():
        data=rpc('parse',text=path.read_text(encoding='utf-8-sig'))
        assert len(data)==335 and sum(len(i['rows'])==5 for i in data)==320
        assert sum(len(i['rows'])==3 and bool(i['warnings']) for i in data)==15
        print('public XWUID JSON OK',len(data))
    path=SAMPLES/'imports/panel.webp'
    if path.exists():
        items=picture(path.read_bytes())
        assert [r['cost'] for r in items]==[4,3,3,1,1]
        assert all(r['score']==50 and r['rows']==[[0,105],[1,210],[2,116],[5,60],[12,116]] for r in items)
        print('XWUID webp OK')
    for name,expected in [('echo_enhance',(1,'攻击',0)),('find_add_mat',(1,'攻击',5)),
                          ('locked',(4,'暴击伤害',1)),('dropped',(4,'暴击伤害',1))]:
        path=SAMPLES/'win/fixtures'/(name+'.png')
        if not path.exists(): continue
        item,=picture(path.read_bytes())
        print(name,item)
        assert (item['cost'],item['main'],len(item['rows']))==expected
    from PIL import Image, ImageDraw, ImageFont
    fontpath=Path(os.environ['WINDIR'])/'Fonts/msyh.ttc'
    if fontpath.exists():
        im=Image.new('RGB',(610,480),'#111927')
        draw=ImageDraw.Draw(im)
        font=ImageFont.truetype(str(fontpath),32)
        for k,line in enumerate(['4C 主词条 暴击伤害','单件评分 39.85 分','暴击 10.5%','暴击伤害 21.0%',
                                  '攻击 11.6%','攻击 60','共鸣效率 10.0%']):
            draw.text((22,15+k*63),line,fill='white',font=font)
        b=io.BytesIO();im.save(b,'PNG')
        item,=picture(b.getvalue())
        assert item['score']==39.85 and item['rows']==[[0,105],[1,210],[2,116],[5,60],[8,100]],item
        print('generic card OCR (detector + recognizer) OK')
    print('Portable tests OK')

if __name__=='__main__':
    work=STAGE/'diagnostics/temp'
    work.mkdir(parents=True,exist_ok=True)
    env=dict(os.environ,TEMP=str(work),TMP=str(work),PATH=os.environ['WINDIR']+r'\System32;'+os.environ['WINDIR'])
    for k in ('PYTHONHOME','PYTHONPATH','PILOT_PYTHON','VIRTUAL_ENV','CONDA_PREFIX'):
        env.pop(k,None)
    proc=subprocess.Popen([str(STAGE/'lib/EchoCore.exe'),'--test'],cwd=STAGE,env=env,stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    watchdog=threading.Timer(100,proc.kill)
    watchdog.start()
    try:
        tests()
    finally:
        proc.stdin.close()
        try:proc.wait(timeout=7)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
        watchdog.cancel()
        proc.stdout.close()
    assert proc.returncode==0,proc.returncode
