"""Pack locally acquired art. Offline only. See data/art_sources.md for attribution."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
ROVERS = {
    "1502": ("1501", "光主"), "1604": ("1605", "暗主"),
    "1408": ("1406", "风主"), "1310": ("1309", "雷主")
}
ALIASES = {
    1102: "sanhua 散花", 1103: "baizhi", 1104: "lingyang 雪豹", 1105: "zhezhi 折纸",
    1106: "youhu", 1107: "kelaita 冰枪 柯莱塔", 1108: "feixue", 1109: "luosela 校长",
    1110: "suisui 小黄鸟", 1202: "chixia 赤霞", 1203: "anke", 1204: "motefei",
    1205: "changli 凤凰", 1206: "bulante 船长", 1207: "lupa", 1208: "jiabeilina 嘉贝",
    1209: "moning", 1210: "aimisi 飞行雪绒 爱米斯 艾米斯", 1211: "daniya 达尼娅",
    1212: "jingran 寻幽客", 1213: "anna 安娜 an", 1301: "kakaluo 牢卡", 1302: "yinlin",
    1303: "yuanwu", 1304: "jinxi 今夕 令尹 汐汐", 1305: "xiangliyao 里哥",
    1306: "aogusita 奥古 总督", 1307: "buling", 1308: "libeika 瑞贝卡",
    1310: "leizhu 电主 导电漂泊者 漂泊者导电 雷漂 雷主角 导电主", 1311: "xin xinyuehu xyh 心月狐 狐狸",
    1312: "suoming 锁瞑 锁冥 门主", 1402: "yangyang", 1403: "qiushui", 1404: "jiyan 将军",
    1405: "jianxin jx", 1407: "xiakong", 1408: "fengzhu 风漂 气动漂泊者 漂泊者气动",
    1409: "katixiya 卡提 卡缇希娅 芙露德莉斯", 1410: "younuo 优诺", 1411: "qiuyuan chouyuan",
    1412: "xigelika 西格利卡 西格", 1413: "qingxiao qx 清霄 青霄",
    1502: "guangzhu 光漂 衍射漂泊者 漂泊者衍射", 1503: "weilinai 维妈 维利奈",
    1504: "dengdeng", 1505: "shouanren 守岸 小岸 岸宝", 1506: "feibi", 1507: "zanni",
    1508: "qianxiao qx 千笑", 1509: "linnai 林奈", 1510: "luhesi 陆赫斯 校医",
    1511: "luxi 露西娜", 1512: "lili 调香师", 1513: "luxier 露西尔",
    1601: "taoqi 桃祁", 1602: "danjin 丹谨", 1603: "chun 小椿 小春", 1604: "anzhu 暗漂 湮灭漂泊者 漂泊者湮灭",
    1606: "luokeke", 1607: "kanteleila 坎特雷拉 坎特 水母", 1608: "fuluoluo 芙洛洛",
    1610: "yangyangxuanling xuanling 玄翎 秧秧玄翎 秧秧SP SP秧秧",
}

def encode(source: Path, target: Path, max_edge: int, quality: int):
    """Use the original canvas, aspect ratio and transparency for the common UI layout."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as raw:
        image = raw.convert("RGBA")
        assert image.width >= 128 and image.height >= 128, source
        image.thumbnail((max_edge, max_edge), Image.Resampling.LANCZOS)
        image.save(target, "WEBP", quality=quality, method=5)
    with Image.open(target) as final:
        assert final.getbbox() and final.size == image.size, target

def pack(source: Path, presets_file: Path, output: Path):
    def load(filename):
        return json.loads((source / filename).read_text("utf-8-sig"))

    aliases = load("map_alias_char_alias.json")
    refs = load("map_CharId2Data.json")
    roles = {str(r["role"]["roleId"]): r["role"] for r in load("map_1.json")}
    presets = json.loads(presets_file.read_text("utf-8-sig"))
    names = list(dict.fromkeys(i["name"] for i in presets if i["scoring"] == "qq_bot" and i["name"] != "角色"))
    assert set(roles) == set(refs)
    rows = []
    for uid, role in roles.items():
        assert role["roleName"] == refs[uid]["name"]
        name = role["roleName"]
        avatar = "art/avatars/" + uid + ".webp"
        portrait = "art/portraits/" + uid + ".webp"
        encode(source / ("avatar_role_head_" + uid + ".png"), output / avatar, 192, 92)
        encode(source / ("role_pile_role_pile_" + uid + ".png"), output / portrait, 960, 90)
        if uid in {pair[0] for pair in ROVERS.values()}:
            continue
        male, key = ROVERS.get(uid, (None, name))
        aliases_for_search = [s.strip() for s in aliases.get(name, []) if s.strip().isascii() and s.strip().isalnum()]
        aliases_for_search.extend(ALIASES[int(uid)].split())
        aliases_for_search.insert(0, key)
        seen = {name.casefold()}
        clean = []
        for value in filter(None, aliases_for_search):
            if value.casefold() not in seen:
                clean.append(value)
                seen.add(value.casefold())
        row = {
            "id": uid, "name": name, "preset": key if key in names else "",
            "aliases": clean, "element": role["attributeName"], "weapon": role["weaponTypeName"],
            "rarity": role["starLevel"], "avatar": avatar, "portrait": portrait,
        }
        if male:
            row.update(maleId=male, maleAvatar=f"art/avatars/{male}.webp", malePortrait=f"art/portraits/{male}.webp")
        rows.append(row)
    new = ["1213", "1513", "1512"]
    rows.sort(key=lambda r: new.index(r["id"]) if r["id"] in new else len(new)+names.index(r["preset"]))
    assert len({r["id"] for r in rows}) == len({r["name"] for r in rows}) == len(rows)
    assert set(names) == {r["preset"] for r in rows if r["preset"]}
    for pic in source.glob("phantom_phantom_*.png"):
        uid = pic.stem.rsplit("_", 1)[-1]
        assert uid.isdigit()
        encode(pic, output / "art" / "echoes" / (uid + ".webp"), 192, 92)
    (output / "data").mkdir(parents=True, exist_ok=True)
    (output / "data" / "roster.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2)+"\n", "utf-8")
    print(f"{len(rows)} distinct forms, {len(roles)} avatar/portrait pairs, {len(names)} Echo Studio presets")

if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("source", type=Path, help="Directory containing the downloaded mirror files")
    cli.add_argument("--presets", type=Path, default=ROOT / "engine" / "presets.json")
    cli.add_argument("--output", type=Path, default=ROOT)
    args = cli.parse_args()
    pack(args.source, args.presets, args.output)
