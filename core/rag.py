"""
core/rag.py  -- دور 3 (RAG)

العقد (ما يتغيرش من غير إعلان في الجروب):
    build_index() -> None
    retrieve(query, k=3) -> list[dict]   # [{text, source_id, score, ...}]

الاسترجاع hybrid = (تشابه حروف TF-IDF بعد تطبيع العربي) + (embeddings + FAISS).
الأول بيمسك الكلمات المتشابهة والعامية، والتاني بيمسك المعنى.

متغيرات env. اختيارية:
    RAG_MOCK_USE=1       -> retrieve() ترجع نتايج ثابتة (للأدوار التانية)
    RAG_MODE             -> hybrid (الافتراضي) | lexical | dense
    RAG_LEX_WEIGHT       -> وزن الـ lexical في hybrid (الافتراضي 0.7)
    RAG_MIN_SCORE        -> حد الـ relevance؛ النتايج الأقل منه بتتشال وممكن retrieve() ترجع []. لو مااتحددش: hybrid=0.45 | lexical=0.35 | dense=0.60
    RAG_MODEL            -> موديل الـ embedding (الافتراضي paraphrase-multilingual-MiniLM-L12-v2)
    KB_PATH              -> مسار ملف الـ FAQ (الافتراضي data/kb.json)
    RAG_USE_S3=1         -> يرفع/ينزل الـ index من S3 (بعد ما دور 1 يسلّم core/s3.py)
"""
import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
INDEX_DIR = ROOT / "index"
FAISS_FILE = INDEX_DIR / "faiss.index"
META_FILE = INDEX_DIR / "meta.json"
KB_PATH = Path(os.getenv("KB_PATH", ROOT / "data" / "kb.json"))

MODEL_NAME = os.getenv("RAG_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
_IS_E5 = "e5" in MODEL_NAME.lower()

_model = None
_state = {"meta": None, "vec": None, "X": None, "faiss": None, "dense_ok": None}


def _use_mock() -> bool:
    return os.getenv("RAG_MOCK_USE") == "1"


def _use_s3() -> bool:
    return os.getenv("RAG_USE_S3") == "1"


def _default_mode() -> str:
    return os.getenv("RAG_MODE", "hybrid").lower()


def _lex_weight() -> float:
    return float(os.getenv("RAG_LEX_WEIGHT", "0.7"))


# الـ scores بتختلف من نمط للتاني، فكل نمط له threshold افتراضي من eval.rag_test:
#   hybrid = 0.45 (مقاس على داتا المشروع) | lexical = 0.35 | dense = 0.60 (مش مضبوط، النمط ده ضعيف في العامية)
_DEFAULT_MIN_SCORE = {"lexical": 0.35, "hybrid": 0.45, "dense": 0.60}


def _min_score(mode: str | None = None) -> float:
    """الحد الأدنى للـ relevance. RAG_MIN_SCORE (لو متحدد) بيغلب الافتراضي بتاع النمط."""
    env = os.getenv("RAG_MIN_SCORE")
    if env:
        return float(env)
    return _DEFAULT_MIN_SCORE.get((mode or _default_mode()).lower(), 0.45)


# ---------------------------------------------------------------- تطبيع العربي
def _norm(t: str) -> str:
    t = re.sub(r"[ً-ْـ]", "", t)      # تشكيل + تطويل
    t = re.sub("[إأآا]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه")
    t = re.sub(r"[^\w\s*#]", " ", t)                   # نسيب * و # علشان أكواد الخدمات
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------- الـ chunks
def _load_kb():
    with open(KB_PATH, encoding="utf-8") as f:
        return json.load(f)


def _kb_hash() -> str:
    """بصمة ملف الـ FAQ: لو اتغيّر الـ index يتبني من جديد تلقائيًا."""
    return hashlib.sha1(KB_PATH.read_bytes()).hexdigest() if KB_PATH.exists() else ""


def _make_chunks():
    chunks = []

    def add(chunk_text, rec):
        # نص السياق اللي بيروح للموديل: السؤال + الإجابة + الصياغات البديلة.
        # الـ "chunk" (اللي بيتبني عليه الـ index) ما اتغيرش، فالاسترجاع والـ scores زي ما هما.
        paras = rec.get("paraphrases") or []
        text = f"{rec['question']}\n{rec['answer']}"
        if paras:
            text += "\n" + "\n".join(paras)
        chunks.append({
            "chunk": chunk_text,
            "source_id": rec["id"],
            "category": rec.get("category", ""),
            "question": rec["question"],
            "answer": rec["answer"],
            "text": text,
        })

    for rec in _load_kb():
        add(f"{rec['question']}\n{rec['answer']}", rec)   # سؤال + إجابة
        add(rec["question"], rec)                          # السؤال لوحده
        for p in rec.get("paraphrases") or []:
            add(p, rec)                                    # كل صياغة بديلة
    return chunks


# ---------------------------------------------------------------- lexical
def _build_lexical(meta):
    from sklearn.feature_extraction.text import TfidfVectorizer
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4), sublinear_tf=True)
    X = vec.fit_transform([_norm(m["chunk"]) for m in meta])
    _state["vec"], _state["X"] = vec, X


def _lex_scores(query):
    q = _state["vec"].transform([_norm(query)])
    return (_state["X"] @ q.T).toarray().ravel()


# ---------------------------------------------------------------- dense
def _get_model():
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _embed(texts, is_query=False):
    if _IS_E5:
        texts = [("query: " if is_query else "passage: ") + t for t in texts]
    vecs = _get_model().encode(texts, convert_to_numpy=True, show_progress_bar=False).astype("float32")
    norms = np.linalg.norm(vecs, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vecs / norms


def _build_dense(meta):
    import faiss
    vecs = _embed([m["chunk"] for m in meta])
    index = faiss.IndexFlatIP(vecs.shape[1])
    index.add(vecs)
    faiss.write_index(index, str(FAISS_FILE))
    _state["faiss"] = index


def _dense_scores(query):
    index = _state["faiss"]
    s, idx = index.search(_embed([query], is_query=True), index.ntotal)
    out = np.zeros(index.ntotal, dtype="float32")
    out[idx[0]] = s[0]
    return out


# ---------------------------------------------------------------- build / load
def build_index() -> None:
    """يبني الـ chunks + الـ lexical + الـ FAISS ويحفظهم في index/ (ويرفعهم S3 لو RAG_USE_S3=1)."""
    INDEX_DIR.mkdir(exist_ok=True)
    FAISS_FILE.unlink(missing_ok=True)   # الـ FAISS القديم ما يتخلطش بالـ chunks الجديدة
    meta = _make_chunks()
    with open(META_FILE, "w", encoding="utf-8") as f:
        json.dump({"model": MODEL_NAME, "kb_hash": _kb_hash(), "chunks": meta}, f, ensure_ascii=False)
    _state["meta"] = meta
    _build_lexical(meta)

    _state["dense_ok"] = None
    if _default_mode() != "lexical":
        try:
            _build_dense(meta)
            _state["dense_ok"] = True
        except Exception as e:  # نت/موديل مش متاح -> نكمل lexical بس
            _state["dense_ok"] = False
            print(f"[rag] تحذير: الـ embeddings مش شغالة ({type(e).__name__}: {e}). هكمل lexical بس.")

    if _use_s3():
        from core import s3
        s3.upload(str(META_FILE), "index/meta.json")
        if FAISS_FILE.exists():
            s3.upload(str(FAISS_FILE), "index/faiss.index")
    print(f"Index built: {len(meta)} chunks (model={MODEL_NAME}, mode={_default_mode()})")


def _load():
    if _state["meta"] is not None:
        return
    if not META_FILE.exists() and _use_s3():
        from core import s3
        INDEX_DIR.mkdir(exist_ok=True)
        s3.download("index/meta.json", str(META_FILE))
        try:
            s3.download("index/faiss.index", str(FAISS_FILE))
        except Exception:
            pass
    stale = True
    if META_FILE.exists():
        with open(META_FILE, encoding="utf-8") as f:
            data = json.load(f)
        stale = data.get("model") != MODEL_NAME
        # لو الـ kb موجود محليًا واتغيّر عن اللي اتبنى منه الـ index -> نبني من جديد
        if KB_PATH.exists() and data.get("kb_hash") != _kb_hash():
            stale = True
    if stale:
        build_index()
        return
    _state["meta"] = data["chunks"]
    _build_lexical(_state["meta"])


def _ensure_dense():
    """يحمّل/يبني الـ FAISS عند الحاجة. بيرجع True لو متاح."""
    if _state["dense_ok"] is not None:
        return _state["dense_ok"]
    try:
        import faiss
        if FAISS_FILE.exists():
            _state["faiss"] = faiss.read_index(str(FAISS_FILE))
        else:
            _build_dense(_state["meta"])
        _state["dense_ok"] = True
    except Exception as e:
        _state["dense_ok"] = False
        print(f"[rag] تحذير: الـ embeddings مش شغالة ({type(e).__name__}: {e}). هكمل lexical بس.")
    return _state["dense_ok"]


# ---------------------------------------------------------------- retrieve
_MOCK = [
    ("bal-001", "Balance & Recharge", "إزاي أعرف رصيدي؟", "اطلب *550# وهيظهرلك رصيدك، والخدمة مجانية.", 0.90),
    ("mob-010", "Mobile Lines", "إزاي أعرف رقمي؟", "اطلب *688# من خطك وهيظهرلك رقمك، والخدمة مجانية.", 0.60),
    ("dat-006", "Mobile Data & Plans", "إزاي أعرف باقي الباقة كام؟", "اطلب *414# عشان تعرف المتبقي من باقتك، والخدمة مجانية.", 0.40),
]


# ---------------------------------------------------------------- فلتر المنافسين
# أي سؤال عن شركة اتصالات تانية (فودافون / اتصالات / اورنج) مالوش إجابة في الـ FAQ بتاعنا،
# وكان بيعدّي الـ threshold عادي (سعر خط فودافون = 0.56) فيوصل للموديل ويبقى ردّه غير مضمون.
# الفلتر بيرجّع [] قبل أي scoring، فالرد يبقى الـ fallback الرسمي بدل تخمين أو مقارنة أسعار.
# يتقفل بـ RAG_COMPETITOR_GUARD=0.
_COMPETITOR_RE = re.compile(
    r"(?<![\u0621-\u064A])("
    r"فودافون|اتصالات|اورنج|أورنج|اورانج|"
    r"vodafone|etisalat|orange"
    r")(?![\u0621-\u064A])",
    re.IGNORECASE,
)


def _is_competitor_query(query: str) -> bool:
    """True لو السؤال عن منافس (شركة اتصالات تانية) مش عن WE."""
    if os.getenv("RAG_COMPETITOR_GUARD", "1") == "0":
        return False
    return bool(_COMPETITOR_RE.search(query or ""))


def retrieve(query: str, k: int = 3, mode: str | None = None, min_score: float | None = None,
             category: str | list[str] | None = None) -> list[dict]:
    """يرجع أقرب k سجلات: [{text, source_id, score, category, question, answer}] من الأعلى للأقل.

    - min_score: أي نتيجة score بتاعها أقل منه بتتشال، فلو السؤال برا الـ FAQ الـ list ترجع فاضية [].
      لو مااتحددش بيتاخد الافتراضي بتاع النمط (أو RAG_MIN_SCORE).
    - category: اسم فئة أو list فئات (زي "Home Internet"). الفلترة بتتم *قبل* الترتيب،
      فبنجيب أقرب k جوه الفئة دي، مش بنقص من أول k عامة.
    - mode: lexical | dense | hybrid (الافتراضي من RAG_MODE).
    """
    if _is_competitor_query(query):
        return []

    cats = None if category is None else ({category} if isinstance(category, str) else set(category))

    if _use_mock():
        rows = [{"text": f"{q}\n{a}", "source_id": i, "score": s, "category": c, "question": q, "answer": a}
                for i, c, q, a, s in _MOCK]
        return [r for r in rows if cats is None or r["category"] in cats][:k]

    _load()
    mode = (mode or _default_mode()).lower()
    if mode in ("hybrid", "dense") and not _ensure_dense():
        mode = "lexical"

    if mode == "lexical":
        scores = _lex_scores(query)
    elif mode == "dense":
        scores = _dense_scores(query)
    else:
        w = _lex_weight()
        scores = w * _lex_scores(query) + (1 - w) * _dense_scores(query)

    results, seen = [], set()
    for i in np.argsort(-scores):
        m = _state["meta"][i]
        if cats is not None and m["category"] not in cats:   # فلتر الفئة قبل الاختيار
            continue
        if m["source_id"] in seen:     # نفس السجل ظهر قبل كده بـ chunk أعلى
            continue
        seen.add(m["source_id"])
        results.append({
            "text": m["text"],
            "source_id": m["source_id"],
            "score": float(scores[i]),
            "category": m["category"],
            "question": m["question"],
            "answer": m["answer"],
        })
        if len(results) == k:
            break
    threshold = _min_score(mode) if min_score is None else min_score   # mode هنا هو النمط الفعلي بعد أي fallback
    return [r for r in results if r["score"] >= threshold]


if __name__ == "__main__":
    build_index()
    for q in ["رقمي ايه؟", "عايز اعرف معايا كام رصيد"]:
        print(q, "->", [(r["source_id"], round(r["score"], 3)) for r in retrieve(q)])
