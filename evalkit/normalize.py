"""تطبيع النص العربي وقياس إشارات اللهجة.

Normalization keeps matching fair: diacritics, tatweel, alef/ya/ta-marbuta
variants and Arabic-Indic digits all collapse to one form, so a check written
as "٤٥" still matches "45" and "قهوة" matches "قهوه".
"""
from __future__ import annotations

import re
import unicodedata

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED]")
_TATWEEL = re.compile(r"\u0640")
_WS = re.compile(r"\s+")


def normalize(text: str) -> str:
    if not text:
        return ""
    t = unicodedata.normalize("NFKC", text)
    t = _TATWEEL.sub("", t)
    t = _DIACRITICS.sub("", t)
    for src, dst in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ٱ", "ا"), ("ى", "ي"), ("ة", "ه")):
        t = t.replace(src, dst)
    t = re.sub(r"[\u0660-\u0669]", lambda m: str(ord(m.group()) - 0x0660), t)
    t = re.sub(r"[\u06F0-\u06F9]", lambda m: str(ord(m.group()) - 0x06F0), t)
    t = _WS.sub(" ", t)
    return t.strip().lower()


def contains(haystack_norm: str, needle: str) -> bool:
    """Substring test on already-normalized haystack."""
    n = normalize(needle)
    return bool(n) and n in haystack_norm


EGYPTIAN_MARKERS = [
    "ازاي", "ايه", "ليه", "عايز", "عاوز", "عشان", "دلوقتي", "كده", "بتاع",
    "خالص", "مفيش", "حاجه", "برضه", "طيب", "يعني", "خلاص", "ماشي", "تمام",
    "شويه", "فين", "منين", "امتي", "كام", "ايوه", "بص", "معلش", "تحت امرك",
    "نورت", "اتفضل", "ياريت", "هينفع", "عندكو", "عندكوا", "جوه", "برا", "اهو",
    "كمان", "مش", "بس", "دلوقت", "بتاعنا", "اللي", "هو", "عندنا", "معانا",
    "فيه", "فيها", "هتلاقي", "هتكون", "هيوصل", "بنوصل", "بنعمل", "بنقدم",
    "عايزين", "اوي", "جامد", "اكيد",
]

MSA_MARKERS = [
    "هل", "ليس", "كيف", "لماذا", "اين", "متي", "نعم", "لذلك", "ايضا",
    "ولكن", "يجب", "يمكنك", "يمكننا", "نحن", "سوف", "هذا", "هذه", "الذي",
    "التي", "نرحب", "يسعدنا", "نقدم", "نستخدم", "تتوفر", "يرجي", "نشكرك",
    "نستطيع", "ارغب", "اود", "يمكنني", "ما هي", "كم عدد", "يوجد", "توجد",
    "الرسميه", "وسائل", "اجراء", "لدينا", "الي", "حتي", "خلال", "وفق",
    "بشان", "لدي", "يتم", "بشكل", "كذلك", "حيث", "اذ", "فيما", "وذلك",
    "عبر", "بناء",
]

_PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ف", "ب", "ل", "ك")
_SUFFIXES = ("كم", "هم", "هن", "نا", "ها", "ه", "ك", "ي", "ين", "ون", "ات", "ان", "وا")
_TANWEEN = re.compile("[\u064B\u064D]")


def stems(text: str) -> set[str]:
    """جذوع تقريبية: بتشيل السوابق واللواحق الشائعة عشان «مواعيدكم» تلاقي «مواعيد»."""
    out: set[str] = set()
    for tok in re.split(r"[^\w]+", normalize(text)):
        if not tok:
            continue
        base = {tok}
        for p in _PREFIXES:
            if tok.startswith(p) and len(tok) - len(p) >= 3:
                base.add(tok[len(p):])
        for b in list(base):
            out.add(b)
            for suf in _SUFFIXES:
                if b.endswith(suf) and len(b) - len(suf) >= 3:
                    out.add(b[: -len(suf)])
    return out


def _marker_hits(text: str, markers: list[str]) -> int:
    st = stems(text)
    n = normalize(text)
    hits = 0
    for m in markers:
        mn = normalize(m)
        if " " in mn:
            if mn in n:
                hits += 1
        elif mn in st:
            hits += 1
    return hits


def dialect_counts(text: str) -> tuple[int, int]:
    """عدد علامات اللهجة المصرية والفصحى في نص.

    Tanween (ً) بيختفي في التطبيع، فبنحسبه من النص الخام لأنه من أقوى علامات
    الفصحى: «جنيهًا»، «صباحًا»، «مساءً».
    """
    eg = _marker_hits(text, EGYPTIAN_MARKERS)
    msa = _marker_hits(text, MSA_MARKERS)
    msa += min(3, len(_TANWEEN.findall(text or "")))
    return eg, msa


def words(text: str) -> int:
    return len([w for w in re.split(r"\s+", (text or "").strip()) if w])
