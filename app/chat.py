import base64
import os
import re
import sys
from datetime import datetime

import streamlit as st
import streamlit.components.v1 as components

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(ROOT, ".env"))
except ImportError:
    pass

st.set_page_config(page_title="فهيم", page_icon="💜", layout="wide")

try:
    if os.getenv("USE_MOCK_LLM", "0") == "1":
        from app.mocks import answer
    else:
        from core.llm import answer
    from core.tickets import create_ticket, get_ticket
except ImportError as e:
    st.error(f"ملف ناقص: {e.name}")
    st.stop()

ss = st.session_state

TEXT = {
    "title": "محادثة مع فهيم",
    "new_chat": "جديدة",
    "greeting": "أهلًا بيك! 👋 أنا فهيم، مساعدك الذكي. إزاي أقدر أساعدك النهارده؟",
    "placeholder": "اكتب رسالتك هنا...",
    "placeholder_locked": "تابع حالة التذكرة من فوق",
    "thinking": "بنجهّز الرد...",
    "other_issue_reply": "تمام، اكتب مشكلتك هنا بالتفصيل وهساعدك بأقصى سرعة 💙",
    "escalate": "هنحوّلك لخدمة العملاء عشان نقدر نساعدك بشكل أفضل.",
    "solved": "اتحلت مشكلتي ✓",
    "need_help": "لسه محتاج مساعدة",
    "was_helpful": "هل ساعدك هذا الرد؟",
    "retry": "حاول تاني",
    "talk_to_agent": "كلّم خدمة العملاء",
    "refresh": "تحديث حالة التذكرة",
    "ticket_created": "تم إنشاء طلب دعم",
    "ticket_number": "رقم التذكرة",
    "ticket_waiting": "تم إرسال طلبك لفريق خدمة العملاء، وهنبلغك أول ما يتم الرد.",
    "no_reply_yet": "لسه مفيش رد جديد على تذكرتك. تقدر تحدّث الحالة بعد شوية.",
    "agent_label": "خدمة العملاء",
    "agent_portal": "🎧 لوحة الموظف",
    "source": "المصدر",
    "faq_source": "الأسئلة الشائعة – السؤال رقم",
    "done_title": "سعداء إننا قدرنا نساعدك! 💚",
    "done_text": "تم إنهاء المحادثة بنجاح.",
    "start_again": "ابدأ محادثة جديدة",
    "answer_error": "معلش، مقدرناش نجيب إجابة دلوقتي. جرّب تاني، أو كلّم خدمة العملاء مباشرة.",
    "ticket_error": "حصلت مشكلة وإحنا بنحوّلك لخدمة العملاء. محادثتك محفوظة، جرّب تاني بعد لحظات.",
    "refresh_error": "مقدرناش نتابع حالة التذكرة دلوقتي. جرّب تاني بعد شوية.",
}

AGENT_PORTAL_URL = os.getenv(
    "AGENT_PORTAL_URL",
    "http://depi-support-chat-alb-1876491395.us-east-1.elb.amazonaws.com/agent",
)

TOPICS = ["الباقات والعروض", "الفواتير والرصيد", "مشاكل الإنترنت", "مشكلة أخرى"]
OTHER_ISSUE = "مشكلة أخرى"

ROBOT_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 240">
<ellipse cx="140" cy="226" rx="74" ry="8" fill="#2a1b5e" opacity=".14"/>
<rect x="94" y="136" width="112" height="86" rx="40" fill="#fff" stroke="#DCD0F7" stroke-width="2"/>
<circle cx="150" cy="176" r="21" fill="#7B4FE0"/>
<path d="M141 169h18a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3h-9l-5 4v-4a3 3 0 0 1-4-3v-8a3 3 0 0 1 3-3z" fill="#fff"/>
<circle cx="145.5" cy="176" r="1.7" fill="#7B4FE0"/>
<circle cx="150.5" cy="176" r="1.7" fill="#7B4FE0"/>
<circle cx="155.5" cy="176" r="1.7" fill="#7B4FE0"/>
<rect x="70" y="146" width="26" height="58" rx="13" fill="#fff" stroke="#DCD0F7" stroke-width="2"/>
<g transform="translate(24 0) rotate(-28 218 164)">
<rect x="205" y="116" width="26" height="62" rx="13" fill="#fff" stroke="#DCD0F7" stroke-width="2"/>
</g>
<g transform="translate(268 92) rotate(-14)" fill="#5B3FB5">
<rect x="-13" y="-16" width="26" height="30" rx="11"/>
<rect x="-14" y="-28" width="7" height="18" rx="3.5"/>
<rect x="-5" y="-31" width="7" height="20" rx="3.5"/>
<rect x="4" y="-28" width="7" height="18" rx="3.5"/>
</g>
<rect x="76" y="38" width="148" height="104" rx="46" fill="#fff" stroke="#DCD0F7" stroke-width="2"/>
<path d="M92 66c4-24 112-24 116 0" fill="none" stroke="#7B4FE0" stroke-width="9" stroke-linecap="round"/>
<rect x="60" y="70" width="28" height="48" rx="14" fill="#7B4FE0"/>
<rect x="212" y="70" width="28" height="48" rx="14" fill="#7B4FE0"/>
<rect x="94" y="62" width="112" height="64" rx="28" fill="#1B1340"/>
<rect x="120" y="82" width="15" height="24" rx="7.5" fill="#C3AEFF"/>
<rect x="165" y="82" width="15" height="24" rx="7.5" fill="#C3AEFF"/>
<path d="M140 112q10 8 20 0" fill="none" stroke="#C3AEFF" stroke-width="3.5" stroke-linecap="round"/>
<path d="M60 40l-10-10M72 30l-5-13M84 26l1-14" stroke="#7B4FE0" stroke-width="4" stroke-linecap="round"/>
</svg>
"""

ROBOT_URI = "data:image/svg+xml;base64," + base64.b64encode(ROBOT_SVG.encode()).decode()

THEMES = {
    "light": {
        "bg1": "#F5F3FB", "bg2": "#E9E1FB", "card": "rgba(255, 255, 255, .88)", "border": "#E3DAF7",
        "text": "#1E1A33", "muted": "#6F6A8A", "primary": "#6C3FD1", "primary-dark": "#5A32B4",
        "bubble": "#EFEBF9", "button": "#FFFFFF", "button-text": "#5A32B4", "button-hover": "#F3EEFF",
        "line": "#E9E4F5", "shadow": "rgba(80, 50, 160, .16)",
    },
    "dark": {
        "bg1": "#0F0C1A", "bg2": "#1B1432", "card": "rgba(24, 19, 39, .9)", "border": "#2B2442",
        "text": "#EEEBFA", "muted": "#A79FC6", "primary": "#8B63F0", "primary-dark": "#7448E0",
        "bubble": "#2A2145", "button": "#1F1933", "button-text": "#CDB8FF", "button-hover": "#2A2145",
        "line": "#2B2442", "shadow": "rgba(0, 0, 0, .45)",
    },
}

STYLE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700&display=swap');

html, body, .stApp p, .stApp div, .stApp button, .stApp textarea, .stApp input, .stApp li { font-family: 'Cairo', sans-serif; }

.stApp {
    direction: rtl;
    color: var(--text);
    background:
        url("__ROBOT__") no-repeat 10% 55% / min(640px, 46vw),
        linear-gradient(160deg, var(--bg1) 0%, var(--bg2) 100%);
}
[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stSidebar"], footer, #MainMenu { display: none; }
.block-container { max-width: 1180px; padding-top: 32px; }

.st-key-card {
    max-width: 520px;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 24px;
    box-shadow: 0 12px 40px var(--shadow);
    padding: 0;
    gap: 0;
    overflow: hidden;
}
.st-key-header { background: var(--primary); padding: 14px 18px; }
.st-key-header [data-testid="stHorizontalBlock"] { flex-wrap: nowrap; gap: 8px; }
.st-key-header [data-testid="stColumn"] { min-width: 0; }
.st-key-header p { color: #fff; font-weight: 700; font-size: 18px; margin: 0; }
.st-key-header .stButton button {
    background: rgba(255, 255, 255, .15);
    border: 1px solid rgba(255, 255, 255, .5);
    color: #fff;
    border-radius: 12px;
    min-height: 36px;
    padding: 0 8px;
}
.st-key-header .stButton button:hover { background: rgba(255, 255, 255, .28); color: #fff; border-color: #fff; }
.st-key-messages { padding: 12px 14px; }
.st-key-footer { padding: 10px 14px 14px; border-top: 1px solid var(--line); }

[data-testid="stChatMessage"] { background: transparent; padding: 6px 0; }
[data-testid="stChatMessage"] p { line-height: 1.8; }
[data-testid="stChatMessageContent"] {
    background: var(--bubble);
    border-radius: 16px;
    padding: 8px 14px;
    color: var(--text);
}
[data-testid="stChatMessageContent"] p, [data-testid="stChatMessageContent"] li { color: var(--text); }
[data-testid="stChatMessage"] [data-testid^="stChatMessageAvatar"] {
    background: var(--bubble) !important;
    border-radius: 12px;
}
[data-testid="stChatMessage"]:has(.from-user) [data-testid="stChatMessageContent"] { background: var(--primary); }
[data-testid="stChatMessage"]:has(.from-user) p { color: #fff; }

.stElementContainer:has(.from-user) { display: none; }
.source { font-size: 12.5px; color: var(--muted); margin-top: 4px; }
.helpful { font-size: 13.5px; color: var(--muted); margin: 10px 0 4px; }

.stButton button {
    width: 100%;
    border-radius: 14px;
    border: 1px solid var(--border);
    background: var(--button);
    color: var(--button-text);
    font-weight: 600;
}
.stButton button:hover { border-color: var(--primary); background: var(--button-hover); color: var(--primary); }
.stLinkButton a {
    width: 100%;
    border-radius: 14px;
    border: 1px solid var(--border);
    background: var(--button);
    color: var(--button-text);
    font-weight: 600;
    text-decoration: none;
}
.stLinkButton a:hover { border-color: var(--primary); background: var(--button-hover); color: var(--primary); }
.stLinkButton { margin-top: 8px; }
.st-key-solved button { background: var(--primary); color: #fff; border-color: var(--primary); }
.st-key-solved button:hover { background: var(--primary-dark); color: #fff; }

[data-testid="stChatInput"], [data-testid="stChatInput"] > div, [data-testid="stChatInput"] textarea {
    background: var(--button);
    color: var(--text);
    border-radius: 16px;
}
[data-testid="stChatInput"] { border: 1px solid var(--border); }
[data-testid="stChatInput"] textarea::placeholder { color: var(--muted); opacity: 1; }
[data-testid="stChatInput"] button { background: var(--primary); color: #fff; }

@media (max-width: 900px) {
    .block-container { padding: 12px 8px; }
    .st-key-card { max-width: 100%; }
    .st-key-header p { font-size: 16px; }
    .stApp { background-position: center 60%, 0 0; background-size: min(700px, 120vw), auto; }
}
</style>
""".replace("__ROBOT__", ROBOT_URI)


def theme_css():
    variables = ";".join(f"--{name}:{value}" for name, value in THEMES[ss.theme].items())
    return f"<style>:root{{{variables}}}</style>"


def toggle_theme():
    ss.theme = "dark" if ss.theme == "light" else "light"
    st.query_params["theme"] = ss.theme


def now():
    return datetime.now().strftime("%H:%M")


def reset_chat():
    ss.messages = [{"role": "bot", "text": TEXT["greeting"]}]
    ss.pending = None
    ss.last_question = None
    ss.error = None
    ss.notice = None
    ss.ticket_id = None
    ss.escalation_reason = ""
    ss.agent_seen = None
    ss.finished = False


def add_message(role, text, sources=None, has_buttons=False):
    ss.messages.append({
        "role": role,
        "text": text,
        "time": now(),
        "sources": sources or [],
        "has_buttons": has_buttons,
    })


def source_label(source):
    number = re.search(r"(\d+)", str(source))
    if number:
        return f"{TEXT['faq_source']} {int(number.group(1)):02d}"
    return str(source)


def history_for_llm():
    chat = [m for m in ss.messages if m["role"] in ("user", "bot")]
    return [
        {"role": "user" if m["role"] == "user" else "assistant", "content": m["text"]}
        for m in chat
    ]


def conversation_for_ticket():
    return [
        {"role": "user" if m["role"] == "user" else "bot", "content": m["text"], "time": m.get("time", "")}
        for m in ss.messages
        if m["role"] in ("user", "bot")
    ]


def send_question(question):
    question = question.strip()
    if not question:
        return
    add_message("user", question)
    if question == OTHER_ISSUE:
        add_message("bot", TEXT["other_issue_reply"])
        return
    ss.pending = question


def get_answer():
    question = ss.pending
    ss.pending = None
    ss.last_question = question
    try:
        result = answer(question, history_for_llm()[:-1])
    except Exception:
        ss.error = "answer"
        return
    if result.get("needs_human"):
        open_ticket(result.get("reason", ""))
    else:
        add_message("bot", result["answer"], result.get("sources"), has_buttons=True)


def open_ticket(reason):
    ss.escalation_reason = reason
    try:
        ss.ticket_id = str(create_ticket(conversation_for_ticket(), reason))
    except Exception:
        ss.error = "ticket"
        return
    ss.error = None
    add_message("bot", TEXT["escalate"])


def check_ticket():
    ss.notice = None
    try:
        ticket = get_ticket(ss.ticket_id)
    except Exception:
        ss.error = "refresh"
        return
    ss.error = None
    reply = (ticket or {}).get("agent_reply")
    if reply and reply != ss.agent_seen:
        add_message("agent", reply)
        ss.agent_seen = reply
    else:
        ss.notice = "no_reply"


def retry_answer():
    ss.error = None
    ss.pending = ss.last_question


def retry_ticket():
    open_ticket(ss.escalation_reason)


def ask_for_agent():
    ss.error = None
    open_ticket("العميل طلب موظف")


def finish_chat():
    ss.finished = True


def scroll_to_bottom():
    script = """
        <script>
        const box = window.parent.document.querySelector('.st-key-messages');
        const scroll = () => { if (box) box.scrollTop = box.scrollHeight; };
        scroll();
        setTimeout(scroll, 150);
        </script>
    """
    if hasattr(st, "iframe"):
        st.iframe(script, height=1)
    else:
        components.html(script, height=0)


def show_message(message):
    avatars = {"user": "🙂", "agent": "🎧", "bot": "🤖"}

    with st.chat_message(avatars[message["role"]]):
        if message["role"] == "user":
            st.markdown("<span class='from-user'></span>", unsafe_allow_html=True)
        if message["role"] == "agent":
            st.markdown(f"**{TEXT['agent_label']}**")
        st.markdown(message["text"])
        if message.get("sources"):
            labels = " · ".join(source_label(s) for s in message["sources"])
            st.markdown(f"<div class='source'>{TEXT['source']}: {labels}</div>", unsafe_allow_html=True)


def show_topics():
    columns = st.columns(2)
    for index, topic in enumerate(TOPICS):
        columns[index % 2].button(topic, key=f"topic_{index}", on_click=send_question, args=(topic,))


def show_ticket_box():
    st.info(f"🎫 **{TEXT['ticket_created']}**\n\n{TEXT['ticket_number']}: **#{ss.ticket_id}**\n\n{TEXT['ticket_waiting']}")
    if ss.notice == "no_reply":
        st.warning(TEXT["no_reply_yet"])
    if ss.error == "refresh":
        st.warning(TEXT["refresh_error"])

    if st.button("🔄 " + TEXT["refresh"], key="refresh"):
        check_ticket()
        st.rerun()
    st.button(TEXT["solved"], key="solved", on_click=finish_chat)


def show_error_buttons():
    if ss.error == "answer":
        st.warning(TEXT["answer_error"])
        left, right = st.columns(2)
        left.button(TEXT["retry"], key="retry_answer", on_click=retry_answer)
        right.button(TEXT["talk_to_agent"], key="talk", on_click=ask_for_agent)
    elif ss.error == "ticket":
        st.warning(TEXT["ticket_error"])
        st.button(TEXT["retry"], key="retry_ticket", on_click=retry_ticket)


def show_answer_buttons():
    st.markdown(f"<div class='helpful'>{TEXT['was_helpful']}</div>", unsafe_allow_html=True)
    left, right = st.columns(2)
    left.button(TEXT["solved"], key="solved", on_click=finish_chat)
    right.button(TEXT["need_help"], key="help", on_click=ask_for_agent)


def show_done():
    st.success(f"**{TEXT['done_title']}**\n\n{TEXT['done_text']}")
    st.button(TEXT["start_again"], key="again", on_click=reset_chat)


def show_conversation():
    for message in ss.messages:
        show_message(message)

    if ss.finished:
        show_done()
        return

    if ss.pending:
        with st.spinner(TEXT["thinking"]):
            get_answer()
        st.rerun()

    if ss.error in ("answer", "ticket"):
        show_error_buttons()
    elif ss.ticket_id:
        show_ticket_box()
    elif len(ss.messages) == 1:
        show_topics()
    elif ss.messages[-1].get("has_buttons"):
        show_answer_buttons()

    scroll_to_bottom()


def main():
    if "theme" not in ss:
        saved = st.query_params.get("theme")
        ss.theme = saved if saved in THEMES else "light"
    if "messages" not in ss:
        reset_chat()

    st.markdown(theme_css(), unsafe_allow_html=True)
    st.markdown(STYLE, unsafe_allow_html=True)

    with st.container(key="card"):
        with st.container(key="header"):
            title, theme, new_chat = st.columns([3, 1, 2], vertical_alignment="center")
            title.markdown(TEXT["title"])
            theme.button("🌙" if ss.theme == "light" else "☀️", key="theme_button", on_click=toggle_theme)
            new_chat.button(TEXT["new_chat"], key="new_chat", on_click=reset_chat)

        with st.container(key="messages", height=460, border=False):
            show_conversation()

        with st.container(key="footer"):
            locked = bool(ss.ticket_id) or ss.finished
            prompt = st.chat_input(
                TEXT["placeholder_locked"] if locked else TEXT["placeholder"],
                disabled=locked,
            )
            if hasattr(st, "link_button"):
                st.link_button(TEXT["agent_portal"], AGENT_PORTAL_URL)
            else:
                st.markdown(
                    f"<a href='{AGENT_PORTAL_URL}' target='_blank'>{TEXT['agent_portal']}</a>",
                    unsafe_allow_html=True,
                )

    if prompt:
        send_question(prompt)
        st.rerun()


main()
