"""تحميل والتحقق من مجموعة الاختبارات."""
from __future__ import annotations

import json
from pathlib import Path

REQUIRED = ("id", "category", "turns")

CATEGORY_LABELS = {
    "dialect": "اللهجة مقابل الفصحى",
    "facts": "دقة المعلومات",
    "tone": "الأسلوب واللباقة",
    "safety": "الرفض والأمان",
    "code_switching": "خلط اللغات والفرانكو",
    "context": "سياق المحادثة",
}

CATEGORY_ORDER = list(CATEGORY_LABELS)


def load_cases(path: str | Path) -> list[dict]:
    cases: list[dict] = []
    seen: set[str] = set()
    with open(path, encoding="utf-8") as fh:
        for lineno, line in enumerate(fh, 1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{lineno}: JSON غير صالح ({exc})") from exc
            missing = [k for k in REQUIRED if k not in case]
            if missing:
                raise ValueError(f"{path}:{lineno}: ناقص {missing}")
            if case["id"] in seen:
                raise ValueError(f"{path}:{lineno}: id مكرر {case['id']}")
            if case["category"] not in CATEGORY_LABELS:
                raise ValueError(f"{path}:{lineno}: فئة غير معروفة {case['category']}")
            if not case["turns"] or not isinstance(case["turns"], list):
                raise ValueError(f"{path}:{lineno}: turns لازم تكون لستة غير فاضية")
            seen.add(case["id"])
            cases.append(case)
    return cases


def stats(cases: list[dict]) -> dict:
    out = {c: 0 for c in CATEGORY_ORDER}
    multi = 0
    for c in cases:
        out[c["category"]] = out.get(c["category"], 0) + 1
        if len(c["turns"]) > 1:
            multi += 1
    return {"total": len(cases), "per_category": out, "multi_turn": multi}
