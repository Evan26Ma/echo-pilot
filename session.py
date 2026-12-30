"""Read-only echo metadata and fail-closed, one-stage-at-a-time background enhancement."""
from functools import lru_cache
import json
import re
import time

import numpy as np

from core import ROOT, Stop, check, progress
from reader import marks
from window_io import Window, dpi

_ELEMENTS = ('冷凝', '热熔', '导电', '气动', '衍射', '湮灭')
_COMMON = {'攻击', '生命', '防御'}
_MAIN = {
    1: _COMMON,
    3: _COMMON | {'共鸣效率'} | {name + '伤害加成' for name in _ELEMENTS},
    4: _COMMON | {'暴击', '暴击伤害', '治疗效果加成'},
}
_ALL = frozenset().union(*_MAIN.values())
_STAGE = (247, 254, 414, 293)
_NAME = (201, 133, 471, 190)
_BAG_NAME = (1300, 120, 1710, 169)
_LIMIT = 180


def normalize_main(text):
    if not isinstance(text, str):
        return ''
    text = text.strip().replace('％', '%')
    for base in _COMMON:
        if text in (base, base+'%', base+'百分比'):
            return base
    for e in _ELEMENTS:
        if text in (e, e+'伤害', e+'加成', e+'伤害加成', e+'属性伤害加成'):
            return e + '伤害加成'
    aliases = {'暴击率': '暴击', '暴伤': '暴击伤害', '爆伤': '暴击伤害',
               '治疗': '治疗效果加成', '治疗加成': '治疗效果加成', '治疗效果': '治疗效果加成'}
    text = aliases.get(text, text)
    return text if text in _ALL else ''


def _clean_name(name):
    name = name.strip('·.。').replace('・', '·').replace('•', '·')
    if name.startswith(('异相:', '异相：')):
        name = '异相·' + name[3:]
    return name if re.search('[一-龥]', name) and re.fullmatch(r'[\u3400-\u9fffA-Za-z0-9·\-「」()（）ⅠⅡⅢ]{1,24}', name) else ''


@lru_cache(maxsize=1)
def _echo_index():
    try:
        data = json.loads((ROOT/'data'/'echoes.json').read_text(encoding='utf-8-sig'))
        if isinstance(data, list):
            return {str(row.get('name')): row for row in data
                    if isinstance(row, dict) and row.get('name')}
        return data if isinstance(data, dict) else {}
    except (OSError, UnicodeError, ValueError):
        return {}


def _known_cost(name):
    for key in (name, name.removeprefix('异相·')):
        rec = _echo_index().get(key)
        if isinstance(rec, dict) and str(rec.get('cost')) in ('1', '3', '4'):
            return int(rec['cost'])
    return None


@lru_cache(maxsize=1)
def _sonatas():
    try:
        rows = json.loads((ROOT/'data'/'sets.json').read_text(encoding='utf-8-sig'))
        return frozenset(rec['name'] for rec in rows.values() if rec.get('name'))
    except (OSError, ValueError, AttributeError):
        return frozenset()


def _bag_sonata(r, im):
    """Read the displayed set under 合鸣效果. Never infer the roll from the species."""
    # The description of the Echo skill can wrap, moving the title and set down.
    band = np.asarray(im.crop((1300, 638, 1422, 921)).convert('L'))
    ys = np.flatnonzero(np.sum(band > 160, axis=1) > 6)
    if not len(ys):
        return ''
    lines = [638 + int(line[0] + line[-1]) // 2
             for line in np.split(ys, np.flatnonzero(np.diff(ys) > 2) + 1)
             if 17 <= line[-1] - line[0] <= 36]
    for y, following in zip(lines, lines[1:]):
        if not 32 <= following - y <= 49:
            continue
        if r.text(im, (1299, y-20, 1447, y+20), .93) != '合鸣效果':
            continue
        for width in (248, 184, 129):
            name = r.text(im, (1299, following-19, 1299+width, following+20), .93)
            if name in _sonatas():
                return name
        return ''
    return ''


def _bag_pristine(im):
    """Only the first selected slot is eligible. Never unlock or unmark a piece."""
    def gray(rect):
        return np.asarray(im.crop(rect).convert('L'))
    edges = ((205, 135, 207, 288), (354, 137, 357, 287),
             (218, 119, 344, 122), (218, 304, 344, 307))
    check(all((gray(rect) > 182).mean() > .84 for rect in edges),
          '未确认背包第一格的选中边框，请将列表置顶并选中第一格')
    # An equipped piece carries a framed character portrait at the upper left.
    badge = gray((210, 127, 246, 164))
    check((badge > 180).mean() < .25, '首格可能已装备或头像区域不清晰，已停止')
    heart = np.asarray(im.crop((1687, 315, 1719, 347)), dtype=np.int16)
    check((heart.min(axis=2) > 155).sum() > 140 and
          ((heart[:, :, 0] > 150) & (heart[:, :, 1] < 110) & (heart[:, :, 2] < 120)).sum() < 25,
          '声骸已标弃或弃置标志不清晰，已停止')
    check(gray((1799, 332, 1813, 342)).mean() > 175 and
          gray((1803, 320, 1810, 323)).mean() > 145 and
          gray((1800, 327, 1803, 330)).mean() > 145 and
          gray((1810, 327, 1813, 330)).mean() < 85,
          '声骸已锁定或开锁标志不清晰，已停止')


def _cost_stamp(r, im, boxes):
    for rect in boxes:
        match = re.fullmatch(r'COST[:：]?([134])', r.text(im, rect, .87).upper())
        if match:
            return int(match[1])
    return None


def _flat_cost(label, number, level):
    # The second main row is fixed. It precedes the five tunable substats.
    if level not in (0, 5, 10, 15, 20, 25) or not re.fullmatch(r'[0-9]{2,4}', number):
        return None
    n = int(number)
    if label == '生命' and n == (456, 820, 1185, 1550, 1915, 2280)[level//5]:
        return 1
    if label == '攻击':
        if n == 20 + level*16//5:
            return 3
        if n == 30 + level*24//5:
            return 4
    return None


def _main_cost(main):
    matches = [i for i, names in _MAIN.items() if main in names]
    return matches[0] if len(matches) == 1 else None


def _bag_data(r, im, strict=False):
    name = _clean_name(r.text(im, _BAG_NAME, .90))
    cost = _cost_stamp(r, im, [(1696, 204, 1833, 242), (1694, 205, 1833, 242)])
    main = normalize_main(r.text(im, (1378, 423, 1610, 466), .92))
    if strict:
        _bag_pristine(im)
        check(name and main and cost, '背包声骸名称、COST 或主词条不清晰，未进入强化')
        digit = r.text(im, (1785, 208, 1825, 237), .90)
        if not digit:
            # A narrow "1" can be low confidence with the compact crop. Require
            # two high-confidence reads with more vertical space. A conflicting
            # reliable read never gets replaced. The flat main is checked below.
            a = r.text(im, (1789, 205, 1821, 239), .97)
            b = r.text(im, (1786, 206, 1826, 240), .97)
            digit = a if a == b else ''
        check(digit == str(cost), 'COST 的两处读数不一致，已停止')
        check(_flat_cost(r.text(im, (1378, 468, 1610, 510), .91),
                         r.text(im, (1750, 468, 1830, 510), .91), 0) == cost,
              'COST 与五星零级固定属性不符，已停止')
        rgb = np.asarray(im.crop(_BAG_NAME), dtype=np.int16)
        gold = ((rgb[:, :, 0] > 190) & (rgb[:, :, 1] > 150) &
                (rgb[:, :, 0] - rgb[:, :, 2] > 65))
        check(int(gold.sum()) > 70, '未能确认金色五星声骸，请检查筛选条件')
        check(_known_cost(name) in (None, cost), '声骸资料与画面中的 COST 不符，已停止')
    return name, cost, main


def _enhance_data(r, im, legacy=False, strict=False):
    name_box = (183, 112, 476, 154) if legacy else _NAME
    main_box = (215, 239, 460, 274) if legacy else _STAGE
    flat_box = (215, 278, 460, 313) if legacy else (247, 297, 410, 336)
    value_box = (536, 278, 665, 313) if legacy else (538, 297, 657, 336)
    name = _clean_name(r.text(im, name_box, .90))
    if not name and not legacy:
        name = _clean_name(r.text(im, (183, 112, 476, 154), .90))
    main = normalize_main(r.text(im, main_box, .90))
    if not main and not legacy:
        main = normalize_main(r.text(im, (247, 255, 474, 293), .90))
    flat = r.text(im, flat_box, .90)
    value = r.text(im, value_box, .90)
    try:
        level = 25 if legacy else r.level(im)
    except Stop:
        if strict:
            raise
        level = None
    fixed_cost = _flat_cost(flat, value, level)
    costs = {v for v in (_known_cost(name), _main_cost(main), fixed_cost) if v is not None}
    cost = next(iter(costs)) if len(costs) == 1 else None
    if strict:
        check(name and main and cost and fixed_cost == cost,
              '无法从强化页确认名称、固定属性、COST 与主词条，已停止')
    return name, cost, main, level


def read_meta(reader, im):
    """Best-effort metadata for scoring only. Unknown fields stay blank."""
    name, cost, main, sonata = '', None, '', ''
    try:
        if reader.bag(im):
            name, cost, main = _bag_data(reader, im)
            sonata = _bag_sonata(reader, im)
        elif reader.header(im):
            legacy = reader.text(im, (365, 973, 546, 1021)) == '已完成全部调谐'
            name, cost, main, _ = _enhance_data(reader, im, legacy)
            if legacy and not main:
                name, cost, main, _ = _enhance_data(reader, im)
        elif 'COST' in reader.text(im, (1504, 186, 1604, 219)) and \
             reader.text(im, (1534, 976, 1639, 1015)) in ('装配', '卸下', '替换'):
            cost = _cost_stamp(reader, im, [(1504, 186, 1604, 219), (1503, 184, 1625, 222)])
            main = normalize_main(reader.text(im, (1540, 233, 1750, 270), .92))
            if not main:
                main = normalize_main(reader.text(im, (1540, 238, 1750, 269), .92))
            name = _clean_name(reader.text(im, (1500, 132, 1836, 180), .92))
    except Stop:
        pass
    if cost and main and main not in _MAIN[cost]:
        cost, main = None, ''
    return {'cost': cost, 'main': main, 'name': name, 'set': sonata}


def _sort_icon(im):
    """The order toggle has two mirror states. Check both transitions before reselecting."""
    rgb = np.asarray(im.crop((622, 960, 669, 1011)), dtype=np.int16)
    bright = (rgb[:, :, 0] > 115) & (rgb[:, :, 1] > 105) & (rgb[:, :, 0] - rgb[:, :, 2] > 25)
    left, right = int(bright[:, :22].sum()), int(bright[:, 25:].sum())
    check(abs(left - right) > 12, '无法验证等级排序箭头，请手动将零级胚子置顶')
    return 1 if left > right else -1


class Session:
    def __init__(self, w, ocr, solver, budget, log, show, tag=False, *, cost, main, sets=None, lead='', primary=False):
        self.w, self.r, self.s, self.b = w, ocr, solver, budget
        self.log, self.show, self.tag = log, show, tag is True
        self.cost, self.main = cost, normalize_main(main)
        self.sets = tuple(str(x).strip() for x in (sets or ()) if str(x).strip())
        self.lead, self.primary = lead, primary
        self.name = None
        self.sonata = ''

    def stable(self, read):
        first = read(self.w.frame())
        self.w.wait(.20)
        second = read(self.w.frame())
        check(first == second, '两次识别结果不一致，已停止')
        return second

    def _options(self):
        check(type(self.cost) is int and self.cost in _MAIN, '请选择 1C、3C 或 4C')
        check(self.main in _MAIN[self.cost], f'请为 {self.cost}C 选择一项具体的主词条')
        check(all(x in _sonatas() for x in self.sets), '套装名与资料库不符，请选择完整的合鸣套装名称')
        if self.b is not None:
            b = self.b
            check(all(type(n) is int for n in (b.pieces, b.tuners, b.xp)) and
                  1 <= b.pieces <= 999 and 10 <= b.tuners <= 999999 and
                  4500 <= b.xp <= 999999999, '请填写有效的件数、调谐器与经验预算')
            return b.pieces, b.tuners, b.xp, self.tag
        return None

    def bag(self, im):
        check(self.r.bag(im), '请在背包的声骸页筛选，并选中首个五星零级胚子')
        order = self.r.text(im, (285, 961, 580, 1012))
        # One-piece trials never advance, re-sort or touch any other inventory cell.
        single = self.b is None or self.b.pieces == 1
        check('等级' in order or (single and order=='获得时间顺序'),
              '请按等级升序排列，让零级声骸排在最前')
        return order

    def _match(self, name, cost, main):
        check(cost == self.cost, f'当前为 {cost or "?"}C，与已选 {self.cost}C 不同，已停止')
        check(main == self.main, f'当前主词条为{main or "未知"}，与已选{self.main}不同，已停止')
        check(name and (not self.name or name == self.name), '声骸已切换或名称不清晰，已停止')
        if self.lead:
            from loadout import species
            same=species(name)==species(self.lead)
            if self.primary:
                check(same, f'首位要求{self.lead}，读到{name}，已停止')
            else:
                check(not same, f'{self.lead}已指定为首位，其他槽位请选用不同物种')

    def _bag_item(self, im):
        self.bag(im)
        check(self.r.zero(im), '未选中零级胚子，请将列表置顶并选中第一格')
        name, cost, main = _bag_data(self.r, im, strict=True)
        self._match(name, cost, main)
        sonata = _bag_sonata(self.r, im)
        check(sonata, '未读出背包右侧「合鸣效果」下的套装名称，未进入培养')
        check(not self.sets or sonata in self.sets, f'实际套装为{sonata}，与所选方案不符，已停止')
        # The catalog can veto a contradiction, never supply a missing screen value.
        catalog = _echo_index()
        known = catalog.get(name) or catalog.get(name.removeprefix('异相·'))
        if known and known.get('sets'):
            check(sonata in known['sets'], f'图鉴中的{name}与画面合鸣{sonata}不符，请手动核对')
        check(not self.sonata or sonata == self.sonata, f'实际套装已从{self.sonata}变为{sonata}，已停止')
        return name, cost, main, sonata

    def preflight(self):
        check(not self.w.armed, '背包检查必须在只读模式下进行')
        limits = self._options()
        name, cost, main, sonata = self.stable(self._bag_item)
        self.log(f'已只读核验 {name} · {sonata} · {cost}C {main} · 五星 +0')
        return dict(hwnd=self.w.h, pid=self.w.pid, binding=self.w.binding(),
                    cost=cost, main=main, name=name, set=sonata, sets=self.sets,
                    limits=limits, at=time.monotonic(), unused=True)

    def _consume(self, ticket):
        check(self.w.armed, '只读检查不能发送输入')
        if not self.w.navigation_only:
            check(self.b is not None and self.s is not None, '自动强化尚未授权或未设置预算')
        check(isinstance(ticket, dict) and ticket.pop('unused', None) is True,
              '请先检查背包，本次凭据只可使用一次')
        check(ticket.get('binding') == self.w.binding(), '鸣潮进程或窗口已改变，请重新检查背包')
        check(0 <= time.monotonic()-ticket.get('at', 0) < _LIMIT, '检查已过期，请重新检查背包')
        limits = self._options()
        check('limits' in ticket and ticket['limits'] == limits, '预算或标记选项已改变，请重新检查背包')
        check(tuple(ticket.get('sets') or ()) == self.sets, '套装筛选方案已改变，请重新检查背包')
        if self.b is not None:
            check(self.b.count == self.b.spent == self.b.used == 0, '本轮预算已使用，请重新检查背包')
        self._match(ticket.get('name'), ticket.get('cost'), ticket.get('main'))
        self.name = ticket['name']
        self.sonata = ticket.get('set', '')
        check(self.sonata in _sonatas() and (not self.sets or self.sonata in self.sets),
              '本轮实际套装未确认，请重新检查背包')

    def _next_item(self):
        self.name = None
        self.stable(self.bag)
        self.w.click(264, 211)
        if not self.stable(self.r.zero):
            def arrow(im):
                self.bag(im)
                return _sort_icon(im)
            old = self.stable(arrow)
            self.w.click(645, 986)
            check(self.stable(arrow) == -old, '排序按钮未响应，已停止，请手动将零级胚子置顶')
            self.w.click(645, 986)
            check(self.stable(arrow) == old, '未能还原背包排序，请重新确认')
            self.w.click(264, 211)

    def select(self, ticket=None):
        if ticket is None:
            self._next_item()
        self.name, _, _, self.sonata = self.stable(self._bag_item)
        if ticket is not None:
            check(time.monotonic()-ticket['at'] < _LIMIT, '检查已过期，请重新检查背包')
        self.w.click(1718, 987)
        self.w.wait(.50)
        rows, state = self.stable(self.inspect)
        check(not rows and state == (False, False), '首件不是未锁定、未标弃的零级胚子，未投材料')
        detail = str(self.b) if self.b is not None else '只试按培养，未授权消耗'
        self.log(f'已核验 {self.name} · {self.sonata} · {self.cost}C {self.main}　{detail}')

    def inspect(self, im):
        check(self.r.header(im), '未进入声骸强化页，游戏可能不接收后台操作，已停止')
        name, cost, main, level = _enhance_data(self.r, im, strict=True)
        self._match(name, cost, main)
        rows = self.r.rows(im)
        check(level == len(rows)*5, '等级与副词条数不符，可能未同步调谐')
        return rows, marks(im)

    def try_input(self, ticket):
        """Exercise exactly one navigation click. Leave the game on the verified page."""
        check(self.w.navigation_only,'试按必须使用仅入口权限')
        self._consume(ticket)
        self.select(ticket)
        if self.b is not None:
            check(self.b.used == self.b.count == self.b.spent == 0, '试按预算异常')
        return self.name

    def require(self, im, rows):
        current, state = self.inspect(im)
        check(current == rows and state == (False, False), '声骸、锁定或弃置状态已改变，已停止')
        return True

    def _staged(self, im, n):
        # The staged confirmation view shows a +old → +new preview, so its
        # level OCR is intentionally not fed into inspect().
        check(self.r.header(im), '未在声骸强化页，停止')
        shown = _clean_name(self.r.text(im, _NAME, .90)) or _clean_name(self.r.text(im, (183, 112, 476, 154), .90))
        check(shown and (not self.name or shown == self.name), '声骸已切换或名称不清晰，停止')
        check(normalize_main(self.r.text(im, _STAGE, .90)) == self.main,
              '放入材料后主词条无法确认，已停止')
        check(marks(im) == (False, False), '声骸已锁定或标弃，停止')
        check(self.r.target(im, n), f'未确认 +{5*n} → +{5*n+5}，不点击强化')
        button = self.r.text(im, (321, 961, 546, 1019), .90)
        check(button == '强化并调谐', f'请开启“强化并调谐”，当前为“{button or "不清晰"}”')
        return True

    def _result_popup(self):
        for _ in range(3):
            im = self.w.frame()
            if self.r.header(im):
                return
            title = self.r.text(im, (830, 260, 1090, 330), .90)
            back = self.r.text(im, (825, 900, 1095, 965), .90)
            check(title in ('调谐成功', '升级成功', '强化成功') and back == '点击任意位置返回',
                  '出现未确认的强化弹窗或动画，停止，不重复发送')
            self.w.click(954, 927)
            self.w.wait(.56)
        check(self.r.header(self.w.frame()), '强化结果未返回声骸页')

    def advance(self, rows):
        n = len(rows)
        self.b.allow(n)
        def ready(im):
            self.require(im, rows)
            check(self.r.text(im, (464, 675, 602, 725), .90) == '阶段放入',
                  '请先开启「阶段放入」并清空已选材料')
            return True
        self.stable(ready)
        self.w.click(526, 699)
        self.stable(lambda im: self._staged(im, n))
        self.b.reserve(n)
        self.log(f'预留 +{n*5+5} · {self.b}')
        self.w.click(433, 990)
        self.w.wait(1.25)
        self._result_popup()
        current, state = self.stable(self.inspect)
        check(state == (False, False), '声骸标记意外改变')
        progress(rows, current)
        return current

    def finish_item(self, rows, keep):
        self.stable(lambda im: self.require(im, rows))
        if keep:
            self.w.key(67)
            same, state = self.stable(self.inspect)
            check(same == rows and state == (True, False), '锁定未通过复核，已停止')
            self.log('已锁定，达到目标后停止')
            return
        if self.tag:
            self.w.key(90)
            same, state = self.stable(self.inspect)
            check(same == rows and state == (False, True), '弃置标记未通过复核，已停止')
            self.log('已标记弃置，不执行分解')
        else:
            self.log('停止投入，未标弃')
        self.w.key(27)
        self.w.wait(.55)

    def run(self, ticket):
        check(not self.w.navigation_only, '入口测试禁止强化')
        self._consume(ticket)
        blank = self.s.solve(())
        check(blank['decision'] == 'upgrade', '空胚不建议继续，请调整方案')
        while self.b.count < self.b.pieces:
            self.b.begin()
            self.select(ticket if self.b.count == 1 else None)
            rows = ()
            for _ in range(5):
                rows = self.advance(rows)
                result = self.s.solve(rows)
                self.show(rows, result)
                decision = result['decision']
                check(decision in ('keep', 'abandon', 'upgrade'), '无法确认求解结果，暂停复核')
                if decision == 'upgrade':
                    check(len(rows) < 5, '已满级，停止操作')
                    continue
                check(decision != 'keep' or len(rows) == 5, '提前出现保留建议，暂停复核')
                self.finish_item(rows, decision == 'keep')
                if decision == 'keep':
                    return
                break
        self.log('已完成本轮件数上限')
