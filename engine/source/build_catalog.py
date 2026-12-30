"""Build the compact catalogs used by Echo Pilot from the unmodified Echo Studio data."""
from pathlib import Path
import json
import re
import sys

BASE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1]) if len(sys.argv)>1 else BASE.parent
def write(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")
metadata=(BASE/"crates/echo_app/src/metadata.rs").read_text(encoding="utf-8")
fields=dict(re.findall(r"const (\w+): [^=]+\s*=\s*\[([^\]]+)\];",metadata))
items=lambda k: json.loads("["+fields[k].strip().rstrip(",")+"]")
rows=[{"id":key,"name":name,"values":items(value)}
    for key,name,value in zip(items("BUFF_TYPES"),items("BUFF_LABELS"),re.findall(r'&(VALUES_\w+)',fields["BUFF_VALUE_OPTIONS"]), strict=True)]
assert len(rows)==13
write("stats.json",rows)

data=json.loads((BASE/"data/echo-data.json").read_text(encoding="utf-8"))
# Original UI defaults in apps/web/app.js. Mode is constrained to the upgrade workflow.
defaults={"linear":(70,100),"fixed":(7,100),"wuwa_echo_tool":(70,100),"mc_boost_assistant":(95,120),"qq_bot":(35,50)}
presets=[]
for scoring,source in data["presets"].items():
    target,maximum=defaults[scoring]
    for group in source["presets"]:
        name=group["presetName"]
        for variant in group["variants"]:
            layers=[group,group["variants"][0],variant]
            merged={k:v for layer in layers for k,v in layer.items() if v is not None}
            weights={k:v for layer in layers for k,v in layer.get("weights",{}).items()}
            config=dict(mode="upgrade",scoring=scoring,weights=[weights.get(r["id"],0) for r in rows],
                        main_score=merged.get("mainBuffScore",0),max_score=merged.get("normalizedMaxScore",maximum),
                        target=merged.get("target",target),costs=[0,1,0,1000])
            presets.append(dict(scoring=scoring,name=name,variant=merged.get("variantName") or "默认",config=config))
presets.sort(key=lambda p:data["characters"].get(p["name"],{}).get("release_date",""),reverse=True)
write("presets.json",presets)
print(len(rows),"stats",len(presets),"presets")
