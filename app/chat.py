import html as html_lib
import hmac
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

st.set_page_config(
    page_title="فهيم",
    page_icon="💜",
    layout="wide",
    initial_sidebar_state="collapsed",
)

try:
    if os.getenv("USE_MOCK_LLM", "0") == "1":
        from app.mocks import answer
    else:
        from core.llm import answer
    from core.tickets import close_ticket, create_ticket, get_ticket, list_tickets, reply_ticket
except ImportError as e:
    st.error(f"ملف ناقص: {e.name}. لو core/llm.py لسه مش موجود خلّي USE_MOCK_LLM=1 في ملف .env")
    st.stop()

try:  # محتاجة tickets.py الجديد (ردود + رسائل العميل جوه التذكرة)
    from core.tickets import append_message
except ImportError:
    append_message = None

ss = st.session_state

CHAT = {
    "title": "محادثة مع فهيم",
    "online": "متصل",
    "new": "جديدة",
    "greeting": "أهلًا بيك! 👋 أنا فهيم، مساعدك الذكي. إزاي أقدر أساعدك النهارده؟",
    "placeholder": "اكتب رسالتك هنا...",
    "placeholder_locked": "التذكرة اتقفلت — ابدأ محادثة جديدة",
    "placeholder_ticket": "اكتب رسالتك للموظف...",
    "typing": "بنجهّز الرد...",
    "other_reply": "تمام، اكتب مشكلتك هنا بالتفصيل وهساعدك بأقصى سرعة 💙",
    "escalate": "هنحوّلك لخدمة العملاء عشان نقدر نساعدك بشكل أفضل.",
    "resolved_btn": "اتحلت مشكلتي ✓",
    "help_btn": "لسه محتاج مساعدة",
    "human": "اطلب موظف خدمة العملاء",
    "refresh": "تحديث حالة التذكرة",
    "err_send": "مش قادر أبعت الرسالة، جرب تاني.",
    "retry": "حاول تاني",
    "talk": "كلّم خدمة العملاء",
    "ticket_title": "تم إنشاء طلب دعم",
    "ticket_no": "رقم التذكرة",
    "agent": "خدمة العملاء",
    "source": "المصدر",
    "faq": "الأسئلة الشائعة – السؤال رقم",
    "helpful": "هل ساعدك هذا الرد؟",
    "err_answer": "معلش، مقدرناش نجيب إجابة دلوقتي. جرّب تاني، أو كلّم خدمة العملاء مباشرة.",
    "err_ticket": "حصلت مشكلة وإحنا بنحوّلك لخدمة العملاء. محادثتك محفوظة، جرّب تاني بعد لحظات.",
    "err_poll": "مقدرناش نتابع حالة التذكرة دلوقتي. جرّب تاني بعد شوية.",
    "no_reply": "لسه مفيش رد جديد على تذكرتك. تقدر تحدث الحالة بعد شوية.",
    "spin_ticket": "بنجهّز طلب الدعم...",
    "spin_poll": "بنشوف حالة تذكرتك...",
    "done_t": "سعداء إننا قدرنا نساعدك! 💚",
    "done_p": "تم إنهاء المحادثة بنجاح.",
    "again": "ابدأ محادثة جديدة",
    "disclaimer": "ممكن بعض الإجابات تكون غير دقيقة. لو سؤالك معقد أو الإجابة مش صحيحة، يُفضّل التواصل مع خدمة العملاء.",
}
SUGGESTIONS = ["إيه العروض الحالية؟", "إزاي أعرف رصيدي؟", "الراوتر باظ، الشركة مسؤولة؟", "مشكلة أخرى"]
OTHER_ISSUE = "مشكلة أخرى"

TICKET_STATES = {
    "waiting": ("قيد الانتظار", "wait", "تم إرسال طلبك لفريق خدمة العملاء، وهنبلغك أول ما يتم الرد."),
    "answered": ("تم الرد", "ok", "فريق خدمة العملاء رد على طلبك، تقدر تشوف الرد في المحادثة."),
    "closed": ("مغلقة", "ok", "تم إغلاق الطلب. شكرًا لتواصلك معنا."),
}

THEMES = {
    "light": {
        "bg": "#F5F3FB", "card": "#FFFFFF", "card2": "#F8F6FD", "border": "#E9E4F5",
        "text": "#1E1A33", "muted": "#6F6A8A", "primary": "#6C3FD1", "primary-d": "#5A32B4",
        "soft": "#EEE8FC", "bot": "#EFEBF9", "shadow": "0 6px 22px rgba(80,50,160,.08)",
    },
    "dark": {
        "bg": "#0F0C1A", "card": "#181327", "card2": "#1F1933", "border": "#2B2442",
        "text": "#EEEBFA", "muted": "#A79FC6", "primary": "#8B63F0", "primary-d": "#7448E0",
        "soft": "#2A2145", "bot": "#241D3B", "shadow": "0 6px 24px rgba(0,0,0,.4)",
    },
}

AGENT = {
    "title": "التذاكر",
    "open_count": "مفتوحة",
    "all": "الكل",
    "open": "مفتوحة",
    "closed": "مقفولة",
    "empty": "مفيش تذاكر في الحالة دي.",
    "pick": "اختاري تذكرة من القايمة.",
    "login_t": "دخول الموظف",
    "login_p": "اكتب كلمة المرور علشان تشوف تذاكر العملاء.",
    "login_btn": "دخول",
    "login_ph": "كلمة المرور",
    "no_pass": "متغير AGENT_PASSWORD مش متحط في ملف .env",
    "bad_pass": "كلمة المرور غلط، جرّبي تاني.",
    "ticket": "التذكرة",
    "reason": "سبب التحويل",
    "close": "قفل التذكرة",
    "reply_ph": "اكتبي ردك للعميل...",
    "closed_ph": "التذكرة مقفولة",
    "sent": "تم إرسال الرد للعميل.",
    "closed_ok": "تم قفل التذكرة.",
    "err_list": "مقدرناش نجيب التذاكر دلوقتي. جرّبي تحدّثي الصفحة بعد شوية.",
    "err_action": "حصلت مشكلة ومقدرناش ننفذ الطلب. جرّبي تاني.",
    "closed_at": "اتقفلت في",
    "refresh": "تحديث",
    "logout": "تسجيل خروج",
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Cairo:wght@400;500;600;700;800&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
:root{ --green:#1FA971; --orange:#F2994A; --red:#E5484D; }
.stApp, .stApp div, .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp button, .stApp textarea, .stApp input{
  font-family:'Cairo','Plus Jakarta Sans',sans-serif; }
.stApp{ background:var(--bg) !important; color:var(--text) !important; direction:rtl; }
[data-testid="stAppViewContainer"]{
  background:radial-gradient(640px 440px at 12% 60%, rgba(108,63,209,.16), transparent 70%),
             radial-gradient(520px 380px at 92% 6%, rgba(139,99,240,.12), transparent 70%), var(--bg) !important;
  background-attachment:fixed; color:var(--text) !important; }
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], footer, #MainMenu,
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]{ display:none !important; }
.block-container{ max-width:1180px !important; margin:0 auto !important; padding:18px 24px 28px !important; }
[data-testid="stMarkdownContainer"]{ text-align:start; }
[data-testid="stMarkdownContainer"] p{ margin:0; }
.stElementContainer:has(iframe), .stElementContainer:has(style){ position:absolute; height:0; margin:0; overflow:visible; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:14px; }
.arr{ transform:scaleX(-1); }

.st-key-top [data-testid="stHorizontalBlock"]{ flex-wrap:nowrap !important; gap:10px !important; align-items:center; }
.st-key-top [data-testid="stColumn"]{ min-width:0 !important; }
.st-key-top .stButton button{ min-height:42px; height:42px; border-radius:14px; background:var(--card); border:1px solid var(--border);
  color:var(--text); font-weight:700; font-size:14px; padding:0 14px; box-shadow:var(--shadow); }
.st-key-top .stButton button:hover{ border-color:var(--primary); color:var(--primary); background:var(--card); }
.st-key-view_customer_on button, .st-key-view_agent_on button{ background:var(--primary) !important; border-color:var(--primary) !important; color:#fff !important; }
.st-key-btn_theme button{ padding:0; }

.robot-stage{ position:relative; display:flex; align-items:center; justify-content:center; padding:10px 0; }
.robot-stage::before{ content:""; position:absolute; width:min(430px,92%); aspect-ratio:1; border-radius:50%;
  background:radial-gradient(circle at 50% 45%, rgba(108,63,209,.30), rgba(108,63,209,.07) 58%, transparent 72%); }
.robot-stage .robot{ position:relative; width:min(480px,100%); height:auto; filter:drop-shadow(0 18px 24px rgba(60,30,130,.28)); }

.stButton{ width:100%; }
.stElementContainer:has(> .stButton){ width:100% !important; }
.stButton button{ width:100%; min-height:46px; border-radius:12px; font-weight:600; font-size:14.5px;
  border:1.5px solid var(--primary); background:var(--card); color:var(--primary); transition:all .15s; }
.stButton button p, .stButton button span{ color:inherit !important; }
.stButton button:hover{ background:var(--soft); border-color:var(--primary); color:var(--primary); }
.st-key-resolve button{ background:var(--green); border-color:var(--green); color:#fff; }
.st-key-resolve button:hover{ background:#198a5c; border-color:#198a5c; color:#fff; }
.st-key-refresh button, .st-key-again button, .st-key-retry_answer button, .st-key-retry_ticket button{ background:var(--primary); color:#fff; }
.st-key-refresh button:hover, .st-key-again button:hover, .st-key-retry_answer button:hover, .st-key-retry_ticket button:hover{ background:var(--primary-d); color:#fff; }

.st-key-chat{ gap:0 !important; background:var(--card); border:1px solid var(--border); border-radius:22px; box-shadow:var(--shadow); overflow:hidden; direction:rtl; }
.st-key-chathead{ background:var(--primary); padding:14px 18px; }
.st-key-chathead [data-testid="stHorizontalBlock"]{ flex-wrap:nowrap !important; gap:8px !important; }
.st-key-chathead [data-testid="stColumn"]{ min-width:0 !important; }
.ch-t{ display:flex; align-items:center; gap:10px; color:#fff; }
.ch-t b{ font-size:16px; font-weight:700; color:#fff; }
.ch-on{ display:flex; align-items:center; gap:6px; font-size:12.5px; color:#E4DAFF; margin-inline-start:6px; }
.ch-on i{ width:8px; height:8px; border-radius:50%; background:#4ADE80; }
.st-key-newchat button{ min-height:36px; height:36px; width:auto; background:rgba(255,255,255,.14); color:#fff; border:1px solid rgba(255,255,255,.35); padding:0 12px; font-size:13px; }
.st-key-newchat button:hover{ background:rgba(255,255,255,.26); color:#fff; border-color:#fff; }
.st-key-msgs, .st-key-amsgs, .st-key-alistbody{ padding:16px 14px; background:var(--card); height:100% !important; }
div:has(> .st-key-msgs), div:has(> .st-key-amsgs){ height:calc(100vh - 250px) !important; min-height:400px; max-height:760px; }
div:has(> .st-key-alistbody){ height:calc(100vh - 340px) !important; min-height:330px; max-height:700px; }
.st-key-chips{ display:flex; flex-direction:row !important; flex-wrap:wrap; gap:8px; margin-top:6px; }
.st-key-chips > div, .st-key-chips .stElementContainer:has(> .stButton){ width:auto !important; flex:0 0 auto; }
.st-key-chips .stButton{ width:auto; }
.st-key-chips .stButton button{ width:auto; min-height:38px; padding:0 16px; border-radius:999px; background:var(--soft); border:1px solid var(--border); color:var(--primary); font-size:13.5px; }
.st-key-chips .stButton button:hover{ background:var(--primary); color:#fff; }

[data-testid="stChatMessage"]{ background:transparent !important; padding:0 !important; gap:10px !important; width:fit-content; max-width:92%; margin-bottom:8px; align-items:flex-start; }
[data-testid="stChatMessage"]:has(.mk-user){ margin-left:auto; margin-right:0; flex-direction:row; }
[data-testid="stChatMessage"]:has(.mk-bot), [data-testid="stChatMessage"]:has(.mk-agent){ margin-right:auto; margin-left:0; flex-direction:row-reverse; }
[data-testid^="stChatMessageAvatar"] *{ color:inherit !important; fill:currentColor; }
[data-testid^="stChatMessageAvatar"]{ width:34px !important; height:34px !important; border-radius:50% !important; background:var(--soft) !important; color:var(--primary) !important; flex:none; }
[data-testid="stChatMessage"]:has(.mk-user) [data-testid^="stChatMessageAvatar"]{ background:var(--primary) !important; color:#fff !important; }
[data-testid="stChatMessage"]:has(.mk-agent) [data-testid^="stChatMessageAvatar"]{ background:rgba(31,169,113,.16) !important; color:var(--green) !important; }
[data-testid="stChatMessageContent"]{ padding:10px 14px; line-height:1.8; font-size:14.5px; max-width:100%; border:none; background:var(--bot); color:var(--text); border-radius:4px 16px 16px 16px; }
[data-testid="stChatMessage"]:has(.mk-agent) [data-testid="stChatMessageContent"]{ background:var(--card); border:1px solid rgba(31,169,113,.45); border-inline-start:4px solid var(--green); }
[data-testid="stChatMessage"]:has(.mk-user) [data-testid="stChatMessageContent"]{ background:var(--primary); color:#fff; border-radius:16px 4px 16px 16px; }
[data-testid="stChatMessageContent"] p, [data-testid="stChatMessageContent"] li{ color:inherit !important; margin:0 0 4px; text-align:right; }
[data-testid="stChatMessageContent"] ol, [data-testid="stChatMessageContent"] ul{ padding-right:22px; padding-left:0; margin:4px 0 6px; }
[data-testid="stChatMessageContent"] li{ margin:0; line-height:1.7; }
[data-testid="stChatMessageContent"] li p{ margin:0; }
[data-testid="stChatMessageContent"] [data-testid="stVerticalBlock"]{ gap:0 !important; }
.meta{ font-size:11.5px; color:var(--muted); margin-top:6px; line-height:1.4; }
.disclaimer{ display:block; font-size:11px; color:var(--muted); opacity:.85; text-align:center; line-height:18px; margin:8px 0 16px; padding-top:7px; border-top:1px dashed var(--border); }
[data-testid="stChatMessage"]:has(.mk-user) .meta{ color:rgba(255,255,255,.8); }
.src{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; background:var(--card); border:1px solid var(--border); border-radius:10px; padding:7px 10px; margin-top:10px; font-size:12.5px; color:var(--muted); }
.src b{ color:var(--text); font-weight:700; }
.src span{ color:var(--primary); font-weight:600; }
.who{ display:block; font-size:12.5px; font-weight:700; color:var(--green); line-height:1.8; margin-bottom:4px; }
.typing{ display:inline-flex; gap:5px; padding:8px 2px; }
.typing span{ width:8px; height:8px; border-radius:50%; background:var(--primary); opacity:.3; animation:blink 1.2s infinite; }
.typing span:nth-child(2){ animation-delay:.2s; } .typing span:nth-child(3){ animation-delay:.4s; }
@keyframes blink{ 0%,80%,100%{opacity:.25} 40%{opacity:1} }
.helpful{ text-align:center; font-size:12.5px; color:var(--muted); margin:8px 0 6px; }

.ticket{ background:var(--card2); border:1px solid var(--border); border-inline-start:5px solid var(--orange); border-radius:16px; padding:14px 16px; margin:8px 0 10px; }
.ticket.ok{ border-inline-start-color:var(--green); }
.t-top{ display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
.t-title{ font-weight:700; color:var(--text); font-size:15px; }
.t-no{ color:var(--text); font-size:13.5px; margin:6px 0 2px; font-weight:600; }
.t-desc{ color:var(--muted); font-size:13.5px; line-height:1.7; }
.badge{ font-size:12px; font-weight:700; padding:3px 12px; border-radius:999px; }
.badge.wait{ background:rgba(242,153,74,.2); color:#D9801F; }
.badge.ok{ background:rgba(31,169,113,.18); color:var(--green); }
.notice{ display:flex; gap:10px; align-items:flex-start; background:rgba(242,153,74,.14); border:1px solid rgba(242,153,74,.4); color:var(--text); border-radius:14px; padding:11px 13px; margin:8px 0 10px; font-size:13.5px; line-height:1.7; }
.resolved{ text-align:center; padding:40px 12px 16px; }
.resolved h3{ color:var(--green); font-size:21px; margin:12px 0 4px; }
.resolved p{ color:var(--muted); font-size:14px; text-align:center; }

.st-key-chatfoot{ padding:10px 14px 10px; border-top:1px solid var(--border); background:var(--card); gap:6px !important; }
[data-testid="stChatInput"]{ background:var(--card2) !important; border:1.5px solid var(--border); border-radius:14px; }
[data-testid="stChatInput"] div{ background:transparent !important; border-color:transparent !important; box-shadow:none !important; }
[data-testid="stChatInput"]:focus-within{ border-color:var(--primary) !important; box-shadow:0 0 0 3px rgba(108,63,209,.18); }
[data-testid="stChatInput"] textarea{ direction:rtl; text-align:right; color:var(--text) !important; font-size:14.5px; background:transparent !important; }
[data-testid="stChatInput"] textarea::placeholder{ color:var(--muted) !important; }
[data-testid="stChatInput"] button{ background:var(--primary) !important; color:#fff !important; border-radius:10px; }
[data-testid="stChatInput"] button svg{ transform:scaleX(-1); }
.st-key-human .stButton button{ border:none; background:transparent; min-height:32px; font-size:13px; color:var(--primary); }
.st-key-human .stButton button:hover{ background:transparent; text-decoration:underline; }


.notice.ok{ background:rgba(31,169,113,.13); border-color:rgba(31,169,113,.4); }
.st-key-alist, .st-key-adetail, .st-key-login{ gap:0 !important; background:var(--card); border:1px solid var(--border); border-radius:22px; box-shadow:var(--shadow); overflow:hidden; }
.st-key-alisthead, .st-key-adetailhead{ background:var(--primary); padding:14px 18px; }
.st-key-alisthead [data-testid="stHorizontalBlock"], .st-key-adetailhead [data-testid="stHorizontalBlock"]{ flex-wrap:nowrap !important; gap:8px !important; }
.st-key-alisthead [data-testid="stColumn"], .st-key-adetailhead [data-testid="stColumn"]{ min-width:0 !important; }
.st-key-alisthead .stButton button, .st-key-adetailhead .stButton button{ min-height:36px; height:36px; width:auto; background:rgba(255,255,255,.14); color:#fff; border:1px solid rgba(255,255,255,.35); padding:0 10px; font-size:13px; }
.st-key-alisthead .stButton button:hover, .st-key-adetailhead .stButton button:hover{ background:rgba(255,255,255,.26); color:#fff; border-color:#fff; }
.al-count{ font-size:12px; font-weight:700; background:rgba(255,255,255,.2); color:#fff; padding:2px 10px; border-radius:999px; }
.ad-sub{ color:#E4DAFF; font-size:12.5px; margin-top:6px; line-height:1.6; }
.st-key-afilter{ padding:12px 14px 4px; background:var(--card); }
.st-key-afilter [data-testid="stHorizontalBlock"]{ flex-wrap:nowrap !important; gap:8px !important; }
.st-key-afilter [data-testid="stColumn"]{ min-width:0 !important; }
.st-key-afilter .stButton button{ min-height:36px; border-radius:999px; font-size:13px; padding:0 6px; background:var(--soft); border:1px solid var(--border); color:var(--primary); }
[class*="st-key-flt_on_"] button{ background:var(--primary) !important; border-color:var(--primary) !important; color:#fff !important; }
.st-key-alistbody{ padding:10px 14px 14px; }
.st-key-alistbody .stButton button{ justify-content:flex-start; min-height:52px; border-radius:14px; background:var(--card2); border:1px solid var(--border); color:var(--text); font-weight:500; font-size:13.5px; padding:6px 12px; }
.st-key-alistbody .stButton button p{ white-space:nowrap; overflow:hidden; text-overflow:ellipsis; text-align:start; }
.st-key-alistbody .stButton button:hover{ border-color:var(--primary); background:var(--soft); color:var(--text); }
[class*="st-key-tk_on_"] button{ background:var(--soft) !important; border-color:var(--primary) !important; box-shadow:0 0 0 2px rgba(108,63,209,.18); }
.st-key-adetailfoot{ padding:10px 14px; border-top:1px solid var(--border); background:var(--card); }
.empty{ text-align:center; color:var(--muted); font-size:14px; padding:46px 10px; }
.st-key-login{ max-width:430px; margin:36px auto; padding:34px 28px 26px; text-align:center; }
.login-ic{ width:64px; height:64px; margin:0 auto 12px; border-radius:20px; background:var(--soft); color:var(--primary); display:flex; align-items:center; justify-content:center; }
.st-key-login h3{ color:var(--text); font-size:21px; padding:0; margin:0 0 4px; }
.st-key-login p{ color:var(--muted); font-size:14px; margin-bottom:16px; text-align:center; }
[data-testid="stForm"]{ border:none !important; padding:0 !important; }
[data-baseweb="input"], [data-baseweb="base-input"]{ background:var(--card2) !important; border-radius:12px !important; border-color:var(--border) !important; }
[data-baseweb="input"] input{ color:var(--text) !important; background:transparent !important; text-align:right; }
[data-testid="stFormSubmitButton"] button{ width:100%; min-height:46px; border-radius:12px; background:var(--primary); border:none; color:#fff; font-weight:700; }
[data-testid="stFormSubmitButton"] button:hover{ background:var(--primary-d); color:#fff; }
[data-testid="stFormSubmitButton"] button p{ color:#fff !important; }

@media (max-width:900px){
  .block-container{ padding:12px 12px 24px !important; }
  [data-testid="stHorizontalBlock"]:has(.st-key-chat), [data-testid="stHorizontalBlock"]:has(.st-key-alist){ flex-wrap:wrap !important; }
  [data-testid="stHorizontalBlock"]:has(.st-key-chat) > [data-testid="stColumn"],
  [data-testid="stHorizontalBlock"]:has(.st-key-alist) > [data-testid="stColumn"]{ flex:1 1 100% !important; width:100% !important; min-width:100% !important; }
  [data-testid="stColumn"]:has(.robot-stage){ display:none; }
  div:has(> .st-key-msgs), div:has(> .st-key-amsgs){ height:calc(100vh - 210px) !important; min-height:380px; }
  div:has(> .st-key-alistbody){ height:300px !important; min-height:0; }
  .st-key-top .stButton button{ padding:0 10px; font-size:13px; }
}
</style>
"""


def ico(name, size=20, sw=1.8):
    paths = {
        "headset": '<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="2"/><rect x="17" y="14" width="4" height="6" rx="2"/><path d="M19 20c0 1.4-2 2-5 2"/>',
        "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h5v-6h4v6h5V10"/>',
        "chat": '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z"/>',
        "book": '<path d="M4 5a2 2 0 0 1 2-2h6v16H6a2 2 0 0 0-2 2z"/><path d="M20 5a2 2 0 0 0-2-2h-6v16h6a2 2 0 0 1 2 2z"/>',
        "bars": '<path d="M5 20V10M12 20V4M19 20v-7"/>',
        "gear": '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/>',
        "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9a2.5 2.5 0 1 1 3.6 2.2c-.7.4-1.1 1-1.1 1.8"/><circle cx="12" cy="17" r=".6"/>',
        "check": '<path d="M5 12l5 5L20 7"/>',
        "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c0-3.5 3-6 6.5-6s6.5 2.5 6.5 6"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M18 14c2.2.7 3.5 2.6 3.5 6"/>',
        "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
        "search": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
        "bell": '<path d="M6 9a6 6 0 0 1 12 0c0 6 2.5 7.5 2.5 7.5h-17S6 15 6 9z"/><path d="M10 20a2 2 0 0 0 4 0"/>',
        "chev": '<path d="M6 9l6 6 6-6"/>',
        "arrow": '<path d="M5 12h14M13 6l6 6-6 6"/>',
        "doc": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/>',
        "star": '<path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z"/>',
        "layers": '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/><path d="M3 17.5l9 5 9-5"/>',
        "branch": '<circle cx="6" cy="5" r="2.5"/><circle cx="6" cy="19" r="2.5"/><circle cx="18" cy="12" r="2.5"/><path d="M6 7.5v9M6 12h9.5"/>',
        "bulb": '<path d="M9 18h6M10 21h4"/><path d="M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.3 1 2.1h5c0-.8.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
        "db": '<ellipse cx="12" cy="6" rx="8" ry="3"/><path d="M4 6v6c0 1.7 3.6 3 8 3s8-1.3 8-3V6"/><path d="M4 12v6c0 1.7 3.6 3 8 3s8-1.3 8-3v-6"/>',
        "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><circle cx="12" cy="7.8" r=".6"/>',
    }
    cls = ' class="arr"' if name == "arrow" else ""
    return (f'<svg{cls} viewBox="0 0 24 24" width="{size}" height="{size}" fill="none" stroke="currentColor" '
            f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{paths[name]}</svg>')


ROBOT = (
    '<svg class="robot" viewBox="0 0 300 240" aria-hidden="true">'
    '<ellipse cx="140" cy="226" rx="74" ry="8" fill="#2a1b5e" opacity=".14"/>'
    '<rect x="94" y="136" width="112" height="86" rx="40" fill="#fff"/>'
    '<rect x="94" y="136" width="112" height="86" rx="40" fill="none" stroke="#DCD0F7" stroke-width="2"/>'
    '<circle cx="150" cy="176" r="21" fill="#7B4FE0"/>'
    '<path d="M141 169h18a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3h-9l-5 4v-4a3 3 0 0 1-4-3v-8a3 3 0 0 1 3-3z" fill="#fff"/>'
    '<circle cx="145.5" cy="176" r="1.7" fill="#7B4FE0"/><circle cx="150.5" cy="176" r="1.7" fill="#7B4FE0"/><circle cx="155.5" cy="176" r="1.7" fill="#7B4FE0"/>'
    '<rect x="70" y="146" width="26" height="58" rx="13" fill="#fff" stroke="#DCD0F7" stroke-width="2"/>'
    '<g transform="translate(24 0) rotate(-28 218 164)"><rect x="205" y="116" width="26" height="62" rx="13" fill="#fff" stroke="#DCD0F7" stroke-width="2"/></g>'
    '<g transform="translate(268 92) rotate(-14)"><rect x="-13" y="-16" width="26" height="30" rx="11" fill="#5B3FB5"/>'
    '<rect x="-14" y="-28" width="7" height="18" rx="3.5" fill="#5B3FB5"/><rect x="-5" y="-31" width="7" height="20" rx="3.5" fill="#5B3FB5"/>'
    '<rect x="4" y="-28" width="7" height="18" rx="3.5" fill="#5B3FB5"/></g>'
    '<rect x="76" y="38" width="148" height="104" rx="46" fill="#fff"/>'
    '<rect x="76" y="38" width="148" height="104" rx="46" fill="none" stroke="#DCD0F7" stroke-width="2"/>'
    '<path d="M92 66c4-24 112-24 116 0" fill="none" stroke="#7B4FE0" stroke-width="9" stroke-linecap="round"/>'
    '<rect x="60" y="70" width="28" height="48" rx="14" fill="#7B4FE0"/><rect x="212" y="70" width="28" height="48" rx="14" fill="#7B4FE0"/>'
    '<rect x="94" y="62" width="112" height="64" rx="28" fill="#1B1340"/>'
    '<rect x="120" y="82" width="15" height="24" rx="7.5" fill="#C3AEFF"/><rect x="165" y="82" width="15" height="24" rx="7.5" fill="#C3AEFF"/>'
    '<path d="M140 112q10 8 20 0" fill="none" stroke="#C3AEFF" stroke-width="3.5" stroke-linecap="round"/>'
    '<path d="M60 40l-10-10M72 30l-5-13M84 26l1-14" stroke="#7B4FE0" stroke-width="4" stroke-linecap="round"/></svg>'
)


def H(s):
    return "".join(line.strip() for line in s.strip().splitlines())


def esc(x):
    return html_lib.escape(str(x))


def init_prefs():
    qp = st.query_params
    if "theme" not in ss:
        ss.theme = qp.get("theme") if qp.get("theme") in THEMES else "light"
    if "view" not in ss:
        ss.view = qp.get("view") if qp.get("view") in ("customer", "agent") else "customer"
    ss.setdefault("agent_ok", False)
    ss.setdefault("agent_bad", False)
    ss.setdefault("a_filter", "open")
    ss.setdefault("a_sel", None)
    ss.setdefault("a_note", None)


def set_view(name):
    ss.view = name
    st.query_params["view"] = name


def toggle_theme():
    ss.theme = "dark" if ss.theme == "light" else "light"
    st.query_params["theme"] = ss.theme


def now():
    return datetime.now().strftime("%H:%M")


def reset_chat():
    ss.messages = []
    ss.ticket_id = None
    ss.ticket_status = None
    ss.agent_seen = ""
    ss.resolved = False
    ss.pending = None
    ss.error = None
    ss.notice = None
    ss.greet_time = now()


def add(kind, content, sources=None, actions=True):
    ss.messages.append({"kind": kind, "content": content, "time": now(), "sources": list(sources or []), "actions": actions})


def role_of(kind):
    return "user" if kind == "user" else "assistant"


def submit(text):
    text = (text or "").strip()
    if not text or ss.ticket_id or ss.pending or ss.resolved:
        return
    ss.error = ss.notice = None
    add("user", text)
    if text == OTHER_ISSUE:
        add("bot", CHAT["other_reply"], actions=False)
        return
    ss.pending = {"type": "answer", "text": text}


def request_help():
    if ss.ticket_id or ss.pending:
        return
    ss.error = ss.notice = None
    add("user", CHAT["help_btn"])
    ss.pending = {"type": "escalate", "reason": "العميل ضغط لسه محتاج مساعدة"}


def resolve():
    ss.resolved = True
    if ss.ticket_id:
        try:
            t = get_ticket(ss.ticket_id)
            if t and t.get("status") == "open":
                close_ticket(ss.ticket_id)
        except Exception:
            pass


def retry_answer():
    last_user = next((m["content"] for m in reversed(ss.messages) if m["kind"] == "user"), "")
    ss.error = None
    ss.pending = {"type": "answer", "text": last_user}


def talk_to_agent():
    ss.error = None
    ss.pending = {"type": "escalate", "reason": "تعذّر الحصول على رد آلي"}


def retry_ticket():
    reason = (ss.error or {}).get("reason", "")
    ss.error = None
    ss.pending = {"type": "escalate", "reason": reason}


def source_label(src):
    m = re.search(r"(\d+)", str(src))
    return f"{CHAT['faq']} {int(m.group(1)):02d}" if m else str(src)


def history_for_llm():
    return [{"role": role_of(m["kind"]), "content": m["content"]} for m in ss.messages[:-1] if m["kind"] in ("user", "bot")]


def process_answer(text):
    with st.chat_message("assistant", avatar=AVATARS["bot"]):
        st.markdown(
            f'<span class="mk mk-bot"></span><div class="typing"><span></span><span></span><span></span></div>'
            f'<div class="meta">{CHAT["typing"]}</div>',
            unsafe_allow_html=True,
        )
        try:
            res = answer(text, history_for_llm())
            if not isinstance(res, dict):
                raise ValueError("bad result")
        except Exception:
            res = None
    ss.pending = None
    if res is None:
        ss.error = {"kind": "answer"}
        return
    reply = (res.get("answer") or "").strip()
    if res.get("needs_human"):
        if reply:
            add("bot", reply, res.get("sources"), actions=False)
        ss.pending = {"type": "escalate", "reason": res.get("reason") or "needs_human"}
    elif reply:
        add("bot", reply, res.get("sources"))
    else:
        ss.error = {"kind": "answer"}


def process_escalate(reason):
    conversation = [
        {"role": role_of(m["kind"]), "content": m["content"], "time": m["time"]}
        for m in ss.messages if m["kind"] in ("user", "bot")
    ]
    with st.spinner(CHAT["spin_ticket"]):
        try:
            tid = create_ticket(conversation, reason)
            if not tid:
                raise ValueError("empty id")
        except Exception:
            tid = None
    ss.pending = None
    if tid is None:
        ss.error = {"kind": "ticket", "reason": reason}
        return
    ss.ticket_id, ss.ticket_status, ss.agent_seen = str(tid), "waiting", ""
    add("bot", CHAT["escalate"], actions=False)
    add("ticket", ss.ticket_id)


def send_ticket_message(text):
    """رسالة العميل وهو جوه تذكرة مفتوحة — بتتضاف لمحادثة التذكرة نفسها."""
    text = (text or "").strip()
    if not text or not ss.ticket_id:
        return
    if append_message is None:
        ss.error = {"kind": "send"}
        return
    try:
        append_message(ss.ticket_id, "user", text)
    except Exception:
        ss.error = {"kind": "send"}
        return
    ss.error = None
    ss.notice = None
    ss.messages.append({"kind": "user", "content": text, "time": now(), "sources": [], "actions": False})
    if ss.ticket_status != "closed":
        ss.ticket_status = "waiting"


def awaiting_agent(t):
    """آخر رسالة في التذكرة من مين؟ لو الموظف آخر واحد كتب، يبقى إحنا مش مستنيينه."""
    conv = t.get("conversation") or []
    if any((m.get("role") or "") == "agent" for m in conv):
        return (conv[-1].get("role") or "") != "agent"
    # تذاكر قديمة: الرد متسجل في replies بس ومش موجود في المحادثة
    return not ticket_replies(t)


def refresh_ticket():
    ss.notice = ss.error = None
    with st.spinner(CHAT["spin_poll"]):
        try:
            t = get_ticket(ss.ticket_id)
        except Exception:
            t = None
    if not isinstance(t, dict):
        ss.error = {"kind": "poll"}
        return
    replies = ticket_replies(t)
    closed = t.get("status") == "closed"
    # ss.agent_seen بقى عدد الردود اللي العميل شافها (مش نص آخر رد)
    shown = ss.agent_seen if isinstance(ss.agent_seen, int) else 0
    for r in replies[shown:]:
        text = (r.get("text") or "").strip()
        if text:
            ss.messages.append(
                {"kind": "agent", "content": text, "time": fmt_time(r.get("time")), "sources": [], "actions": False}
            )
    if len(replies) > shown:
        ss.agent_seen = len(replies)
    if closed:
        ss.ticket_status = "closed"
    elif awaiting_agent(t):
        # العميل هو اللي كتب آخر حاجة (أو لسه مفيش رد خالص) -> قيد الانتظار
        ss.ticket_status = "waiting"
        ss.notice = "no_reply"
    else:
        ss.ticket_status = "answered"


AVATARS = {"user": ":material/person:", "bot": ":material/smart_toy:", "agent": ":material/headset_mic:"}


def render_ticket(tid):
    label, cls, desc = TICKET_STATES.get(ss.ticket_status or "waiting", TICKET_STATES["waiting"])
    st.markdown(
        H(f"""<div class="ticket {'ok' if cls == 'ok' else ''}">
        <div class="t-top"><div class="t-title">🎫 {CHAT["ticket_title"]}</div><span class="badge {cls}">{label}</span></div>
        <div class="t-no">{CHAT["ticket_no"]}: #{esc(tid)}</div><div class="t-desc">{desc}</div></div>"""),
        unsafe_allow_html=True,
    )


def render_notice(text, icon="💬"):
    st.markdown(f'<div class="notice"><span>{icon}</span><span>{text}</span></div>', unsafe_allow_html=True)


def ticket_replies(t):
    """كل ردود الموظف على التذكرة بالترتيب، الأقدم الأول.

    بتشتغل مع النسختين: لو التذكرة فيها ليستة replies بنستخدمها،
    ولو قديمة وفيها رد واحد بس في agent_reply بنرجّعه كأنه أول رد.
    """
    reps = t.get("replies")
    reps = [r for r in reps if isinstance(r, dict)] if isinstance(reps, list) else []
    if not reps:
        old = (t.get("agent_reply") or "").strip()
        if old:
            reps = [{"text": old, "time": ""}]
    return reps


def render_message(m):
    kind = m["kind"]
    if kind == "ticket":
        render_ticket(m["content"])
        return
    with st.chat_message(role_of(kind), avatar=AVATARS[kind]):
        if kind == "agent":
            st.markdown(f'<div class="who">{CHAT["agent"]}</div>\n\n' + m["content"], unsafe_allow_html=True)
        else:
            st.markdown(m["content"])
        src = ""
        if m["sources"]:
            labels = "، ".join(esc(source_label(s)) for s in dict.fromkeys(m["sources"]))
            src = f'<div class="src">{ico("doc", 16)}<b>{CHAT["source"]}:</b><span>{labels}</span></div>'
        st.markdown(f'<span class="mk mk-{kind}"></span>{src}<div class="meta">{esc(m["time"])}</div>', unsafe_allow_html=True)


def render_greeting():
    with st.chat_message("assistant", avatar=AVATARS["bot"]):
        st.markdown(CHAT["greeting"])
        st.markdown(f'<span class="mk mk-bot"></span><div class="meta">{esc(ss.greet_time)}</div>', unsafe_allow_html=True)
    with st.container(key="chips"):
        for i, label in enumerate(SUGGESTIONS):
            st.button(label, key=f"chip{i}", on_click=submit, args=(label,))


def render_resolved():
    st.markdown(
        H(f"""<div class="resolved"><svg viewBox="0 0 64 64" width="64" height="64"><circle cx="32" cy="32" r="30" fill="rgba(31,169,113,.16)"/>
        <path d="M19 33l9 9 18-20" fill="none" stroke="#1FA971" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <h3>{CHAT["done_t"]}</h3><p>{CHAT["done_p"]}</p></div>"""),
        unsafe_allow_html=True,
    )
    st.button(CHAT["again"], key="again", on_click=reset_chat)


def render_actions():
    err = ss.error["kind"] if ss.error else None
    if err == "answer":
        render_notice(CHAT["err_answer"])
        c1, c2 = st.columns(2)
        c1.button(CHAT["retry"], key="retry_answer", on_click=retry_answer)
        c2.button(CHAT["talk"], key="help_err", on_click=talk_to_agent)
        return
    if err == "ticket":
        render_notice(CHAT["err_ticket"])
        st.button(CHAT["retry"], key="retry_ticket", on_click=retry_ticket)
        return
    if err == "send":
        render_notice(CHAT["err_send"])
        return
    if ss.ticket_id:
        if err == "poll":
            render_notice(CHAT["err_poll"])
        elif ss.notice == "no_reply":
            render_notice(CHAT["no_reply"], "⏳")
        if ss.ticket_status == "closed":
            st.button(CHAT["resolved_btn"], key="resolve", on_click=resolve)
            return
        label = CHAT["retry"] if err == "poll" else CHAT["refresh"]
        # العميل يقدر يقفل التذكرة في أي وقت، مش بس بعد رد الموظف
        c1, c2 = st.columns(2)
        if c1.button(label, key="refresh", icon=":material/refresh:"):
            refresh_ticket()
            st.rerun()
        if c2 is not None:
            c2.button(CHAT["resolved_btn"], key="resolve", on_click=resolve)
        return
    last = ss.messages[-1] if ss.messages else None
    if last and last["kind"] == "bot" and last.get("actions", True):
        st.markdown(f'<div class="helpful">{CHAT["helpful"]}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.button(CHAT["resolved_btn"], key="resolve", on_click=resolve)
        c2.button(CHAT["help_btn"], key="help", on_click=request_help)


def keep_scrolled(selector):
    script = (
        f"<script>const go=()=>{{const el=window.parent.document.querySelector('{selector}');"
        "if(el){el.scrollTop=el.scrollHeight}};go();setTimeout(go,120);setTimeout(go,400);"
        f"window.__k=\"{len(ss.messages)}-{ss.ticket_status}-{bool(ss.error)}-{ss.a_sel}-{ss.a_note}\";</script>"
    )
    if hasattr(st, "iframe"):
        st.iframe(script, height=1)
    else:
        components.html(script, height=0)


def render_chat():
    with st.container(key="chat"):
        head = st.container(key="chathead")
        body = st.container(height=470, key="msgs", border=False)
        foot = st.container(key="chatfoot")

        with head:
            c1, c2 = st.columns([3, 1.3], vertical_alignment="center")
            c1.markdown(
                H(f'<div class="ch-t">{ico("chat", 24)}<b>{CHAT["title"]}</b>'
                  f'<span class="ch-on"><i></i>{CHAT["online"]}</span></div>'),
                unsafe_allow_html=True,
            )
            c2.button(CHAT["new"], key="newchat", icon=":material/add_comment:", on_click=reset_chat)

        if not ss.resolved:
            ticket_open = bool(ss.ticket_id) and ss.ticket_status != "closed"
            with foot:
                st.markdown(f'<div class="disclaimer">{esc(CHAT["disclaimer"])}</div>', unsafe_allow_html=True)
                prompt = st.chat_input(
                    CHAT["placeholder_ticket"] if ticket_open
                    else (CHAT["placeholder_locked"] if ss.ticket_id else CHAT["placeholder"]),
                    disabled=bool(ss.ticket_id) and not ticket_open,
                    max_chars=500,
                )
                if not ss.ticket_id and not ss.pending and not ss.error:
                    st.button(CHAT["human"], key="human", icon=":material/support_agent:", on_click=request_help)
            if prompt and prompt.strip():
                if ticket_open:
                    send_ticket_message(prompt)
                else:
                    submit(prompt)
                st.rerun()

        with body:
            if ss.resolved:
                render_resolved()
                return
            if not ss.messages and not ss.pending:
                render_greeting()
            else:
                for m in ss.messages:
                    render_message(m)
            if ss.pending:
                p = ss.pending
                if p["type"] == "answer":
                    process_answer(p["text"])
                else:
                    process_escalate(p["reason"])
                st.rerun()
            render_actions()
            keep_scrolled(".st-key-msgs")


def render_topbar():
    with st.container(key="top"):
        c1, c2, c3, c4 = st.columns([1.6, 1.6, 6, 0.7], vertical_alignment="center")
        for col, name, label in ((c1, "customer", "واجهة العميل"), (c2, "agent", "واجهة الموظف")):
            on = "_on" if ss.view == name else ""
            col.button(label, key=f"view_{name}{on}", on_click=set_view, args=(name,))
        icon = ":material/dark_mode:" if ss.theme == "light" else ":material/light_mode:"
        c4.button(" ", key="btn_theme", icon=icon, on_click=toggle_theme, help="تبديل الوضع")


def customer_view():
    chat_col, robot_col = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with chat_col:
        render_chat()
    with robot_col:
        st.markdown(f'<div class="robot-stage">{ROBOT}</div>', unsafe_allow_html=True)


def fmt_time(iso):
    try:
        return datetime.fromisoformat(iso).astimezone().strftime("%d/%m %H:%M")
    except (TypeError, ValueError):
        return str(iso or "")[:16].replace("T", " ")


def set_filter(key):
    ss.a_filter = key
    ss.a_note = None


def pick_ticket(tid):
    ss.a_sel = tid
    ss.a_note = None


def agent_logout():
    ss.agent_ok = False


def close_selected():
    try:
        close_ticket(ss.a_sel)
        ss.a_note = ("ok", AGENT["closed_ok"])
    except Exception:
        ss.a_note = ("warn", AGENT["err_action"])


def agent_login():
    with st.container(key="login"):
        st.markdown(
            H(f'<div class="login-ic">{ico("headset", 30)}</div><h3>{AGENT["login_t"]}</h3><p>{AGENT["login_p"]}</p>'),
            unsafe_allow_html=True,
        )
        secret = os.getenv("AGENT_PASSWORD", "")
        if not secret:
            render_notice(AGENT["no_pass"])
            return
        with st.form("agent_form", border=False):
            typed = st.text_input(AGENT["login_ph"], type="password", placeholder=AGENT["login_ph"], label_visibility="collapsed")
            sent = st.form_submit_button(AGENT["login_btn"])
        if sent:
            if hmac.compare_digest(typed.encode(), secret.encode()):
                ss.agent_ok, ss.agent_bad = True, False
                st.rerun()
            ss.agent_bad = True
        if ss.agent_bad:
            render_notice(AGENT["bad_pass"])


def agent_list(items, n_open):
    with st.container(key="alist"):
        head = st.container(key="alisthead")
        filt = st.container(key="afilter")
        body = st.container(height=420, key="alistbody", border=False)
        with head:
            c1, c2, c3 = st.columns([3, 0.8, 0.8], vertical_alignment="center")
            c1.markdown(
                H(f'<div class="ch-t">{ico("chat", 24)}<b>{AGENT["title"]}</b><span class="al-count">{n_open} {AGENT["open_count"]}</span></div>'),
                unsafe_allow_html=True,
            )
            c2.button(" ", key="a_refresh", icon=":material/refresh:", help=AGENT["refresh"])
            c3.button(" ", key="a_logout", icon=":material/logout:", help=AGENT["logout"], on_click=agent_logout)
        with filt:
            cols = st.columns(3)
            for col, key in zip(cols, ("open", "closed", "all")):
                on = "flt_on_" if ss.a_filter == key else "flt_"
                col.button(AGENT[key], key=on + key, on_click=set_filter, args=(key,))
        with body:
            if not items:
                st.markdown(f'<div class="empty">{AGENT["empty"]}</div>', unsafe_allow_html=True)
            for t in items:
                dot = "🟢" if t.get("status") == "open" else "⚫"
                label = f'{dot} {t["ticket_id"]} · {fmt_time(t.get("created_at"))} · {t.get("reason") or ""}'
                prefix = "tk_on_" if t["ticket_id"] == ss.a_sel else "tk_"
                st.button(label, key=prefix + t["ticket_id"], on_click=pick_ticket, args=(t["ticket_id"],))


def agent_detail():
    with st.container(key="adetail"):
        head = st.container(key="adetailhead")
        body = st.container(height=470, key="amsgs", border=False)
        foot = st.container(key="adetailfoot")
        t = None
        if ss.a_sel:
            try:
                t = get_ticket(ss.a_sel)
            except Exception:
                t = None
        is_open = bool(t) and t.get("status") == "open"
        with foot:
            prompt = st.chat_input(AGENT["reply_ph"] if is_open else AGENT["closed_ph"], disabled=not is_open, max_chars=1000)
        if prompt and prompt.strip() and is_open:
            try:
                reply_ticket(ss.a_sel, prompt)
                ss.a_note = ("ok", AGENT["sent"])
            except Exception:
                ss.a_note = ("warn", AGENT["err_action"])
            st.rerun()
        with head:
            if t is None:
                st.markdown(f'<div class="ch-t">{ico("chat", 24)}<b>{AGENT["ticket"]}</b></div>', unsafe_allow_html=True)
            else:
                c1, c2 = st.columns([3, 1.4], vertical_alignment="center")
                badge = '<span class="badge wait">مفتوحة</span>' if is_open else '<span class="badge ok">مقفولة</span>'
                c1.markdown(
                    H(f'<div class="ch-t">{ico("chat", 24)}<b>{AGENT["ticket"]} {esc(t["ticket_id"])}</b>{badge}</div>'
                      f'<div class="ad-sub">{AGENT["reason"]}: {esc(t.get("reason") or "-")} · {fmt_time(t.get("created_at"))}</div>'),
                    unsafe_allow_html=True,
                )
                if is_open:
                    c2.button(AGENT["close"], key="aclose", icon=":material/check_circle:", on_click=close_selected)
        with body:
            if t is None:
                st.markdown(f'<div class="empty">{AGENT["pick"]}</div>', unsafe_allow_html=True)
                return
            conv = t.get("conversation") or []
            for m in conv:
                role = m.get("role")
                kind = "user" if role == "user" else ("agent" if role == "agent" else "bot")
                render_message({"kind": kind, "content": m.get("content", ""), "time": m.get("time", ""), "sources": []})
            # ردود قديمة اتسجلت في replies بس (قبل التعديل) — نعرضها لو مش موجودة في المحادثة
            already = {(m.get("content") or "").strip() for m in conv if m.get("role") == "agent"}
            for r in ticket_replies(t):
                if (r.get("text") or "").strip() not in already:
                    render_message(
                        {"kind": "agent", "content": r.get("text", ""), "time": fmt_time(r.get("time")), "sources": []}
                    )
            if t.get("status") == "closed":
                st.markdown(f'<div class="notice ok"><span>✅</span><span>{AGENT["closed_at"]} {fmt_time(t.get("closed_at"))}</span></div>', unsafe_allow_html=True)
            if ss.a_note:
                kind, text = ss.a_note
                st.markdown(f'<div class="notice {"ok" if kind == "ok" else ""}"><span>{"✅" if kind == "ok" else "💬"}</span><span>{text}</span></div>', unsafe_allow_html=True)
            keep_scrolled(".st-key-amsgs")


def agent_view():
    if not ss.agent_ok:
        agent_login()
        return
    status = None if ss.a_filter == "all" else ss.a_filter
    try:
        items = list_tickets(status)
        n_open = len(list_tickets("open"))
    except Exception:
        render_notice(AGENT["err_list"])
        return
    ids = [t["ticket_id"] for t in items]
    if ss.a_sel not in ids:
        ss.a_sel = ids[0] if ids else None
    left, right = st.columns([1, 1.7], gap="large")
    with left:
        agent_list(items, n_open)
    with right:
        agent_detail()


init_prefs()
if "messages" not in ss:
    reset_chat()

theme_vars = ";".join(f"--{k}:{v}" for k, v in THEMES[ss.theme].items())
st.markdown(f"<style>:root{{{theme_vars};color-scheme:{ss.theme}}}</style>", unsafe_allow_html=True)
st.markdown(CSS, unsafe_allow_html=True)

render_topbar()
if ss.view == "agent":
    agent_view()
else:
    customer_view()
