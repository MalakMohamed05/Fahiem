"""
eval/rag_test.py -- اختبار الـ retrieval (دور 3)
بيجرّب 3 أنماط (lexical / dense / hybrid) ويقارن بينهم، وبعدين يعرض تفاصيل أحسن نمط.
تشغيل من فولدر المشروع:   python -m eval.rag_test
"""
import json
import statistics as st
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import rag  # noqa: E402

Q = json.load(open(Path(__file__).with_name("rag_questions.json"), encoding="utf-8"))

rag.build_index()


def evaluate(mode):
    hits, in_scores, times, rows = 0, [], [], []
    for item in Q["in_faq"]:
        t = time.time()
        res = rag.retrieve(item["question"], k=3, mode=mode)
        times.append(time.time() - t)
        ids = [r["source_id"] for r in res]
        ok = item["expected_source_id"] in ids
        hits += ok
        in_scores.append(res[0]["score"])
        rows.append((ok, res[0]["score"], item, ids))
    out_scores = [rag.retrieve(i["question"], k=3, mode=mode)[0]["score"] for i in Q["out_of_faq"]]
    return {"mode": mode, "hits": hits, "n": len(Q["in_faq"]), "time": st.mean(times),
            "in_min": min(in_scores), "in_avg": st.mean(in_scores),
            "out_max": max(out_scores), "out_avg": st.mean(out_scores), "rows": rows}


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
print(f"\n=== تفاصيل أحسن نمط: {best['mode']} ===")
for ok, score, item, ids in best["rows"]:
    print(("OK  " if ok else "MISS"), f"{score:.3f}", item["question"], "->", ids,
          "" if ok else f"(المتوقع {item['expected_source_id']})")

print("\n=== النتيجة ===")
print(f"أحسن نمط = {best['mode']}   hit@3 = {best['hits']}/{best['n']} = {best['hits'] / best['n']:.0%}   (الهدف 85%+)")
print(f"متوسط زمن retrieve = {best['time']:.3f} ثانية   (الهدف أقل من 1 ثانية)")
print(f"top score جوه الـ FAQ : min={best['in_min']:.3f}  avg={best['in_avg']:.3f}")
print(f"top score برا الـ FAQ : max={best['out_max']:.3f}  avg={best['out_avg']:.3f}")
if best["in_avg"] > best["out_avg"]:
    mid = (best["in_avg"] + best["out_avg"]) / 2
    print(f"threshold مقترح لدور 4 ≈ {mid:.2f} (بين متوسط برا {best['out_avg']:.2f} ومتوسط جوه {best['in_avg']:.2f})")
print("لتثبيت النمط الأحسن:  $env:RAG_MODE=\"" + best["mode"] + "\"  (أو في .env: RAG_MODE=" + best["mode"] + ")")
