import unittest

from pt_app_utils import BALANCE_EVALUATION_JOINTS
from pt_app_utils import LUMBAR_KEY_MUSCLES
from pt_app_utils import MMT_MYOTOME_MAP
from pt_app_utils import SEGMENT_REFLEXES
from pt_app_utils import build_sit_to_stand_line
from pt_app_utils import count_entered_values
from pt_app_utils import format_reflex_prompt_items
from pt_app_utils import group_rom_items


class ReflexPromptTest(unittest.TestCase):
    def test_only_tested_sides_are_listed(self):
        results = {"右": {"膝蓋腱反射": "正常(＋)", "アキレス腱反射": None}, "左": {"膝蓋腱反射": "低下(±)"}}
        items = format_reflex_prompt_items(results, SEGMENT_REFLEXES["腰部"])
        self.assertEqual(items, ["膝蓋腱反射(L4)：右正常(＋)、左低下(±)"])

    def test_nothing_tested_returns_empty(self):
        self.assertEqual(format_reflex_prompt_items({"右": {}, "左": {}}, SEGMENT_REFLEXES["頸部"]), [])

    def test_cervical_levels(self):
        self.assertEqual(list(SEGMENT_REFLEXES["頸部"]), ["C5", "C6", "C7"])


class KeyMuscleTest(unittest.TestCase):
    def test_lumbar_key_muscles_have_myotome(self):
        self.assertEqual(list(LUMBAR_KEY_MUSCLES.values()), ["L2", "L3", "L4", "L5", "S1"])
        for muscle in LUMBAR_KEY_MUSCLES:
            self.assertIn(muscle, MMT_MYOTOME_MAP)

    def test_lumbar_balance_enabled(self):
        self.assertIn("腰部", BALANCE_EVALUATION_JOINTS)
        self.assertNotIn("頸部", BALANCE_EVALUATION_JOINTS)


class RomGroupTest(unittest.TestCase):
    def test_groups_keep_order_and_default(self):
        groups = group_rom_items(["屈曲", "股関節屈曲", "伸展", "SLR"], {"屈曲": "体幹", "伸展": "体幹", "股関節屈曲": "股関節"}, "腰部")
        self.assertEqual(groups, [("体幹", ["屈曲", "伸展"]), ("股関節", ["股関節屈曲"]), ("腰部", ["SLR"])])

    def test_count_entered_values(self):
        state = {"c_屈曲": 30, "r_外転": None, "l_外転": "", "r_内旋(結帯)": "L1-5"}
        self.assertEqual(count_entered_values(state, ["c_屈曲", "r_外転", "l_外転", "r_内旋(結帯)", "x"]), 2)


class SitToStandLineTest(unittest.TestCase):
    def test_full_line(self):
        line = build_sit_to_stand_line(
            findings_common=["上肢の支持が必要（座面・膝・手すり）"],
            findings_right=["荷重回避（反対側へ偏位）"],
            five_times_seconds=12.34,
            cs30_count=10,
            condition="座面高40cm",
        )
        self.assertEqual(
            line,
            "5回立ち上がりテスト12.3秒、CS-30 10回（条件：座面高40cm）、上肢の支持が必要（座面・膝・手すり）、"
            "右下肢：荷重回避（反対側へ偏位）",
        )

    def test_empty(self):
        self.assertEqual(build_sit_to_stand_line(), "")

    def test_condition_without_measurement(self):
        self.assertEqual(build_sit_to_stand_line(condition="手すり使用"), "条件：手すり使用")
