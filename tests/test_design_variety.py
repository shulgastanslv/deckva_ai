import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

import agent
import search


class DesignReferenceTests(unittest.TestCase):
    def test_design_queries_look_for_designer_layouts(self) -> None:
        queries = " ".join(search.build_design_queries("керамика", "carousel")).casefold()
        self.assertIn("designer", queries)
        self.assertIn("layout", queries)
        self.assertNotIn("editorial layout", queries)
        self.assertIn("graphic design", queries)

    def test_brief_form_detects_guide_sources_and_code(self) -> None:
        self.assertEqual(agent.brief_form("гайд по керамике"), "guide")
        self.assertEqual(agent.brief_form("источники по цвету"), "sources")
        self.assertEqual(agent.brief_form("пример кода на python"), "code")


if __name__ == "__main__":
    unittest.main()
