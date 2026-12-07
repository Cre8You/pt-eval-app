import unittest

from pt_app_utils import build_output_quality_instruction
from pt_app_utils import find_instruction_leftovers
from pt_app_utils import split_check_items


class OutputQualityTest(unittest.TestCase):
    def test_initial_rules_cover_style_and_sections(self):
        text = build_output_quality_instruction(False)
        self.assertIn("である調", text)
        self.assertIn("しびれ", text)
        self.assertIn("頸部", text)

    def test_reevaluation_rules_have_no_karte_rules(self):
        text = build_output_quality_instruction(True)
        self.assertNotIn("電子カルテ用はすべて", text)
        self.assertIn("20文字以内", text)

    def test_finds_instruction_leftovers(self):
        self.assertEqual(find_instruction_leftovers("目標を達成する（100文字以内）"), ["（100文字以内）"])
        self.assertEqual(find_instruction_leftovers("夜間痛が消失する。"), [])

    def test_splits_adl_and_observation(self):
        adl, obs = split_check_items(["着替え困難", "扁平足", "Toe-out", "階段下り困難"])
        self.assertEqual(adl, ["着替え困難", "階段下り困難"])
        self.assertEqual(obs, ["扁平足", "Toe-out"])


if __name__ == "__main__":
    unittest.main()
