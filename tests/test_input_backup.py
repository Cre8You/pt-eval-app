import datetime
import unittest

from pt_app_utils import build_input_backup_file_name
from pt_app_utils import build_input_backup_text
from pt_app_utils import parse_input_backup_text


class InputBackupTest(unittest.TestCase):
    def setUp(self):
        self.state = {
            "joint": "膝関節",
            "diagnosis": "テスト病名",
            "onset_date": datetime.date(2026, 11, 1),
            "r_屈曲": 120,
            "grip_strength_r": 25.5,
            "rpain_屈曲": True,
            "ef_r_屈曲": ["軟部組織性"],
            "c_伸展": None,
            "dates_confirmed_consider": True,
            "privacy_confirmed_consider": True,
            "btn_generate_consider": False,
            "generation_result": {"x": 1},
            "backup_uploader": object(),
            "unknown_object": object(),
        }
        self.now = datetime.datetime(2026, 12, 9, 13, 5)

    def test_round_trip_keeps_inputs(self):
        text = build_input_backup_text(self.state, "1.9.0", self.now)
        values, version = parse_input_backup_text(text)
        self.assertEqual(version, "1.9.0")
        self.assertEqual(values["onset_date"], datetime.date(2026, 11, 1))
        self.assertEqual(values["r_屈曲"], 120)
        self.assertEqual(values["grip_strength_r"], 25.5)
        self.assertIs(values["rpain_屈曲"], True)
        self.assertEqual(values["ef_r_屈曲"], ["軟部組織性"])
        self.assertIsNone(values["c_伸展"])

    def test_confirmations_and_buttons_are_not_saved(self):
        values, _ = parse_input_backup_text(build_input_backup_text(self.state, "1.9.0", self.now))
        for key in ("dates_confirmed_consider", "privacy_confirmed_consider", "btn_generate_consider", "generation_result", "backup_uploader", "unknown_object"):
            self.assertNotIn(key, values)

    def test_header_has_privacy_notice(self):
        text = build_input_backup_text(self.state, "1.9.0", self.now)
        self.assertTrue(text.startswith("#"))
        self.assertIn("院内のPCにだけ保存", text)

    def test_rejects_other_files(self):
        for bad in ("ただのメモ", '{"format": "other"}', ""):
            with self.assertRaises(ValueError):
                parse_input_backup_text(bad)

    def test_ignores_tampered_confirmation_keys(self):
        text = build_input_backup_text({"diagnosis": "a"}, "1.9.0", self.now).replace(
            '"values": {', '"values": {"privacy_confirmed_consider": {"v": true}, "btn_x": {"v": true}, "bad": {"v": {"a": 1}},'
        )
        values, _ = parse_input_backup_text(text)
        self.assertEqual(values, {"diagnosis": "a"})

    def test_file_name_has_no_patient_info(self):
        self.assertEqual(build_input_backup_file_name("膝関節", self.now), "入力バックアップ_膝関節_20261209_1305.txt")

    def test_reset_value_by_type(self):
        from pt_app_utils import build_reset_value
        today = datetime.date(2026, 12, 9)
        self.assertEqual(
            [build_reset_value(v, today) for v in ("abc", True, ["筋"], datetime.date(2026, 1, 1), 120, None)],
            ["", False, [], today, None, None],
        )


if __name__ == "__main__":
    unittest.main()
