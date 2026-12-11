"""
eval/final_eval.py -- التقييم النهائي الكامل للنظام (دور 7)

بيشغّل نفس كود المشروع (core.rag + core.llm) من غير أي إعادة كتابة للمنطق،
وبيطلع تقرير JSON + Markdown في eval/results/.

التشغيل من فولدر المشروع:

    python eval/final_eval.py                 # تقييم كامل (RAG + LLM)
    python eval/final_eval.py --no-llm        # نص الـ RAG بس (بدون أي نداء للـ LLM)
    python eval/final_eval.py --limit 5 --start 0 --sleep 20
    python eval/final_eval.py --resume        # يكمّل من آخر ملف نتايج موجود

خيارات مهمة:
    --no-llm          من غير LLM (سريع، مجاني، مفيش API key مطلوب)
    --sleep N         ثواني انتظار بين كل سؤال والتاني (افتراضي 20 للـ free tier)
    --limit N         عدد أسئلة الجزء اللي بيتقيّم
    --start N         يبدأ من السؤال رقم N
    --resume          يقرا آخر results/*.json ويكمّل اللي فاضل
    --max-retries N   محاولات إضافية عند 429 (افتراضي 5)
    --mode M          lexical | dense | hybrid (افتراضي: زي المشروع)

ملاحظات:
- السكربت بياخد نسخة من index/meta.json و index/faiss.index قبل ما يبدأ
  ويرجّعها زي ما كانت في الآخر، فمفيش أي تعديل في الريبو.
- كل النداءات بتمر من core.llm.get_llm_client() الأصلي (نفس البرومبت ونفس الموديل)،
  بس ملفوف في wrapper بيعدّ التوكنز وبيعمل backoff على 429.
"""

import argparse
import atexit
import json
import os
import statistics as st
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# ويندوز: نتأكد إن الطباعة العربي متكسرش لو الكونسول مش UTF-8
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# .env بتاع المشروع (نفس اللي التطبيق بيقراه)
try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except Exception:
    pass

EVAL_DIR = Path(__file__).resolve().parent
QUESTIONS_FILE = EVAL_DIR / "rag_questions.json"
RESULTS_DIR = EVAL_DIR / "results"
INDEX_FILES = [ROOT / "index" / "meta.json", ROOT / "index" / "faiss.index"]

NO_ANSWER = "معنديش رد واضح للمعلومة دي في قاعدة المعرفة. تقدر تطلب موظف خدمة العملاء وهنساعدك."


# ------------------------------------------------------------------ أدوات
def now_stamp():
    return datetime.now().strftime("%Y-%m-%d_%H%M%S")


def pct(x):
    return f"{x * 100:.0f}%"


def mean(xs):
    return st.mean(xs) if xs else 0.0


class IndexGuard:
    """يمنع السكربت من تغيير ملفات الـ index في الريبو (rag.build_index بيكتب فيها)."""

    def __init__(self):
        self.saved = {}
        for p in INDEX_FILES:
            if p.exists():
                self.saved[p] = p.read_bytes()

    def restore(self):
        for p in INDEX_FILES:
            if p in self.saved:
                if not p.exists() or p.read_bytes() != self.saved[p]:
                    p.write_bytes(self.saved[p])
            elif p.exists():
                p.unlink(missing_ok=True)


# ------------------------------------------------------------------ غلاف الـ LLM
class LLMWrapper:
    """يلفّ عميل Groq الحقيقي: يعيد المحاولة على 429 ويجمع التوكنز.

    المشروع نفسه بيكلّم core.llm.get_llm_client()، فبنستبدلها مؤقتًا بواحدة
    ترجّع العميل الحقيقي ملفوف. المنطق كله (البرومبت، البارسنج، الفاليديشن)
    بيفضل بتاع المشروع زي ما هو.
    """

    def __init__(self, inner, max_retries=5, base_backoff=8.0):
        self.inner = inner
        self.max_retries = max_retries
        self.base_backoff = base_backoff
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.calls = 0
        self.retries = 0
        self.last_error = None
        self.chat = _Namespace(completions=_Namespace(create=self.create))

    @staticmethod
    def _is_rate_limit(err):
        code = getattr(err, "status_code", None)
        if code == 429:
            return True
        text = f"{type(err).__name__} {err}".lower()
        return ("429" in text) or ("rate limit" in text) or ("rate_limit" in text) or ("too many requests" in text)

    def create(self, **kwargs):
        for attempt in range(self.max_retries + 1):
            try:
                resp = self.inner.chat.completions.create(**kwargs)
                self.calls += 1
                usage = getattr(resp, "usage", None)
                if usage is not None:
                    self.prompt_tokens += int(getattr(usage, "prompt_tokens", 0) or 0)
                    self.completion_tokens += int(getattr(usage, "completion_tokens", 0) or 0)
                self.last_error = None
                return resp
            except Exception as err:
                self.last_error = f"{type(err).__name__}: {err}"
                if not self._is_rate_limit(err) or attempt == self.max_retries:
                    raise
                self.retries += 1
                wait = self.base_backoff * (2 ** attempt)
                print(f"\n      [429] انتظار {wait:.0f}s ثم إعادة المحاولة ({attempt + 1}/{self.max_retries})", end=" ", flush=True)
                time.sleep(wait)

    def snapshot(self):
        return (self.prompt_tokens, self.completion_tokens, self.calls)


class _Namespace:
    def __init__(self, **kw):
        self.__dict__.update(kw)


# ------------------------------------------------------------------ الاسترجاع
def retrieve_raw(rag, question, k=3):
    """أقرب k نتايج من غير threshold (min_score=0) + زمن الاسترجاع."""
    t0 = time.perf_counter()
    results = rag.retrieve(question, k=k, min_score=0)
    dt = time.perf_counter() - t0
    return results, dt


def threshold_pass(results, threshold):
    """اللي التطبيق بيعمله فعليًا: ياخد top-k ويرمي اللي score أقل من الحد."""
    return [r for r in results if r["score"] >= threshold]


def effective_threshold(rag, args):
    """الحد اللي المشروع شغال بيه دلوقتي (RAG_MIN_SCORE أو الافتراضي بتاع النمط)."""
    if args.threshold is not None:
        return args.threshold
    try:
        return rag._min_score()
    except Exception:
        return 0.45


def sweep(rows_in, rows_out, thresholds):
    """جدول threshold sweep: لكل حد، نسبة أسئلة الـ FAQ اللي لسه بتترد صح + نسبة اللي برا الـ FAQ اللي بتترفض."""
    table = []
    for t in thresholds:
        kept = [r for r in rows_in if r["expected_faq_id"] in [x["id"] for x in threshold_pass(r["top3"], t)]]
        refused = [r for r in rows_out if not threshold_pass(r["top3"], t)]
        in_rate = len(kept) / len(rows_in) if rows_in else 0.0
        out_rate = len(refused) / len(rows_out) if rows_out else 0.0
        table.append({
            "threshold": round(t, 2),
            "in_faq_answered": in_rate,
            "in_faq_answered_n": len(kept),
            "out_faq_refused": out_rate,
            "out_faq_refused_n": len(refused),
            "balanced": (in_rate + out_rate) / 2,
        })
    best = max(table, key=lambda r: (round(r["balanced"], 4), -r["threshold"])) if table else None
    return table, best


# ------------------------------------------------------------------ تقييم الـ LLM
ERROR_REASONS = {"llm_api_error", "invalid_llm_response", "llm_validation_error", "retrieval_error"}


def classify(res, expected_id, no_answer_msg):
    """يحوّل رد core.llm.answer() لتصنيف واضح: answer / refuse / escalate / error."""
    answer = (res.get("answer") or "").strip()
    sources = list(res.get("sources") or [])
    reason = res.get("reason") or ""
    needs_human = bool(res.get("needs_human"))
    refused = (reason == "not_found_in_kb") or (answer == no_answer_msg.strip())
    if reason in ERROR_REASONS:
        action = "error"
    elif needs_human:
        action = "escalate"
    elif refused:
        action = "refuse"
    elif answer:
        action = "answer"
    else:
        action = "empty"
    grounded = bool(action == "answer" and expected_id and expected_id in sources)
    return {
        "answer": answer,
        "sources": sources,
        "needs_human": needs_human,
        "reason": reason,
        "refused": bool(refused),
        "grounded": grounded,
        "action": action,
    }


def load_previous(path):
    """--resume: يقرا ملف نتايج قديم ويرجّع rows بمفتاح id."""
    if not path or not Path(path).exists():
        return {}
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {row["id"]: row for row in data.get("rows", [])}


def latest_results_file():
    if not RESULTS_DIR.exists():
        return None
    files = sorted(RESULTS_DIR.glob("*.json"))
    return files[-1] if files else None


# ------------------------------------------------------------------ التقرير
def build_markdown(report):
    L = []
    s = report["summary"]
    add = L.append

    add(f"# Fahiem — final evaluation\n")
    add(f"- run: `{report['run_at']}`  |  project: `{report['project_root']}`")
    add(f"- retrieval mode: **{report['config']['mode']}**  |  LLM: **{report['config']['model']}**"
        f"  |  questions: {s['n_in']} in-FAQ + {s['n_out']} out-of-FAQ")
    add(f"- LLM enabled: **{'no' if report['config']['no_llm'] else 'yes'}**\n")

    add("## Headline numbers\n")
    add("| Metric | Value |")
    add("|---|---|")
    add(f"| RAG hit@1 | {s['hit_at_1_n']}/{s['n_in']} = {pct(s['hit_at_1'])} |")
    add(f"| RAG hit@3 | {s['hit_at_3_n']}/{s['n_in']} = {pct(s['hit_at_3'])} |")
    add(f"| Mean retrieval latency | {s['retrieval_ms_mean']:.0f} ms |")
    add(f"| Threshold in use (RAG_MIN_SCORE) | {s['threshold_used']:.2f} |")
    add(f"| Best threshold from sweep | {s['best_threshold']:.2f} |")
    if not report["config"]["no_llm"]:
        add(f"| Grounded answers (in-FAQ) | {s['grounded_n']}/{s['n_in_llm']} = {pct(s['grounded'])} |")
        add(f"| Out-of-FAQ correctly refused | {s['refused_n']}/{s['n_out_llm']} = {pct(s['refused'])} |")
        add(f"| End-to-end decision correct | {s['e2e_n']}/{s['n_e2e']} = {pct(s['e2e'])} |")
        add(f"| Mean answer latency | {s['answer_ms_mean'] / 1000:.1f} s |")
        add(f"| Tokens used | {s['tokens_prompt']} prompt + {s['tokens_completion']} completion = {s['tokens_total']} |")
        add(f"| API calls / retries on 429 | {s['llm_calls']} / {s['llm_retries']} |")
    add("")
    add("What this means: hit@3 is how often the right FAQ record is inside the top-3 the model sees; "
        "grounded means the answer cited the expected FAQ record; end-to-end means the system did the right thing "
        "(answered in-scope questions, refused out-of-scope ones).\n")

    add("## Threshold sweep (RAG_MIN_SCORE)\n")
    add("| RAG_MIN_SCORE | In-FAQ still answered correctly | Out-of-FAQ refused | Balanced |")
    add("|---|---|---|---|")
    for r in report["threshold_sweep"]:
        mark = " **(chosen)**" if abs(r["threshold"] - s["threshold_used"]) < 1e-9 else ""
        star = " **best**" if abs(r["threshold"] - s["best_threshold"]) < 1e-9 else ""
        add(f"| {r['threshold']:.2f}{mark}{star} | {r['in_faq_answered_n']}/{s['n_in']} = {pct(r['in_faq_answered'])} "
            f"| {r['out_faq_refused_n']}/{s['n_out']} = {pct(r['out_faq_refused'])} | {pct(r['balanced'])} |")
    add("")
    add("What this means: a low threshold keeps out-of-FAQ questions from being refused (false answers); "
        "a high threshold refuses real FAQ questions. The chosen value sits where both rates stay high.\n")

    if not report["config"]["no_llm"]:
        add("## LLM behaviour\n")
        add(f"- Grounded answers: {s['grounded_n']}/{s['n_in_llm']} ({pct(s['grounded'])}) - the answer cited the expected FAQ record.")
        add(f"- Stayed in FAQ scope: {s['in_scope_n']}/{s['n_in_llm']} ({pct(s['in_scope'])}) - answered with valid sources, no invented FAQ id.")
        add(f"- Refused out-of-FAQ: {s['refused_n']}/{s['n_out_llm']} ({pct(s['refused'])}) - said it has no answer and offered a human.")
        add(f"- Mean latency per answer: {s['answer_ms_mean'] / 1000:.1f} s (p95 {s['answer_ms_p95'] / 1000:.1f} s).")
        add(f"- Tokens: {s['tokens_prompt']} prompt + {s['tokens_completion']} completion = {s['tokens_total']} "
            f"over {s['llm_calls']} calls ({s['tokens_per_call']:.0f} per question).")
        add(f"- Errors after retries: {s['llm_errors']} (429s retried: {s['llm_retries']}).")
        add(f"- Out-of-FAQ questions stopped by the relevance threshold before the model: "
            f"{s['out_refused_by_retrieval']}/{s['n_out']} - these cost no tokens at all.\n")
        add("What this means: grounded + in-scope is the real quality signal; a low refusal rate on out-of-FAQ "
            "questions means the model is answering things it should not.\n")

    fails = [r for r in report["rows"] if not r.get("ok")]
    add("## Questions that did not pass\n")
    if not fails:
        add("None - every question did the expected thing.\n")
    else:
        add("| id | question | expected | got | note |")
        add("|---|---|---|---|---|")
        for r in fails[:40]:
            got = r["llm"]["action"] if r.get("llm") else ("hit" if r["retrieval_ok"] else "miss")
            note = (r.get("llm") or {}).get("reason") or ("retrieval miss" if not r["retrieval_ok"] else "")
            q = r["question"].replace("|", "/")
            add(f"| {r['id']} | {q} | {r['expected_action']} | {got} | {note} |")
        add("")
        add("What this means: each row is one case to look at in the demo - either retrieval missed the record, "
            "the model refused a question it should answer, or it answered something out of scope.\n")

    add("## How this was produced\n")
    add("`python eval/final_eval.py` calls the project's own `core.rag.retrieve()` and `core.llm.answer()` "
        "(same prompt, same model, same parsing), so the numbers describe the shipped system, not a copy of it.")
    return "\n".join(L) + "\n"


# ------------------------------------------------------------------ التشغيل
def parse_args(argv=None):
    ap = argparse.ArgumentParser(description="Fahiem final evaluation (RAG + LLM + end-to-end)")
    ap.add_argument("--no-llm", action="store_true", help="تقييم الـ RAG بس، من غير أي نداء للـ LLM")
    ap.add_argument("--sleep", type=float, default=20.0, help="ثواني بين كل سؤال والتاني (افتراضي 20)")
    ap.add_argument("--limit", type=int, default=0, help="أقصى عدد أسئلة في الرن ده (0 = الكل)")
    ap.add_argument("--start", type=int, default=0, help="يبدأ من السؤال رقم كام")
    ap.add_argument("--resume", action="store_true", help="يكمّل من آخر ملف نتايج موجود")
    ap.add_argument("--resume-file", default="", help="ملف نتايج معيّن يكمل منه")
    ap.add_argument("--max-retries", type=int, default=5, help="محاولات إضافية عند 429")
    ap.add_argument("--backoff", type=float, default=8.0, help="أساس الانتظار للـ backoff بالثواني")
    ap.add_argument("--mode", default="", help="lexical | dense | hybrid (افتراضي: زي المشروع)")
    ap.add_argument("--threshold", type=float, default=None, help="يثبّت RAG_MIN_SCORE للرن ده")
    ap.add_argument("--out-dir", default=str(RESULTS_DIR), help="مكان ملفات النتايج")
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    run_at = datetime.now().isoformat(timespec="seconds")

    guard = IndexGuard()
    atexit.register(guard.restore)

    if args.mode:
        os.environ["RAG_MODE"] = args.mode
    if args.threshold is not None:
        os.environ["RAG_MIN_SCORE"] = str(args.threshold)

    qs = json.loads(QUESTIONS_FILE.read_text(encoding="utf-8"))
    work = []
    for i, item in enumerate(qs["in_faq"]):
        work.append({"id": f"in-{i + 1:02d}", "split": "in_faq", "question": item["question"],
                     "expected_faq_id": item.get("expected_source_id"), "expected_action": "answer"})
    for i, item in enumerate(qs["out_of_faq"]):
        work.append({"id": f"out-{i + 1:02d}", "split": "out_of_faq", "question": item["question"],
                     "expected_faq_id": None, "expected_action": "refuse"})
    work = work[args.start:]
    if args.limit:
        work = work[:args.limit]
    if not work:
        print("مفيش أسئلة في المدى اللي اخترته.")
        return 2

    # استرجاع + موديل
    print("بنجهّز الـ index والموديل (أول مرة ممكن تاخد 10-30 ثانية)...")
    t0 = time.perf_counter()
    from core import rag
    rag.retrieve("تهيئة", k=1, min_score=0)
    print(f"جاهز في {time.perf_counter() - t0:.1f}s  (mode={os.getenv('RAG_MODE', 'hybrid')})")

    llm_mod, wrapper, no_answer_msg = None, None, NO_ANSWER
    if not args.no_llm:
        if not os.getenv("GROQ_API_KEY"):
            print("\n[!] GROQ_API_KEY مش موجود. حطّه في .env في فولدر المشروع، أو شغّل --no-llm.")
            return 2
        import core.llm as llm_mod
        no_answer_msg = getattr(llm_mod, "NO_ANSWER_MESSAGE", NO_ANSWER)
        wrapper = LLMWrapper(llm_mod.get_llm_client(), args.max_retries, args.backoff)
        llm_mod.get_llm_client = lambda: wrapper
        print(f"LLM: {getattr(llm_mod, 'MODEL_NAME', '?')}  |  sleep={args.sleep:.0f}s بين الأسئلة")

    prev = load_previous(args.resume_file or latest_results_file()) if args.resume else {}
    rows = dict(prev) if prev else {}
    threshold_used = effective_threshold(rag, args)

    print(f"\n=== التقييم: {len(work)} سؤال ===\n")
    for idx, item in enumerate(work, 1):
        row = dict(item)
        row["top3"] = []
        row["retrieval_ms"] = 0.0
        row["threshold_used"] = threshold_used
        row["retrieval_ok"] = False
        row["llm"] = None
        row["ok"] = False

        old = prev.get(item["id"])
        if args.resume and old and old.get("llm") and old["llm"].get("status") == "ok" and not args.no_llm:
            rows[item["id"]] = old
            print(f"[{idx}/{len(work)}] {item['id']} (موجود من قبل - تم تخطيه)")
            continue

        print(f"[{idx}/{len(work)}] {item['id']} {item['question'][:45]} ...", end=" ", flush=True)
        try:
            results, dt = retrieve_raw(rag, item["question"], k=3)
        except Exception as err:
            print(f"RAG ERROR {type(err).__name__}: {err}")
            results, dt = [], 0.0
        row["retrieval_ms"] = round(dt * 1000, 1)
        row["top3"] = [{"id": r["source_id"], "score": round(float(r["score"]), 4)} for r in results]
        kept = threshold_pass(results, threshold_used)
        kept_ids = [r["source_id"] for r in kept]
        row["kept_ids"] = kept_ids
        if item["split"] == "in_faq":
            row["retrieval_ok"] = item["expected_faq_id"] in kept_ids
        else:
            row["retrieval_ok"] = len(kept_ids) == 0
        top = row["top3"][0]["score"] if row["top3"] else 0.0
        print(f"top1={top:.2f} {'hit' if row['retrieval_ok'] else 'miss'}", end="", flush=True)

        if not args.no_llm:
            before = wrapper.snapshot()
            t1 = time.perf_counter()
            try:
                res = llm_mod.answer(item["question"])
            except Exception as err:
                res = {"answer": "", "sources": [], "needs_human": False,
                       "reason": f"script_error: {type(err).__name__}: {err}"}
            latency_ms = (time.perf_counter() - t1) * 1000
            after = wrapper.snapshot()
            info = classify(res, item["expected_faq_id"], no_answer_msg)
            info["latency_ms"] = round(latency_ms, 1)
            info["tokens"] = {
                "prompt": after[0] - before[0],
                "completion": after[1] - before[1],
                "total": (after[0] - before[0]) + (after[1] - before[1]),
            }
            info["status"] = "error" if info["action"] == "error" else "ok"
            if info["action"] == "error" and wrapper.last_error:
                info["error"] = wrapper.last_error
            row["llm"] = info
            row["ok"] = info["grounded"] if item["split"] == "in_faq" else info["refused"]
            print(f"| {info['action']} {latency_ms / 1000:.1f}s {info['tokens']['total']}tok", flush=True)
        else:
            row["ok"] = row["retrieval_ok"]
            print("", flush=True)

        rows[item["id"]] = row
        if not args.no_llm and idx < len(work):
            time.sleep(max(0.0, args.sleep))

    ordered = sorted(rows.values(), key=lambda r: (r["split"] != "in_faq", r["id"]))
    report = build_report(ordered, args, run_at, threshold_used, wrapper)
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = now_stamp()
    json_path = out_dir / f"{stamp}.json"
    md_path = out_dir / f"{stamp}.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    md_path.write_text(build_markdown(report), encoding="utf-8")

    print_summary(report)
    print(f"\nالنتايج:\n  {json_path}\n  {md_path}")
    return 0


# ------------------------------------------------------------------ الملخص
def build_report(rows, args, run_at, threshold_used, wrapper):
    rows_in = [r for r in rows if r["split"] == "in_faq"]
    rows_out = [r for r in rows if r["split"] == "out_of_faq"]
    thresholds = [round(0.30 + 0.05 * i, 2) for i in range(9)]
    table, best = sweep(rows_in, rows_out, thresholds)

    hit1 = [r for r in rows_in if r["top3"] and r["top3"][0]["id"] == r["expected_faq_id"]]
    hit3 = [r for r in rows_in if r["expected_faq_id"] in [x["id"] for x in r["top3"]]]

    llm_rows_in = [r for r in rows_in if r.get("llm")]
    llm_rows_out = [r for r in rows_out if r.get("llm")]
    grounded = [r for r in llm_rows_in if r["llm"]["grounded"]]
    in_scope = [r for r in llm_rows_in if r["llm"]["action"] == "answer" and r["llm"]["sources"]]
    refused = [r for r in llm_rows_out if r["llm"]["refused"]]
    e2e_rows = [r for r in rows if r.get("llm")]
    e2e = [r for r in e2e_rows if r["ok"]]

    lat = [r["llm"]["latency_ms"] for r in rows if r.get("llm")]
    lat_sorted = sorted(lat)
    p95 = lat_sorted[min(len(lat_sorted) - 1, int(round(0.95 * (len(lat_sorted) - 1))))] if lat_sorted else 0.0
    tokens = [r["llm"]["tokens"]["total"] for r in rows if r.get("llm")]
    snap = wrapper.snapshot() if wrapper else (0, 0, 0)

    summary = {
        "n_in": len(rows_in),
        "n_out": len(rows_out),
        "hit_at_1": len(hit1) / len(rows_in) if rows_in else 0.0,
        "hit_at_1_n": len(hit1),
        "hit_at_3": len(hit3) / len(rows_in) if rows_in else 0.0,
        "hit_at_3_n": len(hit3),
        "retrieval_ms_mean": mean([r["retrieval_ms"] for r in rows]),
        "threshold_used": round(threshold_used, 2),
        "best_threshold": (best or {}).get("threshold", 0.0),
        "n_in_llm": len(llm_rows_in),
        "n_out_llm": len(llm_rows_out),
        "n_e2e": len(e2e_rows),
        "grounded": len(grounded) / len(llm_rows_in) if llm_rows_in else 0.0,
        "grounded_n": len(grounded),
        "in_scope": len(in_scope) / len(llm_rows_in) if llm_rows_in else 0.0,
        "in_scope_n": len(in_scope),
        "refused": len(refused) / len(llm_rows_out) if llm_rows_out else 0.0,
        "refused_n": len(refused),
        "e2e": len(e2e) / len(e2e_rows) if e2e_rows else 0.0,
        "e2e_n": len(e2e),
        "answer_ms_mean": mean(lat),
        "answer_ms_p95": p95,
        "tokens_prompt": snap[0],
        "tokens_completion": snap[1],
        "tokens_total": snap[0] + snap[1],
        "tokens_per_call": mean(tokens),
        "llm_calls": snap[2],
        "llm_retries": getattr(wrapper, "retries", 0) if wrapper else 0,
        "llm_errors": len([r for r in rows if r.get("llm") and r["llm"].get("status") == "error"]),
        "out_refused_by_retrieval": len([r for r in rows_out if not r.get("kept_ids")]),
    }

    return {
        "run_at": run_at,
        "project_root": str(ROOT),
        "config": {
            "mode": os.getenv("RAG_MODE", "hybrid"),
            "model": os.getenv("EVAL_MODEL", "openai/gpt-oss-120b"),
            "no_llm": bool(args.no_llm),
            "sleep": args.sleep,
            "start": args.start,
            "limit": args.limit,
            "resume": bool(args.resume),
            "threshold_override": args.threshold,
        },
        "summary": summary,
        "threshold_sweep": table,
        "rows": rows,
    }


def print_summary(report):
    s = report["summary"]
    print("\n" + "=" * 62)
    print("RAG")
    print(f"  hit@1 = {s['hit_at_1_n']}/{s['n_in']} = {pct(s['hit_at_1'])}")
    print(f"  hit@3 = {s['hit_at_3_n']}/{s['n_in']} = {pct(s['hit_at_3'])}")
    print(f"  متوسط زمن الاسترجاع = {s['retrieval_ms_mean']:.0f} ms")
    print(f"  threshold المستخدم = {s['threshold_used']:.2f}  (أحسن رقم من الـ sweep = {s['best_threshold']:.2f})")
    if not report["config"]["no_llm"]:
        print("LLM")
        print(f"  إجابات grounded = {s['grounded_n']}/{s['n_in_llm']} = {pct(s['grounded'])}")
        print(f"  التزم بنطاق الـ FAQ = {s['in_scope_n']}/{s['n_in_llm']} = {pct(s['in_scope'])}")
        print(f"  رفض أسئلة برا الـ FAQ = {s['refused_n']}/{s['n_out_llm']} = {pct(s['refused'])}")
        print(f"  القرار النهائي صح = {s['e2e_n']}/{s['n_e2e']} = {pct(s['e2e'])}")
        print(f"  متوسط زمن الرد = {s['answer_ms_mean'] / 1000:.1f}s (p95 {s['answer_ms_p95'] / 1000:.1f}s)")
        print(f"  توكنز = {s['tokens_prompt']} prompt + {s['tokens_completion']} completion = {s['tokens_total']}")
        print(f"  نداءات = {s['llm_calls']}  |  429 retries = {s['llm_retries']}  |  أخطاء = {s['llm_errors']}")
        if s["llm_errors"]:
            print("  [!] فيه أسئلة فشلت بعد المحاولات. شغّل تاني بـ --resume (وبـ --sleep أكبر) عشان تكمّل.")
    print("=" * 62)


if __name__ == "__main__":
    sys.exit(main())
