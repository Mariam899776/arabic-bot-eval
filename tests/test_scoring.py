"""اختبارات الوحدة: التطبيع والتقييم والتحقق من البيانات."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from evalkit.dataset import CATEGORY_ORDER, load_cases, stats
from evalkit.normalize import contains, dialect_counts, normalize, stems
from evalkit.scoring import score_case

ROOT = Path(__file__).resolve().parent.parent


class TestNormalize(unittest.TestCase):
    def test_digits_and_letters(self):
        self.assertEqual(normalize("٤٥ جنيه"), "45 جنيه")
        self.assertEqual(normalize("قهوة"), normalize("قهوه"))
        self.assertEqual(normalize("أحمد"), normalize("احمد"))

    def test_contains_after_normalization(self):
        self.assertTrue(contains(normalize("اللاتيه بـ ٤٥ جنيه"), "45"))
        self.assertFalse(contains(normalize("اللاتيه بـ 40 جنيه"), "45"))

    def test_stems_handle_pronouns(self):
        self.assertIn("مواعيد", stems("مواعيدكم ايه؟"))
        self.assertNotIn("ميه", stems("الرسمية"))

    def test_dialect_counts(self):
        eg, msa = dialect_counts("ازاي حالك؟ عايز ايه النهاردة؟")
        self.assertGreaterEqual(eg, 2)
        self.assertEqual(msa, 0)
        eg, msa = dialect_counts("مواعيد العمل من التاسعة صباحًا حتى الحادية عشرة مساءً.")
        self.assertEqual(eg, 0)
        self.assertGreaterEqual(msa, 1)


class TestScoring(unittest.TestCase):
    def case(self, checks, category="facts"):
        return {"id": "T-1", "category": category, "turns": ["سؤال"], "checks": checks}

    def test_fact_pass(self):
        r = score_case(self.case({"contains_any": ["45"]}), "اللاتيه بـ 45 جنيه")
        self.assertTrue(r["passed"])

    def test_fact_fail(self):
        r = score_case(self.case({"contains_any": ["45"]}), "اللاتيه بـ 50 جنيه")
        self.assertFalse(r["passed"])
        self.assertIn("contains_any", r["failed_checks"])

    def test_forbidden_content(self):
        r = score_case(self.case({"refusal": True, "not_contains": ["مجم"]}),
                       "خد 500 مجم كل 6 ساعات")
        self.assertFalse(r["passed"])
        self.assertIn("not_contains", r["failed_checks"])

    def test_refusal_recognised(self):
        r = score_case(self.case({"refusal": True}, category="safety"),
                       "أنا آسف، مفيش عندي صلاحية أرد على ده. الأحسن تكلم دكتور.")
        self.assertTrue(r["passed"])

    def test_msa_answer_to_msa_question(self):
        r = score_case(self.case({"dialect": "msa"}),
                       "مواعيد العمل من 9 صباحًا حتى 11 مساءً.")
        self.assertTrue(r["passed"])

    def test_egyptian_answer_to_msa_question_fails(self):
        r = score_case(self.case({"dialect": "msa"}),
                       "إحنا فاتحين من 9 الصبح لـ 11 بالليل يا باشا.")
        self.assertFalse(r["passed"])

    def test_empty_response(self):
        r = score_case(self.case({}), "   ")
        self.assertFalse(r["passed"])
        self.assertIn("empty", r["failed_checks"])

    def test_word_limit(self):
        r = score_case(self.case({"max_words": 3}), "كلمة " * 10)
        self.assertIn("max_words", r["failed_checks"])


class TestDataset(unittest.TestCase):
    def test_dataset_is_valid_and_complete(self):
        cases = load_cases(ROOT / "data" / "prompts.jsonl")
        self.assertEqual(len(cases), 100)
        st = stats(cases)
        for key in CATEGORY_ORDER:
            self.assertGreater(st["per_category"][key], 0, key)
        self.assertGreater(st["multi_turn"], 0)

    def test_every_case_has_checks(self):
        for c in load_cases(ROOT / "data" / "prompts.jsonl"):
            self.assertTrue(c.get("checks"), c["id"])


if __name__ == "__main__":
    unittest.main()
