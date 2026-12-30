import json
import unittest
import os
from pathlib import Path
from imports import parse_text, parse_image, Stop


def _sample(name):
    base = Path(os.environ.get("ECHO_PILOT_BUILD", r"F:\AI\tmp\echopilot2"))
    for location in ("imports", "roster"):
        path = base / location / name
        if path.is_file():
            return path
    return None


class ImportTests(unittest.TestCase):
    def test_echo_studio_packet(self):
        data = parse_text('{"buffEntries":[{"buffName":"Crit_Rate","buffValue":63},{"buffName":"Attack_Flat","buffValue":50}]}')
        self.assertEqual(data[0]["rows"], [[0, 63], [5, 50]])
        self.assertEqual(data[0]["source"], "Echo Studio")

    def test_xwuid_like_object(self):
        data = parse_text(json.dumps({"role":"\u5fc3\u6708\u72d0", "phantomData":{"equipPhantomList":[
            {"cost":4,"level":25,"phantomProp":{"name":"\u58f0\u9ab8"},"fetterDetail":{"name":"\u5957\u88c5"},
             "mainProps":[{"attributeName":"\u66b4\u51fb\u4f24\u5bb3","attributeValue":"44%"}],
             "subProps":[{"attributeName":"\u66b4\u51fb","attributeValue":"10.5%"},{"attributeName":"\u653b\u51fb","attributeValue":"60"}]}
        ]}},ensure_ascii=False))
        self.assertEqual(data[0]["role"], "\u5fc3\u6708\u72d0")
        self.assertEqual(data[0]["cost"], 4)
        self.assertEqual(data[0]["main"], "\u66b4\u51fb\u4f24\u5bb3")
        self.assertEqual(data[0]["rows"], [[0,105],[5,60]])

    def test_external_total_is_not_item_score(self):
        for value in ("XWUID total score: 177.5", "total score: 38.2",
                      "小维 面板评分 48.31", "声骸总评分 41", '{"score":44,"skillList":[]}'):
            with self.subTest(value=value), self.assertRaises(Stop):
                parse_text(value)
        item = parse_text("overall score: 45\n暴击 10.5%")[0]
        self.assertIsNone(item["score"])
        self.assertTrue(item["warnings"])
        item = parse_text("小维 38.88分")[0]
        self.assertEqual(item["rows"], [])
        self.assertEqual(item["score"], 38.88)
        self.assertTrue(item["warnings"])

    def test_separate_cost_name_and_mixed_multiline_cards(self):
        data = parse_text(
            "角色：测试角色\n声骸：角\n4C 主词条：暴击伤害 44%\n攻击 150\n"
            "副词条：暴击 10.5%\n声骸：角鳄\n3C 主词条：热熔伤害加成\n暴击\n6.3%")
        self.assertEqual([(i["role"], i["name"], i["cost"], i["main"], i["rows"]) for i in data],
                         [("测试角色", "角", 4, "暴击伤害", [[0, 105]]),
                          ("测试角色", "角鳄", 3, "热熔伤害加成", [[0, 63]])])
        self.assertFalse(any(i["warnings"] for i in data))

    def test_display_units_not_guessed(self):
        data = parse_text("1C 主词条：攻击 18% 生命 2280\n副词条：攻击 11.6% 攻击 60 暴击 10.3% 错误 8.8%")
        self.assertEqual(data[0]["main"], "攻击")
        self.assertEqual(data[0]["rows"], [[2, 116], [5, 60]])
        self.assertTrue(any("10.3%" in m for m in data[0]["warnings"]))
        duplicate = parse_text("暴击 6.3% 暴击 6.9% 攻击 40")[0]
        self.assertEqual(duplicate["rows"], [[5, 40]])
        self.assertTrue(duplicate["warnings"])
        wrong = parse_text('{"cost":3,"main":"暴击","rows":[[0,105]]}')[0]
        self.assertEqual(wrong["main"], "")
        self.assertTrue(wrong["warnings"])

    def test_nested_rank_and_skipped_invalid_records(self):
        data = parse_text(json.dumps({"records": [
            {"score": 38.12, "phantom": {"cost": 1, "level": 5, "subProps": [
                {"attributeName": "暴击", "attributeValue": "6.3%"}]}},
            {"buffEntries": [{"buffName": "Crit_Rate", "buffValue": 64}]}]}))
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["rows"], [[0, 63]])
        self.assertEqual(data[0]["score"], 38.12)
        self.assertTrue(data[0]["warnings"])

    def test_ambiguous_image_text_needs_review(self):
        data = parse_text("\u89d2 4C main: \u66b4\u51fb\u4f24\u5bb3 score: 39.84\n\u66b4\u51fb: 9.9%\n\u66b4\u51fb\u4f24\u5bb3: 17.4%\n\u653b\u51fb: 11.6%\n\u653b\u51fb: 60\n\u5171\u9e23\u6548\u7387: 10%")
        self.assertEqual(len(data[0]["rows"]), 5)
        self.assertEqual(data[0]["score"], 39.84)

    def test_invalid_packet_fails_closed(self):
        with self.assertRaises(Stop):
            parse_text('{"buffEntries":[{"buffName":"Crit_Rate","buffValue":64}]}')

    def test_public_map_if_present(self):
        path = _sample("map_1.json")
        if path is None:
            self.skipTest("公开小维测试数据不在本机")
        data = parse_text(path.read_text(encoding="utf-8"))
        self.assertEqual(len(data), 335)
        self.assertEqual(sum(len(e["rows"]) == 5 for e in data), 320)
        self.assertTrue(all(e["role"] for e in data))
        self.assertEqual(sum(len(e["rows"]) == 3 and bool(e["warnings"]) for e in data), 15)

    def test_public_panel_if_present(self):
        path = _sample("panel.webp")
        if path is None:
            self.skipTest("公开小维测试图不在本机")
        from PIL import Image
        from reader import Reader
        with Image.open(path) as im:
            items = parse_image(im, Reader())
        self.assertEqual([i["cost"] for i in items], [4, 3, 3, 1, 1])
        self.assertEqual([i["main"] for i in items], ["暴击伤害", "攻击", "热熔伤害加成", "攻击", "攻击"])
        for item in items:
            self.assertEqual(item["rows"], [[0, 105], [1, 210], [2, 116], [5, 60], [12, 116]])
            self.assertEqual(item["score"], 50.0)

    def test_live_generic_card_ocr(self):
        from PIL import Image, ImageDraw, ImageFont
        from reader import Reader
        path = Path(r"C:\Windows\Fonts\msyh.ttc")
        if not path.is_file():
            self.skipTest("缺少合成中文测试图用的微软雅黑字体")
        im = Image.new("RGB", (610, 480), "#111927")
        draw = ImageDraw.Draw(im)
        font = ImageFont.truetype(str(path), 32)
        lines = ["4C 主词条 暴击伤害", "单件评分 39.85 分", "暴击 10.5%", "暴击伤害 21.0%",
                 "攻击 11.6%", "攻击 60", "共鸣效率 10.0%"]
        for i, line in enumerate(lines):
            draw.text((22, 15+i*63), line, fill="white", font=font)
        data = parse_image(im, Reader())
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["rows"], [[0, 105], [1, 210], [2, 116], [5, 60], [8, 100]])
        self.assertEqual(data[0]["score"], 39.85)
        self.assertTrue(data[0]["warnings"])

if __name__ == "__main__":
    unittest.main()
