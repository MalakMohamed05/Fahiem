"""Validate the FAQ knowledge base.

Usage:
    python validate_faq.py faq/kb.json            # needs 100+ records
    python validate_faq.py sample_faq.json 20     # custom minimum
"""
import json
import re
import sys

REQUIRED = ["id", "category", "question", "answer"]  # paraphrases are optional


def count_sentences(text):
    # split only on sentence-ending punctuation followed by space/end,
    # so 81.23 / my.te.eg / Customer.care@te.eg are not counted as sentences
    parts = re.split(r"[.!؟?]+(?=\s|$)", text)
    return len([p for p in parts if p.strip()])


def main(path="data/kb.json", min_records=100):
    min_records = int(min_records)
    data = json.load(open(path, encoding="utf-8"))
    errors, warnings = [], []
    ids, questions = set(), set()

    for i, r in enumerate(data):
        tag = r.get("id", f"#{i}")
        for f in REQUIRED:
            if not isinstance(r.get(f), str) or not r[f].strip():
                errors.append(f"{tag}: missing/empty '{f}'")
        if r.get("id") in ids:
            errors.append(f"{tag}: duplicate id")
        ids.add(r.get("id"))

        q = r.get("question", "").strip()
        if q in questions:
            errors.append(f"{tag}: duplicate question")
        questions.add(q)

        n = count_sentences(r.get("answer", ""))
        if not 1 <= n <= 4:
            errors.append(f"{tag}: answer has {n} sentences (need 1-4)")

        p = r.get("paraphrases", [])
        if not isinstance(p, list) or not all(isinstance(x, str) and x.strip() for x in p):
            errors.append(f"{tag}: 'paraphrases' must be a list of non-empty strings")

    if len(data) < min_records:
        errors.append(f"only {len(data)} records (need {min_records}+)")

    with_para = sum(1 for r in data if r.get("paraphrases"))
    cats = sorted({r.get("category") for r in data})
    print(f"records: {len(data)} | with paraphrases: {with_para} | categories: {len(cats)} -> {cats}")

    if errors:
        print("\n".join("ERROR: " + e for e in errors))
        sys.exit(1)
    print("OK")


if __name__ == "__main__":
    main(*sys.argv[1:])
