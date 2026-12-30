"""Smoke-test a frozen build in isolation. Never starts or reads the real game."""
import base64
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

TEMP = Path(os.environ.get("ECHO_PILOT_BUILD", r"F:\AI\tmp\echopilot2"))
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

def verify_anna(obj):
    """Exercise every Anna slot and both weighting rules against the native solver."""
    team=obj['plans']['1213']['teams'][0]
    assert team['layout']=='43311' and team['parts']==[dict(name='逆光跃彩之约',count=5)]
    assert team['slots']==[[4,'暴击'],[3,'热熔伤害加成'],[3,'热熔伤害加成'],[1,'攻击'],[1,'攻击']]
    assert team['options']==[['暴击','暴击伤害'],['热熔伤害加成','攻击'],['热熔伤害加成','攻击'],['攻击'],['攻击']]
    inputs=[[],[[0,99],[1,174],[7,430],[3,100]],[[0,99],[1,186],[2,101],[9,94],[5,50]],
            [[3,100],[4,101],[6,50],[7,430],[10,64]]]
    jobs=[dict(plan=dict(role='1213',team=0,slot=i,cost=team['slots'][i][0],main=main,
                         target=35,objective='tuner',scheme=rule),rows=rows)
          for i,choices in enumerate(team['options']) for main in choices
          for rule in ('xw','team') for rows in inputs]
    quick=rpc('compare',items=jobs)
    assert len(jobs)==len(quick)==64
    for i,(job,summary) in enumerate(zip(jobs,quick)):
        result=rpc('score',**job)
        assert result['matched'] and abs(result['preview']['score']-summary['preview']['score'])<1e-6
        assert result['decision']==('upgrade','upgrade','keep','abandon')[i%4]
        if i%8==1:
            assert round(result['preview']['score'],2)==28.05
            assert round(result['current_probability']*100,2)==4.53
    demo=rpc('practice')
    assert len(demo['cards'])==7
    assert [(s['total'],s['stats']['共鸣效率'],s['erMissing']) for s in demo['plans']]==[
        (209.08,10,0),(202.63,20,0),(202.63,20,5)]
    for choice in demo['plans']:
        records={c['uid']:c['item'] for c in demo['cards']}
        picked=[records[x['uid']] for x in choice['picks']]
        assert len({c['name'] for c in picked})==5 and all(c['set']=='逆光跃彩之约' for c in picked)
        assert choice['skipped']=={'其他套装':1}
    assert rpc('bootstrap')['library']==obj['library']
    print('Anna: 64 scores and 3 practice builds, library unchanged OK')

def tests():
    obj=rpc('bootstrap')
    assert obj['test'] and len(obj['roles'])==63
    print('bootstrap OK')
    probe=rpc('probe')
    print('native components',probe)
    assert probe['frozen'] and probe['capture'] and 'CPUExecutionProvider' in probe['ocr']
    assert Path(probe['dll']).resolve()==(STAGE/'lib/_internal/python3.dll').resolve()
    for op in ('capture','start','preflight','tryInput','windowStatus'):
        rpc(op,True)
    print('all real-window operations blocked OK')
    verify_anna(obj)
    p=dict(role='1311',team=0,slot=0,cost=4,main='暴击',target=35,scheme='xw',objective='tuner')
    rows=[[0,99],[1,174],[7,430],[3,100]]
    q=rpc('score',plan=p,rows=rows)
    print('solver',q['decision'],q['preview']['score'])
    assert q['decision']=='upgrade' and round(q['preview']['score'],2)==30.14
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
