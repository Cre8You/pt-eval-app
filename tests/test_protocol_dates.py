import datetime
import unittest

from pt_app_utils import add_dates_to_protocol
from pt_app_utils import build_output_download_text
from pt_app_utils import build_protocol_prompt
from pt_app_utils import build_protocol_section
from pt_app_utils import format_used_models
from pt_app_utils import resolve_protocol_start_date

START = datetime.date(2026, 12, 1)


class ProtocolDatesTest(unittest.TestCase):
    def test_adds_dates_to_phase_headings(self):
        cases = {
            "■ 術後0〜2週：保護期": "■ 術後0〜2週（2026/12/01〜2026/12/15）：保護期",
            "■ 術後2週〜6週": "■ 術後2週〜6週（2026/12/15〜2027/01/12）",
            "■ 術後12週以降：復帰期": "■ 術後12週以降（2027/02/23〜）：復帰期",
            "■ 術後2週まで": "■ 術後2週まで（〜2026/12/15）",
            "■ 最初の2週間": "■ 最初の2週間（2026/12/01〜2026/12/15）",
            "■ 術後3〜6か月": "■ 術後3〜6か月（2027/03/01〜2027/06/01）",
            "■ 術後６週～３ヶ月": "■ 術後６週～３ヶ月（2027/01/12〜2027/03/01）",
            "■ 術後3日": "■ 術後3日（2026/12/04）",
            "■ 第1〜2週": "■ 第1〜2週（2026/12/01〜2026/12/14）",
            "■ 術後3週目": "■ 術後3週目（2026/12/15〜2026/12/21）",
            "フェーズ1（0-2週）：保護期": "フェーズ1（0-2週／2026/12/01〜2026/12/15）：保護期",
            "・術後4〜6週：荷重": "・術後4〜6週（2026/12/29〜2027/01/12）：荷重",
        }
        for line, expected in cases.items():
            with self.subTest(line=line):
                self.assertEqual(add_dates_to_protocol(line, START), (expected, 1))

    def test_leaves_descriptions_and_citations(self):
        for line in (
            "・運動は週3回、6週間継続する",
            "・2〜3週に1回評価する",
            "・6週間の筋力トレーニング",
            "・術後12週の成績を比較したRCT",
            "■ 出典：12週のRCT（2024年）",
            "■ 術前2週",
            "■ 2024年12月7日 改訂",
            "■ 注意点・禁忌",
            "■ 術後6〜2週",
        ):
            with self.subTest(line=line):
                self.assertEqual(add_dates_to_protocol(line, START), (line, 0))

    def test_month_end_is_clamped(self):
        text, _ = add_dates_to_protocol("■ 術後1か月", datetime.date(2027, 1, 31))
        self.assertIn("2027/02/28", text)

    def test_start_date_falls_back_to_onset_only_when_not_postoperative(self):
        surgery = datetime.date(2026, 12, 10)
        self.assertEqual(resolve_protocol_start_date("腱板修復術後", surgery, START), (surgery, "入力した起算日"))
        self.assertEqual(resolve_protocol_start_date("足関節捻挫", None, START), (START, "発症日"))
        self.assertEqual(resolve_protocol_start_date("腱板修復術後", None, START), (None, ""))

    def test_section_explains_how_dates_were_made(self):
        base = datetime.date(2026, 12, 22)
        dated = build_protocol_section("足関節捻挫", base, "■ 受傷後0〜1週", [], start_date=START, start_label="発症日")
        self.assertIn("2026/12/01（発症日）を0週として", dated)
        self.assertIn("受傷後0〜1週（2026/12/01〜2026/12/08）", dated)
        self.assertIn("未入力のため", build_protocol_section("腱板修復術後", base, "■ 術後0〜1週", []))
        self.assertIn("付けられませんでした", build_protocol_section("足関節捻挫", base, "本文", [], start_date=START))

    def test_prompt_asks_for_week_headings(self):
        self.assertIn("■ 術後0〜2週", build_protocol_prompt("ACL再建術後", START))


class UsedModelsTest(unittest.TestCase):
    def test_format_and_saved_text(self):
        models = format_used_models("model-a", "model-b")
        self.assertEqual(models, "カルテ・計画書：model-a／プロトコール検索：model-b")
        self.assertEqual(format_used_models("model-a"), "カルテ・計画書：model-a")
        text = build_output_download_text(
            "本文",
            joint="足関節",
            is_reevaluation=False,
            generated_at=datetime.datetime(2026, 12, 22, 9, 0),
            used_models=models,
        )
        self.assertIn(f"使用したAIモデル：{models}\n---", text)


if __name__ == "__main__":
    unittest.main()
