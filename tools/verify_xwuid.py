"""Independent single-Echo formula check against the pinned role data.

Uses the public reference's numeric order and truncation tolerance rather
than the desktop adapter's Decimal tables. No network, solver or game access.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from rating import MAINS, STATS, config, quick_score

CAPS = {
    1: {'攻击%': 18, '生命%': 22.8, '防御%': 22.8},
    3: {'攻击%': 30, '生命%': 30, '防御%': 38, '共鸣效率': 32, '属性伤害加成': 30},
    4: {'攻击%': 33, '生命%': 33, '防御%': 41.5, '暴击': 22,
        '暴击伤害': 44, '治疗效果加成': 26},
}
FIXED = {1: ('生命', 2280), 3: ('攻击', 100), 4: ('攻击', 150)}
SUBS = ('暴击','暴击伤害','攻击%','防御%','生命%','攻击','防御','生命','共鸣效率')


def points(value, weight, denominator):
    return math.trunc((value * weight / denominator * 50 + 1e-12) * 100)


def run():
    templates = json.loads((ROOT / 'data/xwuid.json').read_text('utf-8-sig'))
    combinations = rolls = 0
    high = 0
    for role, template in templates.items():
        sub = template['sub_props']
        weights = [sub.get(k, 0) for k in SUBS]
        weights.extend(sub.get('技能伤害加成', 0) * n for n in template['skill_weight'][:4])
        for j, cost in enumerate((1, 3, 4)):
            base = template['score_max'][j]
            m = template['main_props'][str(cost)]
            fixed, value = FIXED[cost]
            for main in MAINS[cost]:
                key = main + '%' if main in ('攻击','生命','防御') else main
                if cost == 3 and main.endswith('伤害加成'):
                    key = '属性伤害加成'
                pair = [points(CAPS[cost][key], m.get(key, 0), base),
                        points(value, m.get(fixed, 0), base)]
                conf, _ = config(dict(role=role, cost=cost, main=main, scheme='xw', target=35))
                empty = quick_score(conf, [])
                assert empty['main_parts'] == [v / 100 for v in pair], (role,cost,main)
                tops = []
                for i, stat in enumerate(STATS):
                    for raw in stat['values']:
                        actual = quick_score(conf, [(i, raw)])
                        expected = points(raw if i in (5,6,7) else raw/10, weights[i], base)
                        assert actual['contributions'] == [expected/100], (role,cost,main,i,raw)
                        assert actual['score'] == (sum(pair)+expected)/100, (role,cost,main,i,raw)
                        rolls += 1
                    tops.append((expected, i, raw))
                best = sorted(tops, reverse=True)[:5]
                total = (sum(pair) + sum(x[0] for x in best))/100
                full = quick_score(conf, [(i,v) for _,i,v in best])
                assert empty['maximum'] == empty['ceiling'] == full['score'] == full['ceiling'] == total
                high = max(high, total)
                combinations += 1
    print(f'{len(templates)} roles, {combinations} COST/main combinations, '
          f'{rolls} roll contributions OK. Highest theoretical score {high:.2f}.')


if __name__ == '__main__':
    run()
