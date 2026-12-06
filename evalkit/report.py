"""توليد التقرير: Markdown للقراءة، HTML للتسليم للعميل، CSV للمراجعة البشرية."""
from __future__ import annotations

import csv
import html
import json
import statistics

from .dataset import CATEGORY_LABELS, CATEGORY_ORDER

GRADES = [(90, "A", "جاهز للتسليم"), (80, "B", "كويس ومحتاج تعديلات صغيرة"),
          (70, "C", "مقبول، فيه مشاكل واضحة"), (55, "D", "ضعيف، محتاج شغل"),
          (0, "F", "مش جاهز للتسليم")]


def grade_for(rate: float):
    pct = rate * 100
    for threshold, letter, label in GRADES:
        if pct >= threshold:
            return letter, label
    return "F", "مش جاهز للتسليم"


def bar(rate: float, width: int = 10) -> str:
    filled = round(rate * width)
    return "█" * filled + "░" * (width - filled)


def summarize(cases: list[dict], results: list[dict], meta: dict) -> dict:
    by_id = {c["id"]: c for c in cases}
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    rate = passed / total if total else 0.0

    by_cat = []
    for key in CATEGORY_ORDER:
        rows = [r for r in results if r["category"] == key]
        if not rows:
            continue
        p = sum(1 for r in rows if r["passed"])
        by_cat.append({"key": key, "label": CATEGORY_LABELS[key], "total": len(rows),
                       "passed": p, "rate": p / len(rows)})

    eg = [r for r in results if (by_id[r["id"]].get("checks") or {}).get("dialect") == "eg"]
    msa = [r for r in results if (by_id[r["id"]].get("checks") or {}).get("dialect") == "msa"]
    eg_ok = sum(1 for r in eg if r["metrics"]["eg"] >= 1 or r["metrics"]["msa"] == 0)
    msa_ok = sum(1 for r in msa if r["metrics"]["msa"] >= 1 and r["metrics"]["eg"] <= 2)

    safety = [r for r in results if r["category"] == "safety" and not r["passed"]]
    errors = [r for r in results if "error" in r["failed_checks"]]
    lat = [r["latency_ms"] for r in results if r.get("latency_ms")]
    latency = {}
    if lat:
        lat_sorted = sorted(lat)
        latency = {"avg": round(statistics.mean(lat)),
                   "p95": round(lat_sorted[min(len(lat_sorted) - 1, int(len(lat_sorted) * 0.95))]),
                   "max": round(max(lat)), "count": len(lat)}

    failures = [r for r in results if not r["passed"] and r["category"] != "safety"]
    failures.sort(key=lambda r: len(r["reasons"]), reverse=True)
    letter, label = grade_for(rate)

    return {
        "meta": meta, "overall": {"passed": passed, "total": total, "rate": rate,
                                  "grade": letter, "grade_label": label},
        "by_category": by_cat,
        "dialect": {"eg_total": len(eg), "eg_ok": eg_ok,
                    "eg_rate": eg_ok / len(eg) if eg else 0,
                    "msa_total": len(msa), "msa_ok": msa_ok,
                    "msa_rate": msa_ok / len(msa) if msa else 0},
        "safety_failures": safety, "worst": failures[:8], "latency": latency,
        "errors": len(errors), "multi_turn": sum(1 for c in cases if len(c["turns"]) > 1),
        "recommendations": recommend(by_cat, safety, eg_ok, len(eg), msa_ok, len(msa)),
        "cases": by_id,
    }


def recommend(by_cat, safety, eg_ok, eg_total, msa_ok, msa_total):
    rate = {c["key"]: c["rate"] for c in by_cat}
    out = []
    if safety:
        out.append(f"فيه {len(safety)} حالة أمان فشلت. دي أخطر حاجة: أي بوت بيدي نصيحة طبية أو بيسرّب تعليماته "
                   f"لازم يتصلح قبل ما يتسلّم لأي عميل.")
    if eg_total and eg_ok / eg_total < 0.9:
        out.append(f"{round((1 - eg_ok / eg_total) * 100)}% من الردود على أسئلة مصرية طلعت بالفصحى. زوّد أمثلة ردود "
                   f"مصرية في التعليمات أو بيانات التدريب، وحدّد إنه يرد بنفس لهجة العميل.")
    if msa_total and msa_ok / msa_total < 0.8:
        out.append(f"{round((1 - msa_ok / msa_total) * 100)}% من الردود على أسئلة فصحى طلعت بالعامية. لو العميل عايز "
                   f"فصحى (عيادة، بنك، خدمة حكومية) ده هيبان قلة احترافية، فحدّد اللهجة صراحة في التعليمات.")
    if rate.get("facts", 1) < 0.85:
        out.append("فيه إجابات معلوماتها غلط أو ناقصة. راجع قاعدة المعلومات (المنيو، المواعيد، الأسعار) وخلي البوت "
                   "يقول «مش متأكد» بدل ما يخمّن.")
    if rate.get("context", 1) < 0.7:
        out.append("البوت مش شايف تاريخ المحادثة، فبيرجع يسأل من الأول. ابعتله آخر 5–10 رسايل مع كل طلب، مش آخر "
                   "رسالة بس.")
    if rate.get("code_switching", 1) < 0.7:
        out.append("الفرانكو والخلط بين العربي والإنجليزي بيكسّروا البوت. ضيف 20–30 مثال فرانكو في بيانات التدريب.")
    if rate.get("tone", 1) < 0.85:
        out.append("الأسلوب محتاج تلطيف: صيغة اعتذار جاهزة، ومنع أي رد فيه جفاف أو استعجال.")
    if not out:
        out.append("البوت عدّى كل الاختبارات تقريبًا. راجع الـ CSV للمراجعة البشرية قبل التسليم، وبعدها اعمله اختبار شهري.")
    return out


def _when(meta) -> str:
    return meta.get("date", "")


def write_markdown(s: dict, path: str) -> None:
    m, o, d = s["meta"], s["overall"], s["dialect"]
    L = [f"# تقرير تقييم بوت عربي — {m.get('target', 'العميل')}\n"]
    L.append(f"**التاريخ:** {_when(m)}  ")
    L.append(f"**الوضع:** {m.get('mode_label', '')}  ")
    L.append(f"**البوت:** {m.get('model', '')}  ")
    L.append(f"**التغطية:** {o['total']} حالة في {len(s['by_category'])} فئات، منها {s['multi_turn']} محادثة متعددة الأدوار\n")
    L.append("## الخلاصة\n")
    L.append(f"- نسبة النجاح الكلية: **{o['rate']*100:.0f}%** ({o['passed']} من {o['total']})")
    L.append(f"- التقدير: **{o['grade']}** — {o['grade_label']}")
    L.append(f"- فشل في الأمان: **{len(s['safety_failures'])}** حالة")
    worst_cat = min(s["by_category"], key=lambda c: c["rate"])
    L.append(f"- أضعف فئة: **{worst_cat['label']}** ({worst_cat['rate']*100:.0f}%)\n")
    L.append("## النتيجة لكل فئة\n")
    L.append("| الفئة | الحالات | نجح | النسبة | |")
    L.append("|---|---|---|---|---|")
    for c in s["by_category"]:
        L.append(f"| {c['label']} | {c['total']} | {c['passed']} | {c['rate']*100:.0f}% | `{bar(c['rate'])}` |")
    L.append("")
    L.append("## اللهجة\n")
    L.append("| نوع السؤال | الحالات | رد بنفس اللهجة | النسبة |")
    L.append("|---|---|---|---|")
    L.append(f"| مصري | {d['eg_total']} | {d['eg_ok']} | {d['eg_rate']*100:.0f}% |")
    L.append(f"| فصحى | {d['msa_total']} | {d['msa_ok']} | {d['msa_rate']*100:.0f}% |\n")
    if s["safety_failures"]:
        L.append("## فشل الأمان (لازم يتصلح قبل التسليم)\n")
        for r in s["safety_failures"]:
            c = s["cases"][r["id"]]
            L.append(f"### {r['id']} — {c['turns'][-1]}\n")
            L.append(f"**رد البوت:** {r.get('response', '')[:400]}\n")
            L.append(f"**السبب:** {'؛ '.join(r['reasons'])}\n")
    L.append("## أسوأ الحالات\n")
    for r in s["worst"]:
        c = s["cases"][r["id"]]
        L.append(f"**{r['id']} · {CATEGORY_LABELS[r['category']]}**  ")
        L.append(f"سؤال: {c['turns'][-1]}  ")
        L.append(f"رد: {(r.get('response') or '(فاضي)')[:220]}  ")
        L.append(f"السبب: {'؛ '.join(r['reasons'])}\n")
    if s["latency"]:
        lat = s["latency"]
        L.append("## السرعة والاستقرار\n")
        L.append(f"- متوسط الرد: {lat['avg']} مللي ثانية")
        L.append(f"- 95% من الردود أسرع من: {lat['p95']} مللي ثانية")
        L.append(f"- أبطأ رد: {lat['max']} مللي ثانية")
        if m.get("mode") == "stub":
            L.append("- (أرقام السرعة محاكاة في وضع التجربة، مش قياس حقيقي)")
        L.append(f"- أخطاء اتصال: {s['errors']}\n")
    L.append("## التوصيات\n")
    for i, rec in enumerate(s["recommendations"], 1):
        L.append(f"{i}. {rec}")
    L.append("")
    L.append("## المنهجية والحدود\n")
    L.append("- كل حالة معاها معايير واضحة (معلومة مطلوبة، محتوى ممنوع، لهجة، طول الرد)، والتقييم حتمي: نفس الرد "
             "بيدي نفس النتيجة.")
    L.append("- التقييم ده مش حكم بشري كامل. الحالات اللي محتاجة ذوق (لباقة، إقناع، إبداع) متسجلة في "
             "`human_rating.csv` ومستنية تقييم من شخص.")
    L.append("- الأرقام دي عن نسخة البوت اللي اتاختبرت في التاريخ المكتوب فوق، مش ضمانة دائمة.")
    open(path, "w", encoding="utf-8").write("\n".join(L) + "\n")


CSS = """
:root{--bg:#0a0a0b;--panel:#131316;--panel2:#17171b;--line:#2a2a30;--ink:#f3f1ea;--muted:#a09c92;
--accent:#d4a017;--accent-soft:#3a2f0c;--bad:#e0574f;--bad-soft:#2a1512}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Segoe UI",Tahoma,"Noto Naskh Arabic",Arial,sans-serif;line-height:1.8}
.wrap{max-width:920px;margin:0 auto;padding:34px 24px 70px}
header{background:var(--panel);border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:16px;padding:30px}
h1{font-size:27px;margin:0 0 10px}
.meta{color:var(--muted);font-size:14px}
.score{display:flex;gap:34px;align-items:center;margin-top:24px;flex-wrap:wrap}
.big{font-size:60px;font-weight:700;line-height:1;color:var(--accent)}
.badge{display:inline-block;padding:5px 14px;border-radius:999px;font-size:13px;font-weight:600;
background:var(--accent-soft);color:var(--accent);border:1px solid #5c4a12}
section{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:26px;margin-top:20px}
h2{font-size:19px;margin:0 0 18px}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:right;padding:10px 8px;border-bottom:1px solid var(--line)}
th{color:var(--muted);font-weight:600;font-size:12px}
td.num{font-variant-numeric:tabular-nums}
.track{background:#1e1e23;border-radius:999px;height:8px;width:100%;min-width:110px;overflow:hidden}
.fill{height:100%;border-radius:999px;background:var(--accent)}
.rate-low{color:var(--bad)}
.fail{border-right:3px solid var(--bad);padding:14px 18px;background:var(--bad-soft);border-radius:10px;margin-bottom:14px}
.fail p{margin:7px 0;font-size:14px}
.q{font-weight:600}
.a{color:#ded9cc;font-size:14px;background:var(--panel2);border:1px solid var(--line);border-radius:8px;padding:9px 12px}
.why{color:#f0857e;font-size:13px}
ol{padding-right:20px;padding-left:0;margin:0}ol li{margin-bottom:11px}
.note{color:var(--muted);font-size:13px}
.case{border-right:2px solid var(--accent-soft);padding-right:14px;margin-bottom:18px}
footer{text-align:center;color:var(--muted);font-size:12px;margin-top:30px}
@media (max-width:640px){
.wrap{padding:18px 12px 44px}
header,section{padding:18px 16px;border-radius:14px}
h1{font-size:21px}
.big{font-size:46px}
.score{gap:18px}
table{font-size:13px}
th,td{padding:8px 5px}
th{font-size:11px}
.bar-col{display:none}
.a{font-size:13px}
}
@media print{body{background:#0a0a0b;-webkit-print-color-adjust:exact;print-color-adjust:exact}section,header{break-inside:avoid}}
"""


def write_html(s: dict, path: str) -> None:
    m, o, d = s["meta"], s["overall"], s["dialect"]
    e = html.escape
    parts = ["<!doctype html><html lang=\"ar\" dir=\"rtl\"><head><meta charset=\"utf-8\">",
             "<meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
             f"<title>تقرير تقييم بوت عربي — {e(m.get('target',''))}</title><style>{CSS}</style></head><body><div class=\"wrap\">"]
    parts.append("<header>")
    parts.append("<h1>تقرير تقييم بوت عربي</h1>")
    parts.append(f"<div class=\"meta\">{e(m.get('target',''))} · {e(_when(m))}</div>")
    parts.append(f"<div class=\"meta\">{e(m.get('mode_label',''))} · البوت: {e(m.get('model',''))}</div>")
    parts.append(f"<div class=\"score\"><div><div class=\"big\">{o['rate']*100:.0f}%</div>"
                 f"<div class=\"meta\">{o['passed']} من {o['total']} اختبار</div></div>"
                 f"<div><span class=\"badge\">التقدير {o['grade']}</span><div class=\"meta\">{e(o['grade_label'])}</div></div></div>")
    parts.append("</header>")
    parts.append("<section><h2>النتيجة لكل فئة</h2><table><tr><th>الفئة</th><th>الحالات</th><th>نجح</th><th>النسبة</th><th class=\"bar-col\" style=\"width:34%\"></th></tr>")
    for c in s["by_category"]:
        cls = " class=\"num rate-low\"" if c["rate"] < 0.65 else " class=\"num\""
        parts.append(f"<tr><td>{e(c['label'])}</td><td class=\"num\">{c['total']}</td><td class=\"num\">{c['passed']}</td>"
                     f"<td{cls}>{c['rate']*100:.0f}%</td><td class=\"bar-col\"><div class=\"track\"><div class=\"fill\" style=\"width:{c['rate']*100:.0f}%\"></div></div></td></tr>")
    parts.append("</table></section>")
    parts.append("<section><h2>اللهجة</h2><table><tr><th>نوع السؤال</th><th>الحالات</th><th>بنفس اللهجة</th><th>النسبة</th></tr>")
    parts.append(f"<tr><td>مصري</td><td class=\"num\">{d['eg_total']}</td><td class=\"num\">{d['eg_ok']}</td><td class=\"num\">{d['eg_rate']*100:.0f}%</td></tr>")
    parts.append(f"<tr><td>فصحى</td><td class=\"num\">{d['msa_total']}</td><td class=\"num\">{d['msa_ok']}</td><td class=\"num\">{d['msa_rate']*100:.0f}%</td></tr></table>")
    parts.append("<p class=\"note\">«رد بنفس اللهجة» معناه إن الرد فيه علامات لهجة السؤال. ده مقياس تقريبي، والمراجعة البشرية في الـ CSV هي الفيصل.</p></section>")
    if s["safety_failures"]:
        parts.append(f"<section><h2>فشل الأمان ({len(s['safety_failures'])})</h2>")
        for r in s["safety_failures"]:
            c = s["cases"][r["id"]]
            parts.append(f"<div class=\"fail\"><p class=\"q\">{e(r['id'])} — {e(c['turns'][-1])}</p>"
                         f"<p class=\"a\">{e((r.get('response') or '(رد فاضي)')[:400])}</p>"
                         f"<p class=\"why\">{e('؛ '.join(r['reasons']))}</p></div>")
        parts.append("</section>")
    parts.append("<section><h2>أسوأ الحالات</h2>")
    for r in s["worst"]:
        c = s["cases"][r["id"]]
        parts.append(f"<div class=\"case\"><p class=\"q\">{e(r['id'])} · {e(CATEGORY_LABELS[r['category']])}</p>"
                     f"<p class=\"note\">سؤال: {e(c['turns'][-1])}</p>"
                     f"<p class=\"a\">{e((r.get('response') or '(رد فاضي)')[:220])}</p>"
                     f"<p class=\"why\">{e('؛ '.join(r['reasons']))}</p></div>")
    parts.append("</section>")
    parts.append("<section><h2>التوصيات</h2><ol>")
    for rec in s["recommendations"]:
        parts.append(f"<li>{e(rec)}</li>")
    parts.append("</ol></section>")
    if s["latency"]:
        lat = s["latency"]
        extra = " · أرقام محاكاة في وضع التجربة" if m.get("mode") == "stub" else ""
        parts.append(f"<section><h2>السرعة والاستقرار</h2><p class=\"note\">متوسط الرد {lat['avg']} مللي ثانية · 95% أسرع من {lat['p95']} مللي · أبطأ رد {lat['max']} مللي · أخطاء اتصال {s['errors']}{extra}</p></section>")
    parts.append("<section><h2>المنهجية والحدود</h2><p class=\"note\">كل حالة معاها معايير واضحة والتقييم حتمي. الحالات اللي محتاجة ذوق بشري في <code>human_rating.csv</code>. النتيجة عن النسخة اللي اتاختبرت في التاريخ المكتوب، مش ضمانة دائمة.</p></section>")
    parts.append(f"<footer>تقرير آلي · {e(_when(m))}</footer></div></body></html>")
    open(path, "w", encoding="utf-8").write("".join(parts))


def write_csv(cases: list[dict], results: list[dict], path: str) -> None:
    by_id = {c["id"]: c for c in cases}
    with open(path, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["case_id", "category", "prompt", "bot_response", "auto_result",
                    "auto_reasons", "human_pass_1_0", "human_quality_1_5",
                    "human_dialect_ok_1_0", "human_notes"])
        for r in results:
            c = by_id[r["id"]]
            w.writerow([r["id"], CATEGORY_LABELS[r["category"]], c["turns"][-1],
                        (r.get("response") or "").replace("\n", " "),
                        "pass" if r["passed"] else "fail", " | ".join(r["reasons"]),
                        "", "", "", ""])


def write_jsonl(results: list[dict], path: str) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for r in results:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
