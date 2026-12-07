import unittest

from pt_app_utils import build_text_table
from pt_app_utils import format_rom_table_cell
from pt_app_utils import insert_measurement_table
from pt_app_utils import text_display_width


class MeasurementTableTest(unittest.TestCase):
    def test_columns_are_aligned_by_display_width(self):
        lines = build_text_table(["項目", "右", "左"], [["屈曲", "120°", "180°"], ["外旋", "60°", "－"]])
        self.assertEqual(len(lines), 3)
        widths = {text_display_width(line.split("｜")[0]) for line in lines}
        self.assertEqual(len(widths), 1)
        self.assertTrue(all(line.startswith("　") for line in lines))

    def test_empty_rows_return_no_lines(self):
        self.assertEqual(build_text_table(["項目", "右", "左"], []), [])

    def test_rom_cell_format(self):
        self.assertEqual(format_rom_table_cell(120, True, ["骨"]), "120°(痛)[骨]")
        self.assertEqual(format_rom_table_cell("Th9-12"), "Th9-12")
        self.assertEqual(format_rom_table_cell(None), "－")

    def test_replaces_marker(self):
        text = "関節可動域：\n　［ROM表］\n筋力：\n　［MMT表］\n理学療法評価：\n　本文"
        out = insert_measurement_table(text, "関節可動域：", "［ROM表］", ["　表1"])
        self.assertIn("関節可動域：\n　表1\n筋力：", out)

    def test_inserts_after_heading_when_marker_missing(self):
        text = "関節可動域：\n　屈曲制限あり\n理学療法評価："
        out = insert_measurement_table(text, "関節可動域：", "［ROM表］", ["　表1"])
        self.assertTrue(out.startswith("関節可動域：\n　表1\n　屈曲制限あり"))

    def test_inserts_before_assessment_when_heading_missing(self):
        text = "疼痛：\n　安静時0\n理学療法評価：\n　本文"
        out = insert_measurement_table(text, "筋力：", "［MMT表］", ["　表2"])
        self.assertIn("筋力：\n　表2\n理学療法評価：", out)

    def test_removes_marker_when_no_table(self):
        text = "筋力：\n　［MMT表］\n理学療法評価："
        self.assertNotIn("［MMT表］", insert_measurement_table(text, "筋力：", "［MMT表］", []))


if __name__ == "__main__":
    unittest.main()
