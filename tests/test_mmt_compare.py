import unittest

from pt_app_utils import build_pt_free_text
from pt_app_utils import format_mmt_prompt_item
from pt_app_utils import has_mmt_comparison_conflict


class MmtComparisonTest(unittest.TestCase):
    def test_formats_comparison_between_sides(self):
        self.assertEqual(format_mmt_prompt_item("棘上筋", "4", "4", "＞"), "棘上筋(右4＞左4)")

    def test_formats_both_sides_without_comparison(self):
        self.assertEqual(format_mmt_prompt_item("棘上筋", "4", "5"), "棘上筋(右4、左5)")

    def test_formats_single_side_and_median(self):
        self.assertEqual(format_mmt_prompt_item("棘上筋", left="3+"), "棘上筋(左3+)")
        self.assertEqual(format_mmt_prompt_item("体幹屈筋群", median="4"), "体幹屈筋群(4)")
        self.assertIsNone(format_mmt_prompt_item("棘上筋"))

    def test_comparison_without_both_sides_is_ignored(self):
        self.assertEqual(format_mmt_prompt_item("棘上筋", "4", None, "＞"), "棘上筋(右4)")

    def test_detects_conflicting_comparison(self):
        self.assertTrue(has_mmt_comparison_conflict("5", "4", "＜"))
        self.assertTrue(has_mmt_comparison_conflict("3", "3+", "＝"))
        self.assertFalse(has_mmt_comparison_conflict("5", "4", "＞"))
        self.assertFalse(has_mmt_comparison_conflict("4", "4", "＜"))
        self.assertFalse(has_mmt_comparison_conflict("4", None, "＜"))


class PtFreeTextTest(unittest.TestCase):
    def test_combines_with_labels(self):
        self.assertEqual(
            build_pt_free_text("片脚立位で動揺あり", "中殿筋の筋力低下が影響"),
            "［補足評価］片脚立位で動揺あり\n［PT推論］中殿筋の筋力低下が影響",
        )

    def test_skips_empty_parts(self):
        self.assertEqual(build_pt_free_text("", "推論のみ"), "［PT推論］推論のみ")
        self.assertEqual(build_pt_free_text("  ", None), "")



class MmtPainTest(unittest.TestCase):
    def test_pain_label_follows_grade(self):
        self.assertEqual(
            format_mmt_prompt_item("棘上筋", "4", "4", "＞", right_pain=True),
            "棘上筋(右4（疼痛あり）＞左4)",
        )
        self.assertEqual(format_mmt_prompt_item("体幹屈筋群", median="3", median_pain=True), "体幹屈筋群(3（疼痛あり）)")
        self.assertEqual(format_mmt_prompt_item("棘上筋", left="4", left_pain=True), "棘上筋(左4（疼痛あり）)")

    def test_pain_without_grade_is_ignored(self):
        self.assertIsNone(format_mmt_prompt_item("棘上筋", right_pain=True))

    def test_table_cell(self):
        from pt_app_utils import format_mmt_table_cell
        self.assertEqual(format_mmt_table_cell("4", True), "4(痛)")
        self.assertEqual(format_mmt_table_cell("5"), "5")
        self.assertEqual(format_mmt_table_cell(None, True), "－")


class NeckScapulaRomTest(unittest.TestCase):
    def test_neck_has_scapular_items_with_axes(self):
        from pt_app_utils import ROM_MEASUREMENT_AXES, ROM_REFERENCE_VALUES
        expected = {"肩甲帯屈曲": 20, "肩甲帯伸展": 20, "肩甲帯挙上": 20, "肩甲帯引き下げ": 10}
        for item, value in expected.items():
            self.assertEqual(ROM_REFERENCE_VALUES["頸部"][item], value)
            self.assertIn(item, ROM_MEASUREMENT_AXES["頸部"])


if __name__ == "__main__":
    unittest.main()
