"""app/pages/agent.py  -  لوحة الموظف (دور 6)"""
import os
import sys
from pathlib import Path

import streamlit as st

# علشان نقدر نعمل import لـ core من جوه فولدر app/pages
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from core import tickets  # noqa: E402

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

st.set_page_config(page_title="لوحة الموظف", page_icon="🎧", layout="wide")
st.markdown(
    "<style>.stApp{direction:rtl;text-align:right;}</style>", unsafe_allow_html=True
)

# ---------- تسجيل الدخول بالباسورد ----------
PASSWORD = os.getenv("AGENT_PASSWORD", "")

if "agent_ok" not in st.session_state:
    st.session_state.agent_ok = False

if not st.session_state.agent_ok:
    st.title("🎧 دخول الموظف")
    if not PASSWORD:
        st.error("متغير AGENT_PASSWORD مش متحط في ملف .env")
        st.stop()
    pw = st.text_input("الباسورد", type="password")
    if st.button("دخول"):
        if pw == PASSWORD:
            st.session_state.agent_ok = True
            st.rerun()
        else:
            st.error("الباسورد غلط")
    st.stop()

# ---------- الشاشة الرئيسية ----------
st.title("🎧 لوحة خدمة العملاء")

with st.sidebar:
    status_label = st.radio("الحالة", ["مفتوحة", "مقفولة", "الكل"])
    if st.button("🔄 تحديث"):
        st.rerun()
    if st.button("تسجيل خروج"):
        st.session_state.agent_ok = False
        st.rerun()

status = {"مفتوحة": "open", "مقفولة": "closed", "الكل": None}[status_label]
items = tickets.list_tickets(status)

n_open = len(tickets.list_tickets("open"))
st.metric("التذاكر المفتوحة", n_open)

if not items:
    st.info("مفيش تذاكر في الحالة دي.")
    st.stop()


def _label(t):
    icon = "🟢" if t["status"] == "open" else "⚫"
    when = t["created_at"].replace("T", " ")[:16]
    return f"{icon} {t['ticket_id']} | {when} | {t['reason'][:40]}"


by_label = {_label(t): t["ticket_id"] for t in items}
chosen = st.selectbox("اختاري تذكرة", list(by_label.keys()))
ticket = tickets.get_ticket(by_label[chosen])

st.subheader(f"التذكرة {ticket['ticket_id']}")
c1, c2, c3 = st.columns(3)
c1.write(f"**الحالة:** {'مفتوحة' if ticket['status'] == 'open' else 'مقفولة'}")
c2.write(f"**وقت الفتح:** {ticket['created_at'].replace('T', ' ')[:16]}")
c3.write(f"**سبب التحويل:** {ticket['reason']}")

st.markdown("### المحادثة")
for m in ticket["conversation"]:
    role = "user" if m.get("role") == "user" else "assistant"
    with st.chat_message(role):
        st.write(m.get("content", ""))
        if m.get("time"):
            st.caption(m["time"])

if ticket["agent_reply"]:
    st.success(f"**رد الموظف:** {ticket['agent_reply']}")

if ticket["status"] == "open":
    st.markdown("### الرد")
    reply = st.text_area("اكتبي الرد للعميل", key=f"reply_{ticket['ticket_id']}")
    b1, b2 = st.columns(2)
    if b1.button("📨 إرسال الرد"):
        try:
            tickets.reply_ticket(ticket["ticket_id"], reply)
            st.success("تم إرسال الرد ✅")
            st.rerun()
        except ValueError as e:
            st.warning(str(e))
    if b2.button("✅ قفل التذكرة"):
        tickets.close_ticket(ticket["ticket_id"])
        st.rerun()
else:
    st.caption(f"اتقفلت في {ticket['closed_at']}")
