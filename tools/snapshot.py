"""Extract a pinned, local collection of declarative resource data. No network."""
import ast, json, sys, re
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]
raw=Path(sys.argv[1])
def load(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def save(p,data): (BASE/'data'/p).write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
roster=load(BASE/'data'/'roster.json')
weights={}
for c in roster:
    r=c['id']
    weight=load(raw/f'map_character_{r}_calc.json')
    assert weight['name'].split('-')[0] in [c['name'],c['preset']],(c,weight['name'])
    weights[r]=weight
save('xwuid.json',weights)
constants={}
for stmt in ast.parse((raw/'constant.py').read_text(encoding='utf8')).body:
    if isinstance(stmt,ast.Assign) and getattr(stmt.targets[0],'id',None) in ['SONATA_FIRST_ID','SONATA_FIRST_ID_BY_ROLE','SHORT_NAME']:
        constants[stmt.targets[0].id]=ast.literal_eval(stmt.value)
names=load(raw/'map_id2name.json')
sets={}
for i,name in load(raw/'map_sonata_id.json').items():
    obj=load(raw/f'map_detail_json_sonata_{i}.json')
    assert obj['name']==name
    effects={n:re.sub(r'<[^>]*>', '',effect['desc']).replace('；','。').replace('：','，') for n,effect in obj['set'].items()}
    sid=constants['SONATA_FIRST_ID'][name]
    assert all((BASE/'art'/f'echoes/{n}.webp').is_file() for n in sid)
    sets[i]={'name':name,'effects':effects,'ids':sid,'byRole':constants['SONATA_FIRST_ID_BY_ROLE'].get(name,{})}
save('sets.json',sets)
save('first.json',{str(x):names[str(x)] for m in sets.values() for x in m['ids']})
save('guide-sources.json',load(raw/'guide_sources.json'))
print(len(weights),'role weights;',len(sets),'sonatas')

