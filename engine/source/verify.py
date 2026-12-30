"""Offline regression checks for the JSONL bridge. No screen capture or game inputs."""
import json
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
app=Path(sys.argv[1]) if len(sys.argv)>1 else root/"echo-solver.exe"
presets=json.loads((root/"presets.json").read_text(encoding="utf8"))
config=next(p["config"] for p in presets if p["name"]=="心" and p["variant"]=="4C 暴击/暴击伤害" and p["scoring"]=="qq_bot")
high=[[0,99],[1,174],[7,430],[3,100]]
low=[[0,75],[1,150],[7,430],[3,100]]
cases=[[],high,low,high+[[2,116]],[[0,99],[0,99]],[[7,540]],[[7,510]],[[7,520]],high]
requests=["{"]+[json.dumps(dict(config=config,echo=echo)) for echo in cases]
r=subprocess.run([app],input="\n".join(requests)+"\n",capture_output=True,encoding="utf8",timeout=30,check=True)
invalid,start,yes,no,keep,dup,hp1,hp2,bad,again=map(json.loads,r.stdout.splitlines())
assert round(start["resources"]["tuners"],2)==1638.98
assert yes["decision"]=="upgrade" and round(yes["current_probability"]*100,2)==10.46
assert no["decision"]=="abandon" and no["current_probability"]==0
assert keep["decision"]=="keep" and keep["current_probability"]==1
assert all(x["error"]["code"]=="invalid_input" for x in (invalid,dup,bad))
assert hp1["cached"] and hp2["cached"] and again["cached"]
assert again["decision"]==yes["decision"] and again["preview"]==yes["preview"]
print("10 offline JSON Lines regression cases passed")
