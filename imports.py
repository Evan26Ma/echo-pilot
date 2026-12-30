"""Offline Echo importers. Every result is a draft, never an instruction to play."""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from typing import Any

from core import ROOT, STATS, Stop, check, validate

MAX_BYTES = 8 * 1024 * 1024
MAX_ITEMS = 500
MAX_PIXELS = 30_000_000
CARD_MODEL_SHA = "d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9"
XWUID = "小维 · XutheringWavesUID"
NO_ROWS = "只有外部原分，缺少副词条。补录后才能按当前方案重评。"
NO_DATA = "没找到有效的单件副词条或评分。请粘贴含数值的词条、导入 JSON，或裁剪单件声骸图片。"
CROP_ONE = "发现多个声骸或面板总属性，无法可靠区分。请裁出单件声骸后再试。"

# Fixed-value vs percent is explicit in the game. Keep typed attack, HP and defence
# distinct until we see the unit, and never round a bad digit to a legal roll.
_NAMES = (
    ("暴击率", "暴击", "暴率", "暴击几率", "Crit Rate", "Crit_Rate", "CritRate", "CRIT%"),
    ("暴击伤害", "暴击伤害加成", "暴伤", "爆伤", "Crit Damage", "Crit_Damage", "CritDamage", "Crit DMG", "CritDMG"),
    ("攻击百分比", "攻击力百分比", "攻击%", "攻击力%", "大攻击", "大攻", "ATK%", "Attack%", "AtkPercent"),
    ("防御百分比", "防御力百分比", "防御%", "防御力%", "大防御", "大防", "DEF%", "Defence%", "Defense%", "DefPercent"),
    ("生命百分比", "生命值百分比", "生命%", "生命值%", "大生命", "大生", "HP%", "HpPercent"),
    ("小攻击", "小攻", "固定攻击", "固定攻击力", "Attack_Flat", "AtkFlat", "Flat Attack"),
    ("小防御", "小防", "固定防御", "固定防御力", "Defence_Flat", "Defense_Flat", "DefFlat", "Flat Defence"),
    ("小生命", "小生", "固定生命", "固定生命值", "HP_Flat", "HPFlat", "Flat HP"),
    ("共鸣效率", "共鸣充能效率", "充能效率", "充能", "共效", "效率", "ER", "Energy Regen", "EnergyRegen"),
    ("普攻伤害加成", "普攻伤害", "普攻加成", "普攻", "普通攻击伤害加成", "Basic_Attack_Damage", "Basic Attack DMG"),
    ("重击伤害加成", "重击伤害", "重击加成", "重击", "Heavy_Attack_Damage", "Heavy Attack DMG"),
    ("共鸣技能伤害加成", "共鸣技能伤害", "共鸣技能加成", "共鸣技能", "技能伤害加成", "技能伤害", "技能", "Skill_Damage", "Resonance Skill DMG"),
    ("共鸣解放伤害加成", "共鸣解放伤害", "共鸣解放加成", "共鸣解放", "解放伤害加成", "解放伤害", "解放", "大招", "Ult_Damage", "Resonance Liberation DMG"),
)
_BASES = {2: ("攻击", "攻击力", "Attack", "ATK"), 3: ("防御", "防御力", "Defence", "Defense", "DEF"), 4: ("生命", "生命值", "HP")}
_FLATS = {2: 5, 3: 6, 4: 7}
_IDS = {s["id"]: i for i, s in enumerate(STATS)}
_ELEMENTS = ("热熔", "衍射", "导电", "冷凝", "气动", "湮灭")
_MAIN_NAMES = {
    **{alias: x + "伤害加成" for x in _ELEMENTS for alias in (x, x + "伤害", x + "伤害加成", x + "加成", x + "属性伤害加成")},
    **{k: "治疗效果加成" for k in ("治疗", "治疗加成", "治疗效果", "治疗效果加成", "治疗量加成")},
}
_MAIN_ALLOWED = {1: (2, 3, 4), 3: (2, 3, 4, 8), 4: (0, 1, 2, 3, 4)}
_NUMBER = r"[+-]?[0-9]+(?:\.[0-9]+)?"
_FIELD_NUMBER = r"[+-]?[ \t]{0,8}[0-9]{1,8}(?:\.[0-9]{1,8})?[ \t]{0,8}%?"
_COST = re.compile(r"(?<![0-9a-z])(?:cost\s*[:=]?\s*([0-9]+)|([0-9]+)\s*(?:费|c(?:ost)?)|c\s*([0-9]+)|([一三四])费)(?![0-9a-z])", re.I)
_SCORE = re.compile(r"(?:单件评分|声骸评分|外部原分|外部评分|原始评分|原分|评分|得分|分数|score)\s*[:=]?\s*(" + _NUMBER + r")\s*(?:分)?(?![.\d%])", re.I)
_BARE_SCORE = re.compile(r"(?<![.0-9%+-])([0-9]{1,2}(?:\.[0-9]{1,3})?)\s*分(?!钟|秒|数|级|配)")
_TOTAL_LABEL = (r"(?:综合评[分级]|声骸总评分?|声骸总分|总评分|总分|总得分|全套得分|全套评分|角色评分|面板评分|总计"
                r"|(?:total|overall|panel|character|aggregate|combined|set)\s*(?:echo\s*)?score)")
_TOTAL = re.compile(_TOTAL_LABEL + r"\s*[:=]?\s*" + _NUMBER + r"\s*(?:分)?", re.I)
_ROLES = re.compile(r"(?:角色(?:名|名称)?|共鸣者|role(?:name)?|character)(?!评分|面板)(?:\s*[:=]\s*|\s+)([a-zA-Z\u3400-\u9fff·•\-]{1,24})", re.I)
_SET = re.compile(r"(?:套装|合鸣效果|合鸣|sonata|set)\s*[:=]?\s*([a-zA-Z\u3400-\u9fff·•\-]{1,24})", re.I)
_ECHO_NAME = re.compile(r"(?:声骸名称|声骸名|声骸|名称|echo)\s*[:=]\s*([a-zA-Z\u3400-\u9fff·•\-]{1,32})", re.I)


def _clean(value: Any) -> str:
    if not isinstance(value, (str, int, float)) or isinstance(value, bool):
        return ""
    return unicodedata.normalize("NFKC", str(value)).strip().lstrip("\ufeff").strip()


def _key(value: Any) -> str:
    return re.sub(r"[\s_-]", "", _clean(value)).lower()


_ALIAS = {_key(alias): i for i, names in enumerate(_NAMES) for alias in names}
_BASE_ALIAS = {_key(alias): i for i, names in _BASES.items() for alias in names}
_ALL_NAMES = {a for names in (*_NAMES, *_BASES.values()) for a in names}
_STAT_RE = "|".join(re.escape(x) for x in sorted(_ALL_NAMES, key=lambda s: (-len(s), s)))
_MAIN_RE = "|".join(re.escape(x) for x in sorted(_ALL_NAMES | set(_MAIN_NAMES), key=lambda s: (-len(s), s)))
_DIGITS = r"[ \t]{0,16}(?:[:=|→·][ \t]{0,16})?(?:\n[ \t]{0,16})?(" + _FIELD_NUMBER + r")(?![.0-9%])"
_STAT = re.compile(r"(?<![a-z])(" + _STAT_RE + r")" + _DIGITS, re.I)
_PROP = re.compile(r"(?<![a-z])(" + _MAIN_RE + r")" + _DIGITS, re.I)
_MAIN = re.compile(r"(?:主词条|主属性1|主属性一|主属性|主条|主词|主词缀|main(?:stat)?)\s*[:=]?\s*(" + _MAIN_RE + r")(?:[ \t]*[:=]?[ \t]*(" + _FIELD_NUMBER + r"))?", re.I)


def _get(obj: Any, *keys: str, default=None):
    if isinstance(obj, dict):
        for key in keys:
            if key in obj and obj[key] is not None:
                return obj[key]
    return default


def _named(obj: Any, *keys: str) -> str:
    if isinstance(obj, dict):
        obj = _get(obj, *keys, "name", "名称", "label")
    return _clean(obj).splitlines()[0][:64] if _clean(obj) else ""


@lru_cache(maxsize=1)
def _role_names():
    # The importer also works standalone. Roster lookup only enriches metadata.
    try:
        rows = json.loads((ROOT / "data" / "roster.json").read_text(encoding="utf-8-sig"))
        return {str(e[k]): e["name"] for e in rows for k in ("id", "maleId") if e.get(k) and "{{" not in e["name"]}
    except (OSError, KeyError, AttributeError, TypeError, ValueError):
        return {}


def _warn(item, text):
    if text and text not in item["warnings"] and len(item["warnings"]) < 12:
        item["warnings"].append(text)


def _item(source: str, raw="", role="") -> dict:
    return dict(rows=[], cost=None, main="", name="", role=role, set="", score=None,
                source=source, warnings=[], raw=raw[:2000])


def _cost(value) -> int | None:
    text = _clean(value)
    if text in ("1", "3", "4"):
        return int(text)
    if m := _COST.fullmatch(text):
        name = next(x for x in m.groups() if x)
        name = {"一": "1", "三": "3", "四": "4"}.get(name, name)
        return int(name) if name in ("1", "3", "4") else None
    return None


def _main(name) -> str:
    if isinstance(name, list):
        name = next((v for v in name if v), "")
    if isinstance(name, dict):
        name = _get(name, "attributeName", "attribute_name", "name", "key", "type", "stat", "label", "属性")
    text = _clean(name)
    text = re.sub(r"\s*[:=]?\s*\+?\d+(?:\.\d+)?%?$", "", text).strip()
    if text in _MAIN_NAMES:
        return _MAIN_NAMES[text]
    k = _BASE_ALIAS.get(_key(text), _ALIAS.get(_key(text)))
    return STATS[k]["name"] if k in (0, 1, 2, 3, 4, 8) else ""


def _score(value, item):
    if value is None or value == "":
        return None
    m = re.fullmatch(r"\+?(\d{1,3}(?:\.\d{1,6})?)\s*(?:分|/\s*(?:50|100))?", _clean(value))
    if m and float(m[1]) <= 100:
        return float(m[1])
    _warn(item, "未导入无法确认的评分，整套总分不能作为一件的原分。")
    return None


def _pair(name, value, *, encoded=False) -> tuple[int, int, str]:
    """Read one official integer representation or one displayed game value."""
    if encoded:
        if type(name) is int:
            k = name
        else:
            k = _IDS.get(_clean(name), -1)
        if not 0 <= k < len(STATS) or type(value) is not int or value not in STATS[k]["values"]:
            raise ValueError("不是合法的 Echo Studio 整数档位")
        return k, value, ""
    key = _key(name)
    k = _BASE_ALIAS.get(key, _ALIAS.get(key))
    if k is None:
        raise ValueError("未知词条")
    raw = re.sub(r"\s+", "", _clean(value))
    if len(raw) > 24 or not re.fullmatch(r"\+?[0-9]{1,6}(?:\.[0-9]{1,6})?%?", raw):
        raise ValueError("数值不完整")
    try:
        number = Decimal(raw.rstrip("%"))
    except InvalidOperation as exc:
        raise ValueError("数值不完整") from exc
    pct = raw.endswith("%") or "%" in key
    note = ""
    if key in _BASE_ALIAS and not pct:
        flat = _FLATS[k]
        if number in STATS[flat]["values"]:
            k = flat
    if k in (5, 6, 7):
        if pct:
            raise ValueError("固定值不能带百分号")
        scaled = number
    else:
        scaled = number * 10
        if not pct and not key.endswith("百分比") and "percent" not in key:
            note = f"{_clean(name)} 未写 %，暂按百分比读取，请核对。"
    if scaled not in STATS[k]["values"]:
        raise ValueError("数值不在五星声骸档位内")
    return k, int(scaled), note


def _assign(item, pairs, *, strict_count=False):
    seen = set()
    conflicts = set()
    count = 0
    for name, value, encoded in pairs:
        try:
            k, v, note = _pair(name, value, encoded=encoded)
        except ValueError as exc:
            label = (_clean(name) or "?")[:28]
            val = (_clean(value) or "?")[:24]
            _warn(item, f"未录入 {label} {val}，{exc}。")
            continue
        count += 1
        check(count <= 5, CROP_ONE)
        if k in seen:
            if strict_count:
                raise Stop(CROP_ONE)
            conflicts.add(k)
            _warn(item, f"{STATS[k]['name']} 出现多次，已留空，请核对或分件导入。")
            continue
        seen.add(k)
        _warn(item, note)
        item["rows"].append([k, v])
    if conflicts:
        item["rows"] = [row for row in item["rows"] if row[0] not in conflicts]
    check(len(item["rows"]) <= 5, CROP_ONE)
    validate(item["rows"])


def _finish(item, level=None):
    rows = item["rows"]
    cost = item["cost"]
    main = item["main"]
    if main and cost:
        names = {STATS[k]["name"] for k in _MAIN_ALLOWED[cost]}
        if cost == 3:
            names.update(x + "伤害加成" for x in _ELEMENTS)
        if cost == 4:
            names.add("治疗效果加成")
        if main not in names:
            _warn(item, f"{cost}C 与主词条「{main}」不匹配，请重新选择。")
            item["main"] = ""
    # Main stat selectors use the in-game display name. Only substat IDs need
    # the synthetic 百分比 suffix to disambiguate percentage and flat values.
    item["main"] = item["main"].removesuffix("百分比")
    if not rows and item["score"] is not None:
        _warn(item, NO_ROWS)
    if level is not None:
        lvl = _clean(level).lstrip("+")
        if not lvl.isdecimal() or len(lvl) > 2 or not 0 <= int(lvl) <= 25:
            _warn(item, "无法识别强化等级，请核对副词条数量。")
        elif int(lvl) // 5 != len(rows):
            _warn(item, f"+{lvl} 与读到的 {len(rows)} 条副词条不一致，请确认已调谐数量。")
    if not rows and item["score"] is None:
        check(False, " ".join(item["warnings"][:3]) or NO_DATA)
    return item


_SUB_KEYS = ("subProps", "sub_props", "substats", "subStats", "sub_attributes", "subAttributes",
             "subProperties", "subAffixes", "副词条", "副属性", "词条", "rows", "echo", "buffEntries")
_NAME_KEYS = ("attributeName", "attribute_name", "propertyName", "buffName", "statName", "name", "key", "stat", "type", "label", "属性名", "属性", "词条名", "名称")
_VAL_KEYS = ("attributeValue", "attribute_value", "propertyValue", "buffValue", "statValue", "value", "val", "数值", "值")
_LIST_KEYS = ("equipPhantomList", "equip_phantom_list", "phantomList", "echoes", "echos", "items", "list", "records", "声骸列表", "声骸")
_WRAPPERS = ("data", "result", "roles", "roleList", "characters", "charList", "roleDetail", "role_detail", "detail", "payload", "body", "panels")
_SCORE_KEYS = ("score", "echoScore", "echo_score", "phantomScore", "sourceScore", "originalScore", "externalScore", "评分", "原分", "得分")


def _looks_like_pair(v):
    return ((isinstance(v, list) and len(v) == 2 and type(v[0]) in (str, int) and not isinstance(v[1], (list, dict))) or
            (isinstance(v, dict) and _get(v, *_NAME_KEYS) is not None and _get(v, *_VAL_KEYS) is not None))


def _json_pairs(seq, fmt):
    if isinstance(seq, dict):
        if _looks_like_pair(seq):
            seq = [seq]
        else:
            seq = [[name, value] for name, value in seq.items()]
    check(isinstance(seq, list), "副词条需要用数组或键值表表示。")
    check(len(seq) <= 12, "单件词条过多，请把每件声骸放在单独的 JSON 对象里。")
    for p in seq:
        if isinstance(p, list) and len(p) == 2:
            name, v = p
            encoded = fmt == "buffEntries" or type(name) is int or (fmt in ("rows", "echo") and _clean(name) in _IDS)
            yield name, v, encoded
        elif isinstance(p, dict):
            yield _get(p, *_NAME_KEYS), _get(p, *_VAL_KEYS), "buffName" in p or fmt == "buffEntries"
        elif isinstance(p, str) and (m := _STAT.fullmatch(_clean(p))):
            yield m[1], m[2], False
        elif p is not None:
            yield "?", "?", False


def _read_obj(obj, role="", xwuid=False):
    key = next((k for k in _SUB_KEYS if k in obj), "")
    xwuid = xwuid or "phantomProp" in obj or "subProps" in obj
    src = XWUID if xwuid else ("Echo Studio" if key == "buffEntries" else "JSON")
    item = _item(src, role=role)
    ph = _get(obj, "phantomProp", "phantom_prop", default={})
    item["name"] = _named(_get(obj, "echoName", "phantomName", "name", "声骸名", "声骸名称", default=ph))
    item["set"] = _named(_get(obj, "fetterDetail", "fetter_detail", "fetterName", "set", "setName", "sonata", "套装", "合鸣效果"))
    val = _get(obj, "cost", "COST", "costType", "费用", "费", default=_get(ph, "cost"))
    item["cost"] = _cost(val)
    if val is not None and not item["cost"]:
        _warn(item, "COST 应为 1、3 或 4，请手动选择。")
    if _get(ph, "cost") is not None and _cost(_get(ph, "cost")) != item["cost"]:
        item["cost"] = None
        _warn(item, "原数据中两处 COST 不一致，请手动选择。")
    val = _get(obj, "mainProps", "main_props", "main", "mainStat", "main_stat", "mainProp", "主词条", "主属性")
    item["main"] = _main(val)
    if val and not item["main"]:
        _warn(item, "主词条未识别，请手动选择。")
    item["score"] = _score(_get(obj, *_SCORE_KEYS), item)
    level = _get(obj, "level", "lv", "等级")
    if key:
        _assign(item, _json_pairs(obj[key] or [], key))
    _finish(item, level)
    # Exclude the role's unrelated fields, URLs, account identifiers and tokens.
    item["raw"] = json.dumps({k: item[k] for k in ("role", "name", "set", "cost", "main", "score", "rows")},
                             ensure_ascii=False, separators=(",", ":"))[:1200]
    return item


def _json_import(obj):
    out, skipped = [], []
    visited = 0

    def walk(node, role="", xwuid=False, depth=0):
        nonlocal visited
        visited += 1
        check(depth < 22 and visited <= 10000, "JSON 嵌套过深或结构过大，请按角色分批导入。")
        if node is None:
            return
        if isinstance(node, list):
            check(len(node) <= 3000, "列表过长，请按角色分批导入。")
            if node and all(_looks_like_pair(row) for row in node):
                node = {"rows": node}
            else:
                for child in node:
                    walk(child, role, xwuid, depth+1)
                return
        if not isinstance(node, dict):
            skipped.append("发现无效条目。")
            return
        char = _get(node, "roleName", "role_name", "characterName", "role", "character", "角色", "共鸣者")
        name = _named(char, "roleName", "role_name", "characterName")
        if "{{" in name:
            name = ""
        role_id = _get(node, "roleId", "role_id", "characterId", default=_get(char, "roleId", "role_id", "id"))
        if role_id is None and name.isdecimal():
            role_id, name = name, ""
        role = name or (_role_names().get(str(role_id), "") if role_id is not None else "") or role
        for k in ("phantomData", "phantom_data"):
            if k in node:
                walk(node[k], role, True, depth+1)
                return
        # XWUID WavesEchoRank stores its own score next to a nested EquipPhantom.
        for key in ("phantom", "echo"):
            if isinstance(node.get(key), dict) and any(k in node[key] for k in _SUB_KEYS):
                child = dict(node[key])
                points = _get(node, *_SCORE_KEYS)
                if points is not None:
                    child["score"] = points
                walk(child, role, xwuid or key == "phantom", depth+1)
                return
        if not any(k in node for k in _SUB_KEYS):
            for k in (*_LIST_KEYS, *_WRAPPERS):
                if isinstance(node.get(k), (list, dict)):
                    walk(node[k], role, xwuid or k in ("equipPhantomList", "equip_phantom_list"), depth+1)
                    return
            if node and all(str(key).isdigit() and isinstance(v, (dict, list)) for key, v in node.items()):
                for child in node.values():
                    walk(child, role, xwuid, depth+1)
                return
            if node and all(isinstance(v, dict) and any(k in v for k in ("phantomData", "phantom_data", "equipPhantomList")) for v in node.values()):
                for name, child in node.items():
                    walk(child, _named(name), True, depth+1)
                return
            if node and all(_key(key) in _ALIAS or _key(key) in _BASE_ALIAS for key in node):
                node = {"substats": node}
            elif any(k in node for k in ("skillList", "chainList", "weaponData", "panelScore", "totalScore")):
                skipped.append("发现角色面板数据，已忽略整套评分。")
                return
        try:
            item = _read_obj(node, role, xwuid)
        except Stop as exc:
            skipped.append(str(exc))
            return
        check(len(out) < MAX_ITEMS, f"一次最多导入 {MAX_ITEMS} 件声骸，请分批处理。")
        out.append(item)

    walk(obj)
    check(out, skipped[0] if skipped else "JSON 未包含可用的声骸记录。")
    if skipped:
        _warn(out[0], f"另有 {len(skipped)} 条未能导入。{skipped[0]}")
    return out


def _parse_block(text, *, image=False):
    src = XWUID if re.search(r"小维|xutheringwavesuid|xwuid", text, re.I) else "粘贴文字"
    item = _item(src, raw=text)
    body = text
    for key, rex in (("role", _ROLES), ("set", _SET), ("name", _ECHO_NAME)):
        if m := rex.search(body):
            item[key] = m[1][:48]
            body = body[:m.start()] + " " + body[m.end():]
    if not item["role"]:
        head = re.match(r"^(?:小维|XWUID|XutheringWavesUID)?\s*([\u3400-\u9fff·]{1,20})(?=\s|[134]C|COST)", body, re.I)
        if head and head[1] in _role_names().values():
            item["role"] = head[1]
    if _TOTAL.search(body):
        _warn(item, "整套总分或面板评分已忽略，仅保留单件评分。")
        body = _TOTAL.sub(" ", body)
    costs = [_cost(m[0]) for m in _COST.finditer(body)]
    check(len(costs) <= 1, CROP_ONE if image else "读到多个 COST，请用单独一行 --- 隔开每件声骸。")
    if costs:
        item["cost"] = costs[0]
        if item["cost"] is None:
            _warn(item, "COST 未识别，请手动选择。")
        body = _COST.sub(" ", body)
    if m := _MAIN.search(body):
        item["main"] = _main(m[1])
        if not item["main"]:
            _warn(item, "主词条未识别，请手动选择。")
        end = m.end()
        # The second main property is a flat value. In a copied game panel it
        # often follows an explicitly labelled main before any substat lines.
        after = body[end:]
        fixed = re.match(r"[ \t,、\n|·]*(?:主属性[二2]|固定主属性)?[ \t:]*"
                         r"(攻击|生命)[ \t:+]*(150|100|2280)(?![0-9.%])", after)
        if fixed:
            detected = _FIXED.get((fixed[1], fixed[2]))
            if detected and detected == item["cost"]:
                end += fixed.end()
        body = body[:m.start()] + " " + body[end:]
    else:
        props = list(_PROP.finditer(body))
        if props:
            top = props[0]
            primary = _main(top[1])
            amount = top[2].replace(" ", "").lstrip("+")
            fixed = _FIXED.get((props[1][1], props[1][2].strip().lstrip("+"))) if len(props) >= 2 else None
            cost = item["cost"] or fixed
            if (cost and re.fullmatch(r"\d{1,3}(?:\.\d+)?%", amount) and
                    float(amount[:-1]) == _MAX_MAIN[cost].get(primary) and
                    (not fixed or fixed == cost)):
                last = props[1] if fixed else top
                item.update(cost=cost, main=primary)
                body = body[:top.start()] + " " + body[last.end():]
                _warn(item, "根据满级主属性识别了 COST 和主词条，请核对。")
    # Never treat per-row points or the character's panel score as item points.
    scores = list(_SCORE.finditer(body))
    if not scores:
        scores = [m for m in _BARE_SCORE.finditer(body)
                  if not _STAT.search(body[max(0, m.start()-72):m.start()].split("\n")[-1])]
    if len(scores) == 1:
        m = scores[0]
        item["score"] = _score(m[1], item)
        body = body[:m.start()] + " " + body[m.end():]
    elif len(scores) > 1:
        if image or len(list(_SCORE.finditer(body))) > 1:
            raise Stop(CROP_ONE)
        _warn(item, "读到多个分值，未把单条贡献当作单件原分。")
    body = re.sub(r"(?:副词条|副属性|副属性列表)\s*[:=]?", " ", body)
    matches = list(_STAT.finditer(body))
    check(len(matches) <= 12, CROP_ONE)
    _assign(item, [(m[1], m[2], False) for m in matches], strict_count=image)
    if not matches and item["score"] is None:
        points = re.fullmatch(r"(?:小维|xwuid|xutheringwavesuid)?\s*[:=]?\s*(\d{1,2}(?:\.\d{1,3})?)", body.strip(), re.I)
        if points:
            item["score"] = _score(points[1], item)
    lv = re.search(r"(?:lv\.?|等级|强化等级)\s*[:=]?\s*\+?([0-9]{1,2})(?![0-9])", text, re.I)
    return _finish(item, lv[1] if lv else None)


def _split_items(text):
    """Split repeated leading labels while keeping a card's name and COST together."""
    separated = re.split(r"(?m)^[ \t]*(?:-{3,}|={3,}|─{3,}|—{2,})[ \t]*$", text)
    if len(separated) > 1:
        return separated
    groups = [
        list(re.finditer(r"(?mi)^[ \t]*" + label, text)) for label in (
            r"(?:角色(?:名称|名)?|共鸣者|role(?:name)?|character)[ \t]*[:=]",
            r"(?:声骸(?:名(?:称)?)?|echo)[ \t]*[:=]",
            r"(?:cost[ \t]*[:=]?[ \t]*[134]|[134][ \t]*(?:c|费)|[一三四]费|c[134])(?![a-z0-9])",
        )]
    repeated = [g for g in groups if len(g) > 1]
    if not repeated:
        return [text]
    starts = min(repeated, key=lambda g: g[0].start())
    check(len(starts) <= MAX_ITEMS, f"一次最多导入 {MAX_ITEMS} 件声骸。")
    indexes = [0, *[m.start() for m in starts[1:]], len(text)]
    chunks = [text[a:b] for a, b in zip(indexes, indexes[1:])]
    # A named character before all card headings applies to this list. Do not
    # infer a role when the source uses separate or ambiguous character labels.
    if len(groups[0]) == 1 and groups[0][0].start() < starts[0].start():
        heading = _ROLES.match(text.lstrip())
        if heading:
            chunks[1:] = [heading[0] + "\n" + chunk for chunk in chunks[1:]]
    return chunks


def parse_text(text: str) -> list[dict]:
    """Import display-unit text, Echo Studio packets and Kuro/XWUID panels."""
    check(isinstance(text, str), "请输入文本或 JSON。")
    check(len(text) <= MAX_BYTES and len(text.encode("utf-8", "replace")) <= MAX_BYTES, "导入文件超过 8 MiB，请分批处理。")
    text = text.lstrip("\ufeff \t\r\n").strip()
    check(text, "请粘贴声骸词条、评分或 JSON。")
    if text.startswith("\x60\x60\x60") and text.endswith("\x60\x60\x60"):
        text = re.sub(r"^\x60{3}(?:json|text|txt)?\s*", "", text[:-3], flags=re.I).strip()
    if text.startswith("{") or re.match(r'^\[\s*[\[\]{"0-9]', text):
        try:
            data = json.loads(text)
        except (ValueError, RecursionError) as exc:
            raise Stop("JSON 不完整或格式有误，请检查括号、引号和逗号。") from exc
        return _json_import(data)
    check(len(text) <= 120000, "纯文本过长，请按角色分批粘贴。")
    text = _clean(text).replace("\r\n", "\n").replace("\r", "\n")
    chunks = _split_items(text)
    check(len(chunks) <= MAX_ITEMS, f"一次最多导入 {MAX_ITEMS} 件声骸。")
    out, skipped = [], []
    for chunk in chunks:
        if not chunk.strip():
            continue
        try:
            out.append(_parse_block(chunk.strip()))
        except Stop as exc:
            skipped.append(str(exc))
    check(out, skipped[0] if skipped else NO_DATA)
    if skipped:
        _warn(out[0], f"另有 {len(skipped)} 件未导入。{skipped[0]}")
    return out


# OCR is optional and lazy. No image framework is imported when pasting text.
def _components(mask, min_area=12, limit=120000):
    """Horizontal run connected components, with bounded work on noisy input."""
    import numpy as np
    boxes, parents = [], []
    previous = []

    def root(j):
        while parents[j] != j:
            parents[j] = parents[parents[j]]
            j = parents[j]
        return j

    for y, line in enumerate(mask):
        if not line.any():
            previous = []
            continue
        changes = np.flatnonzero(line[1:] != line[:-1]) + 1
        ends = changes.tolist()
        if line[0]:
            ends.insert(0, 0)
        if line[-1]:
            ends.append(len(line))
        current = []
        cursor = 0
        limit -= len(ends)//2
        if limit < 0:
            return []
        for left, right in zip(ends[::2], ends[1::2]):
            while cursor < len(previous) and previous[cursor][1] < left:
                cursor += 1
            k = cursor
            match = None
            while k < len(previous) and previous[k][0] <= right:
                other = root(previous[k][2])
                k += 1
                if match is None:
                    match = other
                elif match != other:
                    parents[other] = match
                    a, b = boxes[match], boxes[other]
                    a[0], a[1], a[2], a[3], a[4] = min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]), a[4]+b[4]
            if match is None:
                match = len(boxes)
                parents.append(match)
                boxes.append([left, y, right, y+1, right-left])
            else:
                a = boxes[match]
                a[0], a[2], a[3], a[4] = min(a[0], left), max(a[2], right), y+1, a[4]+right-left
            current.append((left, right, match))
        previous = current
    return [box for i, box in enumerate(boxes) if parents[i] == i and box[4] >= min_area]


def _score_marks(im):
    """Locate red *per-item* badges. Aggregate grades do not have this shape."""
    import numpy as np
    from PIL import Image
    ratio = min(1, 1700/im.width, 4800/im.height)
    scaled = im if ratio == 1 else im.resize((max(1, round(im.width*ratio)), max(1, round(im.height*ratio))), Image.Resampling.BILINEAR)
    rgb = np.asarray(scaled)
    r = rgb[:, :, 0].astype(np.int16)
    g = rgb[:, :, 1]
    b = rgb[:, :, 2]
    mask = (r >= 95) & (r - g >= 46) & (r - b >= 44) & (g < 125) & (b < 130)
    boxes = []
    for l, t, x, y, area in _components(mask, 160):
        w, h = x-l, y-t
        if not (w >= 34 and h >= 10 and 2.58 <= w/h <= 3.95 and .38 <= area/(w*h) <= .98):
            continue
        cx, cy = (l+x)/2/ratio, (t+y)/2/ratio
        if cx < 1.6*w/ratio or cy + 1.4*w/ratio > im.height:
            continue
        boxes.append((cx, cy, w/ratio, h/ratio))
    return sorted(boxes, key=lambda q: (q[1], q[0]))


def _at(reader, im, rect, threshold=.85):
    x0, y0, x1, y1 = (round(c) for c in rect)
    x0, y0 = max(x0, 0), max(y0, 0)
    x1, y1 = min(x1, im.width), min(y1, im.height)
    if x1-x0 < 5 or y1-y0 < 5 or (x1-x0)/(y1-y0) > 26:
        return ""
    val, confidence = reader.read(im, (x0, y0, x1, y1))
    return _clean(val) if confidence >= threshold else ""


def _diamonds(im, x, y, s):
    import numpy as np
    levels = []
    for i in range(4):
        cx, cy = x + (143+30*i)*s, y + 105*s
        rect = tuple(round(z) for z in (cx-8*s, cy-8*s, cx+8*s, cy+8*s))
        area = np.asarray(im.crop(rect))
        if not area.size:
            return None
        levels.append((area.min(axis=2) >= 151).mean())
    for k in (4, 3, 1):
        if min(levels[:k]) > .28 and max(levels[k:] or [0]) < .16:
            return k
    return None


_FIXED = {("攻击", "150"): 4, ("攻击", "100"): 3, ("生命", "2280"): 1}
_MAX_MAIN = {
    1: {"攻击百分比": 18, "防御百分比": 18, "生命百分比": 22.8},
    3: {"攻击百分比": 30, "防御百分比": 38, "生命百分比": 30, "共鸣效率": 32,
        **{x+"伤害加成": 30 for x in _ELEMENTS}},
    4: {"暴击": 22, "暴击伤害": 44, "攻击百分比": 33, "防御百分比": 41.8, "生命百分比": 33, "治疗效果加成": 26.4},
}


def _xwuid_card(im, reader, box, anchors):
    """Check a single card against its own level, fixed main and roll grid."""
    cx, cy, bw, bh = box
    score_text = _at(reader, im, (cx-.55*bw, cy-.63*bh, cx+.55*bw, cy+.59*bh), .84)
    score_match = re.fullmatch(r"(\d{1,2}(?:\.\d{1,2})?)分", score_text)
    scale_guess = bw/100
    lv = _at(reader, im, (cx-149*scale_guess, cy-.65*bh, cx-57*scale_guess, cy+.6*bh), .77)
    lv_match = re.fullmatch(r"lv[.·:]?([0-9]{1,2})", lv, re.I)
    if not lv_match and not score_match:
        return None
    level = int(lv_match[1]) if lv_match else None
    if level is not None and level > 25:
        return None
    score = float(score_match[1]) if (score_match and float(score_match[1]) <= 50) else None
    guesses = []
    for px, py, pw, ph in anchors:
        if abs(bw-pw) > .1*bw or abs(bh-ph) > .2*bh or abs(cy-py) > .3*bh:
            continue
        gap = abs(cx-px)
        if 3.45*bw < gap < 4.6*bw:
            guesses.append(gap/(385 if gap/bw < 4.05 else 390))
    for candidate in (im.width/1200, bw/100, bw/92, bh/30):
        if .965 <= candidate/scale_guess <= 1.14:
            guesses.append(candidate)
    scales = []
    for s in guesses:
        if s >= .33 and all(abs(s/q-1) > .012 for q in scales):
            scales.append(s)

    best = None
    for s in scales[:4]:
        x = cx - 273*s
        y = cy - 73*s
        if y + 190*s > im.height or x+335*s > im.width+15*s:
            continue

        def read(l, t, r, b, threshold=.85):
            return _at(reader, im, (x+l*s, y+t*s, x+r*s, y+b*s), threshold)

        # Detail view moves values left to add a small column of points. Ignore
        # that column completely: it is not the item's score or another stat.
        for label_l, label_r, val_l, val_r in ((54, 218, 224, 351), (7, 163, 166, 278)):
            def row(index, half=21):
                a = 187 + index*55
                label = read(label_l, a-half, label_r, a+half, .84)
                value = read(val_l, a-half, val_r, a+half, .87)
                return label, value

            fixed = row(1)
            fixed_cost = _FIXED.get(fixed)
            if not fixed_cost and (level == 25 or fixed[0] not in ("攻击", "生命") or not fixed[1].isdigit()):
                continue
            icons = _diamonds(im, x, y, s)
            cost = fixed_cost if level in (None, 25) else icons
            if not cost and not icons:
                continue
            if fixed_cost and not lv_match:
                level_use = 25
            else:
                level_use = level
            if cost is None:
                cost = icons
            primary = row(0)
            if not primary[1].endswith("%"):
                for margin in (18, 24):
                    alt = row(0, margin)
                    if alt[1].endswith("%") and primary[0] == alt[0]:
                        primary = alt
                        break
            main = _main(primary[0])
            if not main or main not in _MAX_MAIN[cost]:
                continue
            if level_use == 25 and re.fullmatch(r"\d+(?:\.\d+)?%", primary[1]) and float(primary[1][:-1]) != _MAX_MAIN[cost][main]:
                continue
            item = _item(XWUID+" · 评分图")
            item.update(cost=cost, main=main, score=score)
            if icons and fixed_cost and icons != fixed_cost and level_use == 25:
                item["cost"] = None
                _warn(item, "COST 图标与固定主词条不一致，请重新选择。")
            item["name"] = read(123, 15, 347, 57, .87).strip("·.。|_")[:28]
            if not primary[1].endswith("%"):
                _warn(item, "未读清主词条数值，请核对主属性。")
            if score is None:
                _warn(item, "未读清单件原分，仅按识别到的副词条重评。")
            count = 5 if level_use is None else level_use//5
            raw = [f"{item['name']} {lv} {score_text}", " ".join(primary), " ".join(fixed)]
            pairs = []
            for slot in range(2, count+2):
                label, value = row(slot)
                try:
                    _pair(label, value)
                    valid = value.endswith("%") or (_key(label) in _BASE_ALIAS and value.isdecimal() and int(value) in STATS[_FLATS[_BASE_ALIAS[_key(label)]]]["values"])
                except ValueError:
                    valid = False
                if not valid:
                    # Do not promote an uncertain, missing percentage point to
                    # a clean match. Only reuse a second read of the same row.
                    for margin in (18, 24):
                        a, b = row(slot, margin)
                        try:
                            k, _, _ = _pair(a, b)
                        except ValueError:
                            continue
                        if k in (5, 6, 7) or b.endswith("%"):
                            label, value, valid = a, b, True
                            break
                raw.append((label or "?") + " " + (value or "?"))
                if valid:
                    pairs.append((label, value, False))
                else:
                    _warn(item, f"第 {slot-1} 条副词条未读清，请手动补录。")
            _assign(item, pairs)
            item["raw"] = "\n".join(raw)
            if not item["rows"] and score is None:
                continue
            _finish(item, level_use)
            if best is None or len(item["rows"]) > len(best["rows"]):
                best = item
            if len(item["rows"]) == count:
                return item
    return best


def _xwuid_image(im, reader):
    marks = _score_marks(im)
    check(len(marks) <= 48, "图片包含过多评分卡，请分批裁剪导入。")
    out = []
    for i, box in enumerate(marks):
        item = _xwuid_card(im, reader, box, marks)
        if item:
            out.append((box, item))
    if not out:
        return []
    # Anchor y coordinates may differ by a pixel due to JPEG compression.
    rows = []
    for (x, y, w, h), item in sorted(out, key=lambda p: p[0][1]):
        if not rows or abs(y-rows[-1][0]) > h*.8:
            rows.append((y, []))
        rows[-1][1].append((x, item))
    results = [item for _, cards in rows for _, item in sorted(cards, key=lambda q: q[0])]
    # A full Chinese role panel has a common name/level heading. Never infer
    # the role from the art or equipment. A plain 漂泊者 does not tell us a form.
    s = im.width/1200
    if (2 <= len(results) <= 5 and im.height >= 1.8*im.width and
            min(b[1] for b, _ in out) > 1300*s and
            all(min(abs(b[0]/s-x) for x in (303, 688, 1073)) < 10 for b, _ in out)):
        header = _at(reader, im, tuple(x*s for x in (76, 1002, 545, 1076)), .94)
        match = re.fullmatch(r"(.{1,20})Lv[.·:]?[0-9]{1,2}", header, re.I)
        if match and "{{" not in match[1] and match[1] in _role_names().values():
            for item in results:
                item["role"] = match[1]
    _warn(results[0], f"图片识别出 {len(results)} 件，请对照原图核对数量、COST、主词条和原分。")
    return results


def _detect_text(im):
    """Detect horizontal lines with the bundled PP-OCRv4 detector, then release it."""
    import numpy as np
    import onnxruntime as ort
    from PIL import Image
    path = ROOT / "model" / "card-det.onnx"
    check(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() == CARD_MODEL_SHA,
          "评分图文字检测模型缺失或不完整，可改为粘贴词条。")
    s = min(1280/max(im.size), max(1.0, min(2.2, 640/min(im.size))))
    w, h = [max(32, round(length*s/32)*32) for length in im.size]
    small = im.resize((w, h), Image.Resampling.BILINEAR)
    data = np.asarray(small, dtype=np.float32)[:, :, ::-1].transpose(2, 0, 1)[None] / 127.5 - 1.
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 3
    opts.inter_op_num_threads = 1
    opts.enable_cpu_mem_arena = False
    opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
    session = ort.InferenceSession(str(path), sess_options=opts, providers=["CPUExecutionProvider"])
    heat = session.run(None, {session.get_inputs()[0].name: data})[0][0, 0]
    del session
    mask = heat > .31
    sx, sy = im.width / heat.shape[1], im.height / heat.shape[0]
    boxes = []
    for x, y, r, b, area in _components(mask, 18):
        dy, dx = b-y, r-x
        if dy < 4 or dx < dy*.5 or area/(dx*dy) < .24:
            continue
        crop = heat[y:b, x:r]
        if float(crop[crop > .31].mean()) < .55:
            continue
        # Adaptive margins approximate the original glyph outline. The segmentation
        # mask represents a shrunken word, not the whole baseline.
        pad = .75*dy*dx/(dx+dy)
        boxes.append(((x-pad)*sx, (y-pad)*sy, (r+pad)*sx, (b+pad)*sy))
    return boxes


def _read_lines(im, reader):
    boxes = _detect_text(im)
    check(0 < len(boxes) <= 90, CROP_ONE if boxes else NO_DATA)
    lines = []
    for x, y, r, b in sorted(boxes, key=lambda q: (q[1]+q[3], q[0])):
        text = _at(reader, im, (x, y, r, b), .81)
        if not text:
            continue
        center = (y+b)/2
        if not lines or abs(center-lines[-1][0]) > min(b-y, lines[-1][1])*.43:
            lines.append((center, b-y, []))
        lines[-1][-1].append((x, text))
    body = []
    for _, _, words in lines:
        line = " ".join(val for x, val in sorted(words))
        check(len(list(_STAT.finditer(line))) <= 1 and len(list(_BARE_SCORE.finditer(line))) <= 1, CROP_ONE)
        body.append(line)
    check(body, NO_DATA)
    return "\n".join(body)


def parse_image(image, reader) -> list[dict]:
    """Read one in-memory PIL image without touching the clipboard or desktop."""
    from reader import canonical
    width, height = image.size
    check(width >= 75 and height >= 32, "图片太小，请使用清晰的原图。")
    check(width*height <= MAX_PIXELS and max(width, height) <= 16000, "图片超过 3000 万像素或长边大于 16000，请先裁剪。")
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    if width >= 1280 and height >= 720 and abs(width/height - 16/9) < .012:
        game = canonical(rgb)
        try:
            rows = reader.preview(game)
        except Stop as exc:
            if reader.header(game) or reader.bag(game):
                raise Stop(f"游戏界面未能核对，请重新截图。{exc}") from exc
        else:
            check(rows, "没有已调谐的副词条，请换一件已有声骸。")
            item = _item("鸣潮 · 游戏截图")
            item["rows"] = [list(row) for row in validate(rows)]
            _warn(item, "请核对截图中的 COST、主词条和副词条。")
            return [_finish(item)]
    cards = _xwuid_image(rgb, reader)
    if cards:
        return cards
    # Reject unsupported panel layouts rather than combine unrelated panels.
    check(max(width, height)/min(width, height) <= 3.3, CROP_ONE)
    lines = _read_lines(rgb, reader)
    check(not re.search(r"面板总览|综合评分|共鸣链|技能等级|声骸评级|武器信息|声骸总分|角色面板", lines), CROP_ONE)
    item = _parse_block(lines, image=True)
    item["source"] = "评分图 · 文字识别"
    _warn(item, "通用图片按单件读取，可能漏行。请核对原分、词条数量、数值和百分号。")
    return [item]

