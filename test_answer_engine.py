import unittest

import agent_toolbox as tb


class AnswerEngineTest(unittest.TestCase):
    def test_render_has_exam_shape(self):
        out = tb.render(tb.SAMPLE_BANK[0])
        self.assertIn("INTRO", out)
        self.assertIn("CONCLUSION", out)
        self.assertIn("KEYWORDS:", out)
        self.assertIn("- ", out)

    def test_find_by_id_and_question(self):
        self.assertIsNotNone(tb.find("gs2-federalism"))
        self.assertIsNotNone(tb.find("Federalism under the Indian Constitution is not confederal. Examine. (GS2)"))

    def test_unknown_question_is_none(self):
        self.assertIsNone(tb.answer("who wrote the constitution of mars?"))

    def test_x402_probe_reports_clearly(self):
        result = tb.probe("https://invalid.invalid/none")
        self.assertIn("paywalled", result)
        self.assertIs(result["paywalled"], False)


if __name__ == "__main__":
    unittest.main()
