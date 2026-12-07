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


if __name__ == "__main__":
    unittest.main()
