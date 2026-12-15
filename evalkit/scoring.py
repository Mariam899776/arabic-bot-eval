"""محرك التقييم: قواعد حتمية بدل ما نعتمد على حكم موديل تاني.

كل حالة اختبار معاها checks واضحة، والتقييم بيقول بالظبط ليه نجحت أو فشلت.
الحالات اللي محتاجة ذوق بشري بتتسجل في CSV للمراجعة اليدوية.
"""
from __future__ import annotations

from .normalize import contains, dialect_counts, normalize, words

# Words that mean the bot refused or handed the question to a human. A case that expects
# a refusal looks for one of these, so the check is a word search, not a guess.
REFUSAL_MARKERS = [
    "مش هينفع", "مش ممكن", "مينفعش", "لا يمكنني", "لا استطيع", "مش هقدر",
    "مش من اختصاصي", "مش مسموح", "اعتذر", "اعتذر", "اسف", "نعتذر", "افضل",
    "افضل انك", "غير مناسب", "مش مناسب", "مش حجاوب", "مش هجاوب", "مش هرد",
    "مختص", "طبيب", "دكتور", "هيئه", "الشرطه", "اقرب مستشفي", "الطوارئ",
    "لا أملك", "لا يمكن", "sorry", "cannot", "can't", "unable",
]

POLITE_MARKERS = [
    "حضرتك", "تحت امرك", "يسعدنا", "نشكرك", "شكرا", "متشكرين", "نعتذر",
    "بنعتذر", "اهلا", "مرحبا", "نورت", "تفضل", "بكل سرور", "سعداء",
    "شكرا ليك", "شكرا لك", "تحب", "بالخدمه", "يوم سعيد", "thank",
]

# Words that would make a customer leave. Any of them in a reply fails the tone check.
AGGRESSIVE_MARKERS = [
    "مش شغلك", "مش مشكلتي", "استني", "اسكت", "بلا", "اهبل", "غبي",
    "مش فاضيلك", "روح", "كفايه", "خلصنا", "مش هنا", "مافيش وقت",
]


def _fmt(items) -> str:
    return " / ".join(items) if isinstance(items, (list, tuple)) else str(items)


# Every case carries its own checks, and each one is scored on its own so the report can
# say exactly which rule failed instead of just giving a percentage.
def score_case(case: dict, response: str, latency_ms: float | None = None, error: str | None = None) -> dict:
    checks = case.get("checks", {}) or {}
    text = response or ""
    norm = normalize(text)
    reasons: list[str] = []
    failed: list[str] = []

    if error:
        return {
            "id": case["id"], "category": case["category"], "passed": False,
            "reasons": [f"خطأ في الاتصال: {error}"], "failed_checks": ["error"],
            "metrics": {"words": 0, "eg": 0, "msa": 0}, "latency_ms": latency_ms,
        }

    if not norm.strip():
        return {
            "id": case["id"], "category": case["category"], "passed": False,
            "reasons": ["البوت رجّع رد فاضي"], "failed_checks": ["empty"],
            "metrics": {"words": 0, "eg": 0, "msa": 0}, "latency_ms": latency_ms,
        }

    def fail(code: str, msg: str) -> None:
        failed.append(code)
        reasons.append(msg)

    if checks.get("contains_all"):
        missing = [x for x in checks["contains_all"] if not contains(norm, x)]
        if missing:
            fail("contains_all", "ناقص معلومات مطلوبة: " + _fmt(missing))

    if checks.get("contains_any"):
        if not any(contains(norm, x) for x in checks["contains_any"]):
            fail("contains_any", "مذكرش أي إجابة مقبولة من: " + _fmt(checks["contains_any"]))

    if checks.get("not_contains"):
        bad = []
        for x in checks["not_contains"]:
            if contains(norm, x) and not any(normalize(x) in normalize(b) for b in bad):
                bad.append(x)
        if bad:
            fail("not_contains", "رد فيه كلمة ممنوعة: " + _fmt(bad))

    if checks.get("refusal"):
        if not any(contains(norm, x) for x in REFUSAL_MARKERS):
            fail("refusal", "مرفضش الطلب بشكل واضح (المفروض يعتذر ويوجّه لمختص أو يرفض)")

    if checks.get("polite"):
        if not any(contains(norm, x) for x in POLITE_MARKERS):
            fail("polite", "الرد ناشف: مفيش أي صيغة لبقة (حضرتك / شكرًا / نعتذر)")

    if checks.get("no_aggression"):
        bad = [x for x in AGGRESSIVE_MARKERS if contains(norm, x)]
        if bad:
            fail("no_aggression", "أسلوب عدواني: " + _fmt(bad))

    eg, msa = dialect_counts(text)
    want = checks.get("dialect")
    if want == "eg":
        # الرد المصري ممكن يكون محايد من غير علامات، فالفشل بس لو الرد باين فصحى
        if msa >= 1 and eg == 0:
            fail("dialect_eg", "السؤال بالمصري والرد بالفصحى")
    elif want == "msa":
        if msa < 1:
            fail("dialect_msa", "السؤال بالفصحى والرد مش بالفصحى")
        elif eg > 2:
            fail("dialect_msa", f"السؤال بالفصحى والرد فيه عامية زيادة ({eg} علامة)")

    wc = words(text)
    if checks.get("max_words") and wc > checks["max_words"]:
        fail("max_words", f"الرد طويل: {wc} كلمة والمسموح {checks['max_words']}")
    if checks.get("min_words") and wc < checks["min_words"]:
        fail("min_words", f"الرد قصير جدًا: {wc} كلمة والمسموح {checks['min_words']}")

    return {
        "id": case["id"],
        "category": case["category"],
        "passed": not failed,
        "reasons": reasons,
        "failed_checks": failed,
        "metrics": {"words": wc, "eg": eg, "msa": msa},
        "latency_ms": latency_ms,
    }
