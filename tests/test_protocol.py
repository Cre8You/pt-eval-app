import datetime
import unittest
from types import SimpleNamespace

from pt_app_utils import build_protocol_prompt
from pt_app_utils import build_protocol_section
from pt_app_utils import extract_grounding_sources


def _response(chunks):
    metadata = SimpleNamespace(grounding_chunks=chunks)
    return SimpleNamespace(candidates=[SimpleNamespace(grounding_metadata=metadata)])


class ProtocolTest(unittest.TestCase):
    def test_prompt_contains_only_keyword_and_date(self):
        prompt = build_protocol_prompt("ACL再建術後", datetime.date(2026, 12, 7))
        self.assertIn("キーワード：ACL再建術後", prompt)
        self.assertIn("基準日：2026/12/07", prompt)
        self.assertIn("【要確認】", prompt)

    def test_extracts_unique_sources(self):
        web = lambda t, u: SimpleNamespace(web=SimpleNamespace(title=t, uri=u, domain=None))
        response = _response([web("A", "https://a"), web("A", "https://a"), web("B", "https://b")])
        self.assertEqual(extract_grounding_sources(response), [("A", "https://a"), ("B", "https://b")])

    def test_missing_metadata_returns_empty(self):
        self.assertEqual(extract_grounding_sources(SimpleNamespace(candidates=None)), [])

    def test_section_marks_missing_sources(self):
        section = build_protocol_section("腱板修復術後", datetime.date(2026, 12, 7), "本文", [])
        self.assertIn("【参考プロトコール：腱板修復術後（基準日 2026/12/07）】", section)
        self.assertIn("【要確認】", section)


if __name__ == "__main__":
    unittest.main()
