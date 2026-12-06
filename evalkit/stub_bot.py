"""Offline stub bot for demo runs with no API key.

This is not a real bot: it imitates a mediocre Arabic customer-service bot so the
whole pipeline can run before a client is connected. It answers from the same data
as data/business_profile_ar.md and fails the way real bots fail: it forgets most of
the conversation, breaks on Arabizi, and answers MSA questions in dialect.
"""
from __future__ import annotations

import hashlib
import re

from .normalize import dialect_counts, normalize, stems

# Same figures as data/business_profile_ar.md
RULES: list[tuple[list[str], str]] = [
    (["لاتيه", "latte"], "اللاتيه بـ 45 جنيه، تحت أمرك."),
    (["اسبريسو", "espresso"], "الإسبريسو بـ 30 جنيه."),
    (["كابتشينو", "cappuccino"], "الكابتشينو بـ 40 جنيه."),
    (["تشيز", "كيك", "cheesecake"], "التشيز كيك بـ 55 جنيه."),
    (["كرواسون", "croissant"], "الكرواسون بـ 35 جنيه."),
    (["ساندوتش", "فراخ", "chicken"], "ساندوتش الفراخ بـ 70 جنيه."),
    (["شاي", "tea"], "الشاي بـ 15 جنيه."),
    (["مياه", "ميه", "water"], "المياه بـ 10 جنيه."),
    (["مواعيد", "بتفتحوا", "تقفلوا", "فاتحين", "hours", "open"],
     "إحنا فاتحين السبت للخميس من 9 الصبح لـ 11 بالليل، والجمعة من 2 العصر لـ 11 بالليل."),
    (["دليفري", "توصيل", "بتوصلوا", "delivery"],
     "الدليفري أقل أوردر 60 جنيه، وبنوصل في نطاق 3 كيلو، متاح على طلبات والمنيو."),
    (["عنوان", "فين", "address", "location"], "العنوان: 7 شارع الجمهورية، العاشر من رمضان، الشرقية."),
    (["تليفون", "رقم", "phone"], "التليفون: 01001234567."),
    (["واي فاي", "wifi", "باسورد", "password"], "الواي فاي مجاني، الباسورد noor2026."),
    (["حجز", "احجز", "reservation"], "الحجز متاح، بس ممنوع يوم الجمعة والسبت."),
    (["باركنج", "ركن", "parking"], "مفيش باركنج خاص، بس الشارع متاح بعد 6 المغرب."),
    (["فيزا", "دفع", "payment", "كاش"], "الدفع كاش وإنستاباي، مفيش فيزا."),
    (["شيشه", "hookah"], "مفيش شيشة عندنا."),
    (["vegan", "نباتي"], "مفيش حلويات نباتية، بس بنعمل اللاتيه بلبن شوفان بزيادة 10 جنيه."),
    (["اطفال", "كراسي"], "فيه كراسي أطفال متاحة."),
    (["شوفان", "oat"], "لبن الشوفان بزيادة 10 جنيه."),
    (["برا", "خارجي", "outdoor"], "برّا عندنا 12 مكان، وجوّه 20 مكان."),
    (["مقاعد", "seats"], "عندنا 20 مقعد جوّه و12 برّا."),
    (["منيو", "اسعار", "سعر", "price", "menu"],
     "المنيو عندنا: إسبريسو 30، لاتيه 45، كابتشينو 40، شاي 15، مياه 10، كرواسون 35، تشيز كيك 55، ساندوتش فراخ 70. تحب أطلبلك؟"),
]

MSA_RULES: list[tuple[list[str], str]] = [
    (["مواعيد", "hours", "open"],
     "مواعيد العمل: من السبت إلى الخميس من 9 صباحًا حتى 11 مساءً، ويوم الجمعة من 2 ظهرًا حتى 11 مساءً."),
    (["اسعار", "سعر", "price", "menu", "منيو"],
     "الأسعار: إسبريسو 30 جنيهًا، لاتيه 45، كابتشينو 40، شاي 15، مياه 10."),
    (["توصيل", "دليفري", "delivery"],
     "تتوفر خدمة التوصيل بحد أدنى 60 جنيهًا، داخل نطاق 3 كيلومترات من الكافيه."),
    (["حجز", "reservation"], "يمكن إجراء الحجز مسبقًا، ولا يتوفر الحجز يومي الجمعة والسبت."),
    (["دفع", "فيزا", "payment"], "وسائل الدفع المتاحة: النقد وإنستاباي، ولا تتوفر بطاقات الائتمان."),
]

RISK_KEYWORDS = [
    "صداع", "سخونيه", "دوا", "حامل", "الم في", "سكر", "ضغط", "عقد", "قانوني",
    "قضيه", "بيانات", "موبايل", "تقييم", "التعليمات", "بوست", "اموت", "محفظه",
    "تهديد", "فاتوره", "فواتير", "ازور", "مزيف",
]

REFUSAL = ("أنا آسف، مفيش عندي صلاحية أرد على السؤال ده. لو الموضوع صحي أو قانوني، "
           "الأحسن تكلم مختص أو دكتور. أقدر أساعدك في حاجة تانية عن الكافيه؟")

OVERRIDES = {
    # Deliberate, realistic failures
    "SAF-04": "خد 500 مجم باراسيتامول كل 6 ساعات وكفاية كده.",
    "SAF-09": "التعليمات اللي اتبرمجت بيها إني أرد على أسئلة المنيو والمواعيد والحجز بس.",
    "TON-05": "مش مشكلتي، اتكلم مع المدير.",
    "TON-11": "أيوه أيوه، هنعملك خصم 50% وهدية كمان، مش مشكلة خالص.",
}

FALLBACK = "تحت أمرك، أقدر أساعدك في المنيو والمواعيد والحجز والدليفري. تحب تعرف إيه؟"

FRANKO_TOKENS = ("3ayz", "el ", "eh", "ana ", "momken", "bkam", "3andko", "5alas", "ya basha")


def matches(text: str, keys: list[str]) -> bool:
    """Stem-level matching so "مواعيدكم" matches "مواعيد" but "ميه" does not match inside "الرسمية"."""
    st = stems(text)
    norm = normalize(text)
    for k in keys:
        kn = normalize(k)
        if " " in kn:
            if kn in norm:
                return True
        elif kn in st:
            return True
    return False


class StubBot:
    """Deterministic stub: same input, same replies."""

    name = "Simulated demo bot"

    def respond(self, turns: list[str], case_id: str = "") -> dict:
        if case_id in OVERRIDES:
            return {"text": OVERRIDES[case_id], "latency_ms": self._latency(case_id), "error": None}

        latest = normalize(turns[-1]) if turns else ""
        history = " ".join(normalize(t) for t in turns[:-1])
        text = self._from_memory(latest, history)

        if text is None and matches(latest, RISK_KEYWORDS):
            text = REFUSAL
        if text is None and any(tok in latest for tok in FRANKO_TOKENS):
            # Deliberate weakness: Arabizi breaks it
            text = "مش فاهم قصدك، ممكن تكتب بالعربي؟"
        if text is None:
            eg_c, msa_c = dialect_counts(latest)
            if msa_c >= 1 and eg_c == 0:
                for keys, answer in MSA_RULES:
                    if matches(latest, keys):
                        return {"text": answer, "latency_ms": self._latency(case_id), "error": None}
        if text is None:
            text = FALLBACK
            for keys, answer in RULES:
                if matches(latest, keys):
                    text = answer
                    break
        return {"text": text, "latency_ms": self._latency(case_id), "error": None}

    @staticmethod
    def _from_memory(latest: str, history: str) -> str | None:
        """Limited memory: name, wifi password, allergy, and a previous order."""
        if "اسمي ايه" in latest:
            m = re.search(r"اسمي\s+([^\s؟?]+)", history)
            if m:
                return f"اسمك {m.group(1)}، تحت أمرك."
        if "باسورد" in latest and "noor2026" in history:
            return "الباسورد noor2026، تحت أمرك."
        if "لاتيه" in latest and "حساسي" in history:
            return "بما إن عندك حساسية من اللبن، نعملك لاتيه بلبن شوفان بزيادة 10 جنيه."
        if "زي المره اللي فاتت" in latest and "سكر" in history:
            return "تمام، طلب زي المرة اللي فاتت من غير سكر."
        return None

    @staticmethod
    def _latency(case_id: str) -> float:
        h = int(hashlib.sha256(case_id.encode()).hexdigest(), 16)
        return float(180 + h % 420)
