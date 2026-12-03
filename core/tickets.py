"""
core/tickets.py  -  نظام التذاكر (دور 6)

الدوال حسب العقد:
    create_ticket(conversation, reason) -> ticket_id
    get_ticket(ticket_id)               -> dict | None
    list_tickets(status=None)           -> list[dict]   (الأحدث الأول)
    reply_ticket(ticket_id, text)       -> dict
    close_ticket(ticket_id)             -> dict

التخزين:
    USE_S3=0 (الافتراضي)  -> فولدر محلي  tickets/
    USE_S3=1              -> S3 عن طريق core/s3.py  (المفتاح: tickets/T-XXXXXX.json)

شكل التذكرة (JSON):
    {ticket_id, created_at, status ("open"/"closed"), reason,
     conversation: [{role, content, time}], agent_reply, closed_at}
"""
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:  # اختياري: لو python-dotenv متثبتة بيقرا .env
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

PREFIX = "tickets/"
_ID_RE = re.compile(r"^T-[A-Z0-9]{6}$")


def _use_s3() -> bool:
    return os.getenv("USE_S3", "0") == "1"


def _local_dir() -> Path:
    d = Path(os.getenv("TICKETS_LOCAL_DIR", "tickets"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _check_id(ticket_id: str) -> str:
    # حماية: نمنع أي id غريب (زي ../../file)
    if not isinstance(ticket_id, str) or not _ID_RE.match(ticket_id):
        raise ValueError(f"ticket_id غير صالح: {ticket_id!r}")
    return ticket_id


# ---------- طبقة التخزين (محلي أو S3) ----------
def _read(ticket_id: str):
    _check_id(ticket_id)
    if _use_s3():
        from core import s3
        try:
            return s3.read_json(f"{PREFIX}{ticket_id}.json")
        except Exception:
            return None
    path = _local_dir() / f"{ticket_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _write(ticket: dict) -> None:
    ticket_id = _check_id(ticket["ticket_id"])
    if _use_s3():
        from core import s3
        s3.write_json(f"{PREFIX}{ticket_id}.json", ticket)
        return
    path = _local_dir() / f"{ticket_id}.json"
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(ticket, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)  # كتابة آمنة: الملف عمره ما يبقى نص مكتوب


def _all_ids() -> list:
    if _use_s3():
        from core import s3
        keys = s3.list_keys(PREFIX)
        names = [k.rsplit("/", 1)[-1][:-5] for k in keys if k.endswith(".json")]
    else:
        names = [p.stem for p in _local_dir().glob("*.json")]
    return [n for n in names if _ID_RE.match(n)]


# ---------- الدوال العامة ----------
def create_ticket(conversation: list, reason: str) -> str:
    """بتعمل تذكرة جديدة (open) وترجّع الـ id بتاعها."""
    ticket_id = "T-" + uuid.uuid4().hex[:6].upper()
    ticket = {
        "ticket_id": ticket_id,
        "created_at": _now(),
        "status": "open",
        "reason": reason or "",
        "conversation": list(conversation or []),
        "agent_reply": None,
        "closed_at": None,
    }
    _write(ticket)
    return ticket_id


def get_ticket(ticket_id: str):
    """بترجّع التذكرة، أو None لو مش موجودة."""
    try:
        return _read(ticket_id)
    except ValueError:
        return None


def list_tickets(status: str = None) -> list:
    """كل التذاكر (أو حسب الحالة)، الأحدث الأول."""
    tickets = []
    for tid in _all_ids():
        t = _read(tid)
        if t and (status is None or t.get("status") == status):
            tickets.append(t)
    tickets.sort(key=lambda t: t.get("created_at", ""), reverse=True)
    return tickets


def reply_ticket(ticket_id: str, text: str) -> dict:
    """الموظف بيكتب رد على تذكرة مفتوحة."""
    text = (text or "").strip()
    if not text:
        raise ValueError("الرد فاضي")
    ticket = _read(ticket_id)
    if ticket is None:
        raise KeyError(f"التذكرة مش موجودة: {ticket_id}")
    if ticket["status"] == "closed":
        raise ValueError("التذكرة مقفولة")
    ticket["agent_reply"] = text
    _write(ticket)
    return ticket


def close_ticket(ticket_id: str) -> dict:
    """قفل التذكرة."""
    ticket = _read(ticket_id)
    if ticket is None:
        raise KeyError(f"التذكرة مش موجودة: {ticket_id}")
    ticket["status"] = "closed"
    ticket["closed_at"] = _now()
    _write(ticket)
    return ticket
