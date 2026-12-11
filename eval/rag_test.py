"""
eval/rag_test.py -- اختبار الـ retrieval (دور 3)
1) بيقارن الأنماط (lexical / dense / hybrid)
2) بيعمل threshold sweep: لكل threshold بيقيس كام سؤال جوه الـ FAQ لسه بيتجاوب
   وكام سؤال برا الـ FAQ بيتم رفضه، وبيقترح أنسب رقم.
تشغيل من فولدر المشروع:   python -m eval.rag_test
"""
import atexit
import json
import statistics as st
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import rag  # noqa: E402

INDEX_FILES = [ROOT / "index" / "meta.json", ROOT / "index" / "faiss.index"]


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


Q = json.load(open(Path(__file__).with_name("rag_questions.json"), encoding="utf-8"))

_guard = IndexGuard()
atexit.register(_guard.restore)

rag.build_index()


def evaluate(mode):
    rows, times = [], []
    for item in Q["in_faq"]:
        t = time.time()
        res = rag.retrieve(item["question"], k=3, mode=mode, min_score=0)  # min_score=0: نشوف كل الـ scores
        times.append(time.time() - t)
        ids = [r["source_id"] for r in res]
        rows.append({"ok": item["expected_source_id"] in ids, "top": res[0]["score"],
                     "item": item, "ids": ids})
    out_rows = []
    for item in Q["out_of_faq"]:
        res = rag.retrieve(item["question"], k=3, mode=mode, min_score=0)
        # فلتر المنافسين بيرجّع [] قبل أي scoring، فمفيش نتيجة نقراها
        out_rows.append({"top": res[0]["score"] if res else 0.0,
                         "question": item["question"],
                         "id": res[0]["source_id"] if res else "guard"})
    n = len(rows)
    ins = [r["top"] for r in rows]
    outs = [r["top"] for r in out_rows]
    return {"mode": mode, "hits": sum(r["ok"] for r in rows), "n": n, "time": st.mean(times),
            "in_min": min(ins), "in_avg": st.mean(ins), "out_max": max(outs), "out_avg": st.mean(outs),
            "rows": rows, "out_rows": out_rows}


modes = ["lexical"]
if rag._ensure_dense():
    modes += ["dense", "hybrid"]
else:
    print("\n[!] الـ embeddings مش شغالة عندك (غالبًا الموديل ما نزلش). هختبر lexical بس.\n")

results = [evaluate(m) for m in modes]

print("\n=== مقارنة الأنماط ===")
print(f"{'النمط':<9} {'hit@3':<14} {'زمن':<8} {'جوه(min/avg)':<16} {'برا(max/avg)':<16}")
for r in results:
    print(f"{r['mode']:<9} {r['hits']}/{r['n']} = {r['hits'] / r['n']:<6.0%} {r['time']:<8.3f} "
          f"{r['in_min']:.2f}/{r['in_avg']:.2f}      {r['out_max']:.2f}/{r['out_avg']:.2f}")

best = max(results, key=lambda r: (r["hits"], r["mode"] == "hybrid"))
n_in, n_out = len(best["rows"]), len(best["out_rows"])

print(f"\n=== تفاصيل أحسن نمط: {best['mode']} ===")
for r in best["rows"]:
    print(("OK  " if r["ok"] else "MISS"), f"{r['top']:.3f}", r["item"]["question"], "->", r["ids"],
          "" if r["ok"] else f"(المتوقع {r['item']['expected_source_id']})")

print("\n=== أسئلة برا الـ FAQ (المفروض تترفض) ===")
for r in sorted(best["out_rows"], key=lambda x: -x["top"]):
    print(f"{r['top']:.3f}", r["question"], "->", r["id"])

print(f"\n=== threshold sweep (النمط: {best['mode']}) ===")
print(f"{'threshold':<10} {'جوه FAQ اتجاوب صح':<22} {'برا FAQ اترفض':<16} {'التوازن'}")
sweep = []
t = 0.20
while t <= 0.751:
    kept = sum(1 for r in best["rows"] if r["ok"] and r["top"] >= t) / n_in      # اتجاوب والنتيجة الصح موجودة
    rejected = sum(1 for r in best["out_rows"] if r["top"] < t) / n_out           # اترفض صح
    sweep.append((t, kept, rejected, (kept + rejected) / 2))
    print(f"{t:<10.2f} {kept:<22.0%} {rejected:<16.0%} {(kept + rejected) / 2:.0%}")
    t += 0.05

# أنسب threshold: أعلى توازن، ولو اتساووا ناخد الأقل (بنفضّل نجاوب على نرفض سؤال صح)
bt = max(sweep, key=lambda s: (round(s[3], 4), -s[0]))
print("\n=== النتيجة ===")
print(f"أحسن نمط = {best['mode']}   hit@3 = {best['hits']}/{best['n']} = {best['hits'] / best['n']:.0%}   (الهدف 85%+)")
print(f"متوسط زمن retrieve = {best['time']:.3f} ثانية")
print(f"threshold الأنسب من الجدول = {bt[0]:.2f}  (جوه FAQ اتجاوب {bt[1]:.0%} / برا FAQ اترفض {bt[2]:.0%})")
print(f'لتثبيته:  $env:RAG_MIN_SCORE="{bt[0]:.2f}"   (أو في .env: RAG_MIN_SCORE={bt[0]:.2f})')
print("ملحوظة: الأسئلة برا الـ FAQ عددها قليل، زوّديها في eval/rag_questions.json علشان الرقم يبقى أوثق.")
