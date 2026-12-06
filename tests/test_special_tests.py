"""スペシャルテストの定義チェック。

pt_app.py は読み込むと画面処理が動くため、import せずに構文解析で定義だけを取り出す。
"""
import ast
import unittest
from pathlib import Path

APP_PATH = Path(__file__).resolve().parent.parent / "pt_app.py"


def _load_definitions():
    tree = ast.parse(APP_PATH.read_text(encoding="utf-8"))
    joint_config = special_help = None
    for node in tree.body:
        if not (isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)):
            continue
        name = node.targets[0].id
        if name == "SPECIAL_TEST_HELP":
            special_help = ast.literal_eval(node.value)
        elif name == "JOINT_CONFIG":
            joint_config = {}
            for key_node, value_node in zip(node.value.keys, node.value.values):
                keys = [k.value for k in value_node.keys]
                special_node = value_node.values[keys.index("special")]
                joint_config[key_node.value] = [e.value for e in special_node.elts]
    return joint_config, special_help


class SpecialTestDefinitionTest(unittest.TestCase):
    def setUp(self):
        self.special_by_joint, self.special_help = _load_definitions()

    def test_every_special_test_has_help_text(self):
        for joint, tests in self.special_by_joint.items():
            for test in tests:
                with self.subTest(joint=joint, test=test):
                    self.assertTrue(self.special_help.get(test))

    def test_no_duplicate_special_tests_in_joint(self):
        for joint, tests in self.special_by_joint.items():
            with self.subTest(joint=joint):
                self.assertEqual(len(tests), len(set(tests)))


if __name__ == "__main__":
    unittest.main()
