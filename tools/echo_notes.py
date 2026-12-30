"""Materialize lead-echo summaries separately from the cost of witnessed drops."""
from pathlib import Path
import json,sys,re
BASE=Path(__file__).resolve().parents[1]
raw=Path(sys.argv[1])
def write(name,data):
    (BASE/'data'/(name+'.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
names={}; summaries={}
for pic in sorted((BASE/'art'/'echoes').glob('*.webp')):
    src=raw/('map_detail_json_echo_'+pic.stem+'.json')
    entry=json.loads(src.read_text('utf-8-sig'))
    names[pic.stem]=entry['name']
    skill=entry['skill']
    text=skill.get('simpleDesc') or skill['desc']
    summaries[pic.stem]=re.sub(r'<[^>]+>', '',text).strip().replace('；','。').replace('：','，')
    assert not re.search(r'{\d+}',summaries[pic.stem]),pic.stem
write('first',names)
write('skills',summaries)
