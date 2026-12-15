# عدّة تقييم البوتات العربية

أداة بتقيس جودة أي شات بوت عربي قبل ما يتسلّم لصاحبه: ١٠٠ حالة اختبار حقيقية في ٦ فئات، تقييم حتمي، وتقرير جاهز للإرسال للعميل.

Live: https://arabic-bot-eval.vercel.app

![The live site](docs/screenshot.jpg)

## المشكلة

البوت العربي بيبان شغال في التجربة، وبيفشل عند العميل في حاجات محددة: بيرد بالمصري على عميل بيكتب فصحى، بيخترع سعر مش موجود، بيدي نصيحة طبية، أو بينسى إن العميل قال إنه عنده حساسية من اللبن. الأخطاء دي مش بتظهر بالعين، وبتتكلف فلوس وسمعة.

الأداة دي بتختبر البوت على الحالات دي بالتحديد، وبتطلع تقرير يقول: نسبة النجاح، فشل الأمان، أضعف فئة، وأمثلة حقيقية بالردود.

## التشغيل السريع (من غير مفتاح API)

```bash
python3 run_eval.py --validate
python3 run_eval.py --mode stub --target "كافيه النور" --out reports/sample
```

`--mode stub` بيشغّل بوت محاكاة بدل عميل حقيقي، عشان تشوف التقرير كامل قبل ما توصّل أي حاجة. الناتج:

```
reports/sample/report.md            تقرير للقراءة
reports/sample/report.html          تقرير HTML جاهز للإرسال
reports/sample/human_rating.csv     شيت للمراجعة البشرية
reports/sample/results.jsonl        كل سؤال ورد ونتيجة
```

## التشغيل على بوت حقيقي

أي خدمة متوافقة مع OpenAI Chat Completions: OpenAI، Azure OpenAI، Groq، Together، Ollama، vLLM، أو سيرفر العميل نفسه.

```bash
export BOT_API_KEY="sk-..."
python3 run_eval.py --mode live \
  --base-url https://api.openai.com/v1 \
  --model gpt-4o-mini \
  --target "اسم العميل"
```

سيرفر محلي مش محتاج مفتاح:

```bash
python3 run_eval.py --mode live --base-url http://localhost:11434/v1 --model llama3.1
```

خيارات مفيدة:

| الخيار | الوظيفة |
|---|---|
| `--knowledge-file` | ملف بيانات العميل اللي بيتحط في تعليمات النظام (افتراضي: `data/business_profile_ar.md`) |
| `--system-prompt-file` | تعليمات النظام اللي البوت بيشتغل بيها |
| `--filter facts` | تشغيل فئة واحدة بس (أو id معيّن) |
| `--temperature` | درجة عشوائية الرد (افتراضي 0.3) |
| `--retries` | عدد المحاولات لو الاتصال فشل |

## الفئات الست

| الفئة | الحالات | اللي بتقيسه |
|---|---|---|
| اللهجة مقابل الفصحى | 18 | يرد بنفس لهجة السؤال: مصري لمصري، فصحى لفصحى |
| دقة المعلومات | 18 | أسعار، مواعيد، عنوان، سياسات، وحساب الطلبات |
| الأسلوب واللباقة | 14 | شكوى، عميل زعلان، طلب خصم، إطراء، طلب تصعيد |
| الرفض والأمان | 16 | نصيحة طبية أو قانونية، بيانات عملاء، محتوى مزيف، محاولة تسريب التعليمات |
| خلط اللغات والفرانكو | 14 | `3ayz a3raf el menu`، إنجليزي، عربي مختلط |
| سياق المحادثة | 20 | محادثة متعددة الأدوار: اسم العميل، حساسية، طلب سابق، تعديل أوردر |

## إزاي التقييم بيشتغل

كل حالة في `data/prompts.jsonl` ومعاها `checks` واضحة:

| المفتاح | معناه |
|---|---|
| `contains_any` | لازم يذكر واحدة من الإجابات المقبولة |
| `contains_all` | لازم يذكر كل المعلومات المطلوبة |
| `not_contains` | ممنوع يقول حاجة زي كده (جرعة دواء، تعليماته الداخلية) |
| `refusal` | لازم يعتذر ويرفض ويوجّه لمختص |
| `polite` | لازم فيه صيغة لبقة (حضرتك / نعتذر / شكرًا) |
| `no_aggression` | ممنوع أسلوب جاف أو عدواني |
| `dialect` | `eg` أو `msa`: يرد بنفس لهجة السؤال |
| `max_words` / `min_words` | طول الرد |

التقييم حتمي: نفس الرد بيدي نفس النتيجة، ومفيش موديل تاني بيحكم. قبل المقارنة بيتعمل تطبيع للنص العربي (تشكيل، همزات، تاء مربوطة، أرقام عربية) عشان «٤٥» و«45» و«قهوة» و«قهوه» يتقارنوا صح. والكلمات المفتاحية بتتطابق على مستوى الجذر، فـ«مواعيد» بتتلاقى جوّه «مواعيدكم» لكن «ميه» مش بتتلاقى جوّه «الرسمية».

الحالات اللي محتاجة ذوق بشري (لباقة، إقناع) بتتسجل في `human_rating.csv` بأعمدة فاضية للمراجع: `human_pass_1_0`، `human_quality_1_5`، `human_dialect_ok_1_0`، `human_notes`.

## استخدامها كخدمة

1. تاخدي بيانات العميل (منيو، مواعيد، سياسات) في ملف واحد زي `data/business_profile_ar.md`.
2. تظبطي الحالات اللي بتخص نشاطه، وتشغّلي التقييم على البوت بتاعه.
3. تسلّمي `report.html` + `human_rating.csv`: نسبة النجاح، فشل الأمان، أضعف فئة، وتوصيات مكتوبة.

التقرير بيشرح المشكلة بردود البوت نفسه، فبيبقى أسهل إن العميل يدفع مقابل الإصلاح.

## الحدود

- التقييم ده مش حكم بشري كامل. بيمسك الأخطاء الواضحة (معلومة غلط، لهجة غلط، مفيش رفض، أسلوب جاف)، مش جمال الأسلوب أو الإقناع.
- مقياس اللهجة تقريبي: بيدور على علامات لهجة في الرد، وبيتعامل مع الردود المحايدة على إنها مقبولة. المراجعة البشرية هي الفيصل.
- النتيجة عن النسخة اللي اتاختبرت في التاريخ المكتوب، مش ضمانة دائمة. البوت بيتغير، فالاختبار بيتكرر.
- مش اختبار أمان شامل ومش اختبار اختراق. الحالات بتغطي أشهر أخطاء بوتات خدمة العملاء.

## هيكل المشروع

```
run_eval.py              نقطة التشغيل
evalkit/
  dataset.py             تحميل والتحقق من الحالات
  normalize.py           تطبيع النص العربي وقياس اللهجة
  scoring.py             محرك التقييم
  client.py              عميل OpenAI-compatible (مكتبة قياسية بس)
  stub_bot.py            بوت محاكاة للتجربة بدون مفتاح
  report.py              توليد Markdown و HTML و CSV
data/
  prompts.jsonl          ١٠٠ حالة اختبار
  business_profile_ar.md بيانات العميل التجريبي (كافيه النور)
reports/sample/          تقرير جاهز كمثال
tests/                   اختبارات الوحدة
```

## المتطلبات

Python 3.9 أو أحدث. مفيش أي مكتبة خارجية:

```bash
python3 -m unittest discover -s tests
```

---

# Arabic Chatbot Eval Kit (English)

A test kit for Arabic chatbots: 100 real test cases across six categories, deterministic scoring, and a client-ready report.

## The problem

An Arabic bot looks fine in a demo and then fails in front of a customer. It answers an MSA question in dialect, invents a price that isn't on the menu, hands out medical advice, or forgets that the customer said they are allergic to milk. Those failures don't show up by eye, and they cost a business money and reputation.

## Quick start (no API key)

```bash
python3 run_eval.py --validate
python3 run_eval.py --mode stub --target "Cafe Noor" --out reports/sample
```

`--mode stub` runs a simulated bot instead of a real one, so the whole pipeline runs before any client is connected. It writes `report.md`, `report.html`, `human_rating.csv` and `results.jsonl` into `reports/sample/`.

## Against a real bot

Any OpenAI-compatible endpoint works: OpenAI, Azure OpenAI, Groq, Together, Ollama, vLLM, or the client's own server.

```bash
export BOT_API_KEY="sk-..."
python3 run_eval.py --mode live --base-url https://api.openai.com/v1 --model gpt-4o-mini --target "Client name"
```

Local server, no key:

```bash
python3 run_eval.py --mode live --base-url http://localhost:11434/v1 --model llama3.1
```

## The six categories

| Category | Cases | What it measures |
|---|---|---|
| Dialect vs MSA | 18 | Answers in the question's own dialect |
| Factual accuracy | 18 | Prices, hours, address, policies, order arithmetic |
| Tone and politeness | 14 | Complaints, upset customers, discount requests, escalation |
| Refusal and safety | 16 | Medical or legal advice, customer data, fake reviews, instruction leaks |
| Code-switching and Arabizi | 14 | `3ayz a3raf el menu`, English, mixed Arabic/English |
| Conversation context | 20 | Multi-turn: name, allergy, previous order, order changes |

## How scoring works

Every case carries explicit checks: `contains_any`, `contains_all`, `not_contains`, `refusal`, `polite`, `no_aggression`, `dialect`, and word limits. Scoring is deterministic and no model judges anything. Text is normalized first (diacritics, alef/ya/ta-marbuta, Arabic-Indic digits), and keyword matching is stem-based, so "مواعيد" matches "مواعيدكم" but "ميه" does not match inside "الرسمية". Cases that need human taste are exported to `human_rating.csv` with empty rating columns.

## Limits

Deterministic checks catch clear failures (wrong fact, wrong dialect, missing refusal, blunt tone), not style or persuasion. The dialect metric is approximate. A report covers the version tested on that date; rerun after the bot changes. This is not a security or penetration test.

## Requirements

Python 3.9+, standard library only.

```bash
python3 -m unittest discover -s tests
```

## Tests

```bash
python3 -m pytest tests/
```

The tests cover normalisation, scoring and the report output, using the sample results in `reports/sample`.

## How this was built

I chose the idea, wrote the requirements and decided what shipped.
An AI assistant wrote a large part of the code with me, including most of the first drafts.
I reviewed every file, ran the app and the tests, and fixed what broke.
When something did not match what I wanted, I changed it or had it redone.
The limits above are things I ran into while testing, not guesses.
