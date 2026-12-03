import html as html_lib
import json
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
    page_title="Fahiem",
    page_icon="💜",
    layout="wide",
    initial_sidebar_state="collapsed",
)

try:
    if os.getenv("USE_MOCK_LLM", "0") == "1":
        from app.mocks import answer
    else:
        from core.llm import answer
    from core.tickets import create_ticket, get_ticket, list_tickets, reply_ticket, close_ticket
except ImportError as e:
    st.error(f"ملف ناقص: {e.name}. لو core/llm.py لسه مش موجود خلّي USE_MOCK_LLM=1 في ملف .env")
    st.stop()

ss = st.session_state

TX = {
    "ar": {
        "brand": "فهيم", "tagline": "اسأل. واحصل على الإجابة.",
        "nav_dash": "لوحة التحكم", "nav_chat": "المحادثة", "nav_kb": "قاعدة المعرفة",
        "nav_an": "التحليلات", "nav_set": "الإعدادات", "nav_help": "المساعدة والدعم",
        "powered": "مدعوم بـ Groq", "powered_sub": "دعم أذكى. إجابات أسرع.",
        "user": "زائر", "user_ini": "ز",
        "search": "ابحث عن أي شيء...",
        "lang_btn": "EN", "lang_help": "English", "theme_help": "تبديل الوضع",
        "hero_t": "أهلاً بك في فهيم!", "hero_s": "مساعدك الذكي لخدمة العملاء",
        "hero_p": "احصل على إجابات فورية لأسئلتك من قاعدة المعرفة، أو تواصل مع فريق الدعم.",
        "hero_btn": "ابدأ محادثة",
        "kb_title": "تحليلات قاعدة المعرفة", "kb_sub": "رؤى من قاعدة الأسئلة الشائعة", "dataset": "البيانات الحالية",
        "c_total": "إجمالي الأسئلة الشائعة", "c_cats": "فئات الأسئلة", "c_alt": "أسئلة بديلة", "c_cov": "تغطية الإجابات",
        "cov_sub": "{a} من {b} سؤال",
        "by_cat": "الأسئلة حسب الفئة", "variations": "تنوّع الصياغات",
        "with_alt": "لها صياغات بديلة", "no_alt": "بدون صياغات بديلة", "donut_l": "بصياغات بديلة",
        "alt_line": "{n} صياغة بديلة عبر {m} سؤال",
        "insight": "أهم ملاحظة",
        "insight_txt": "«{a}» أكبر فئة في الأسئلة الشائعة ({an} سؤال، {ap}). و«{b}» أصغر فئة ({bn} سؤال، {bp}).",
        "foot": "مبني على {n} سجل من الأسئلة الشائعة · ليست تحليلات للمحادثات أو زمن الرد",

    },
    "en": {
        "brand": "Fahiem", "tagline": "Ask. Get Answer.",
        "nav_dash": "Dashboard", "nav_chat": "Chat", "nav_kb": "Knowledge Base",
        "nav_an": "Analytics", "nav_set": "Settings", "nav_help": "Help & Support",
        "powered": "Powered by Groq", "powered_sub": "Smarter Support. Faster Answers.",
        "user": "Guest", "user_ini": "G",
        "search": "Search for anything...",
        "lang_btn": "عربي", "lang_help": "العربية", "theme_help": "Toggle theme",
        "hero_t": "Welcome to Fahiem!", "hero_s": "Your AI Customer Support Assistant",
        "hero_p": "Get instant answers to your questions from our knowledge base, or talk to our support team.",
        "hero_btn": "Start a Chat",
        "kb_title": "Knowledge Base Analytics", "kb_sub": "Insights from your FAQ knowledge base", "dataset": "Current dataset",
        "c_total": "Total FAQs", "c_cats": "FAQ Categories", "c_alt": "Alternative Questions", "c_cov": "Answer Coverage",
        "cov_sub": "{a} of {b} FAQs",
        "by_cat": "FAQs by Category", "variations": "Question Variations",
        "with_alt": "With alternatives", "no_alt": "No alternatives", "donut_l": "With Alternatives",
        "alt_line": "{n} alternative phrasings across {m} FAQs",
        "insight": "Key Insight",
        "insight_txt": "{a} is the largest FAQ category ({an} entries, {ap}). {b} is the smallest ({bn} entries, {bp}).",
        "foot": "Based on {n} FAQ records · Not conversation or response-time analytics",
    },
}

SNAPSHOT = {
    "total": 117,
    "cats": [
        ("Landline", 25), ("Support & Contract Terms", 17), ("Mobile Data & Plans", 15), ("Postpaid & Bills", 15),
        ("Home Internet", 14), ("Mobile Lines", 13), ("Balance & Recharge", 13), ("Services", 5),
    ],
    "alt_total": 60,
    "alt_faqs": 20,
    "answered": 117,
}

CHAT = {
    "title": "محادثة مع فهيم",
    "online": "متصل",
    "new": "جديدة",
    "greeting": "أهلًا بيك! 👋 أنا فهيم، مساعدك الذكي. إزاي أقدر أساعدك النهارده؟",
    "placeholder": "اكتب رسالتك هنا...",
    "placeholder_locked": "تابع حالة التذكرة من فوق",
    "typing": "بنجهّز الرد...",
    "other_reply": "تمام، اكتب مشكلتك هنا بالتفصيل وهساعدك بأقصى سرعة 💙",
    "escalate": "هنحوّلك لخدمة العملاء عشان نقدر نساعدك بشكل أفضل.",
    "resolved_btn": "اتحلت مشكلتي ✓",
    "help_btn": "لسه محتاج مساعدة",
    "human": "اطلب موظف خدمة العملاء",
    "refresh": "تحديث حالة التذكرة",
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
}
SUGGESTIONS = ["الباقات والعروض", "الفواتير والرصيد", "مشاكل الإنترنت", "مشكلة أخرى"]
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
        "hero": "linear-gradient(120deg,#F1ECFF 0%,#E3D8FB 100%)",
        "sb1": "#2F1B6E", "sb2": "#1A0F3F", "track": "#EEE9F8",
    },
    "dark": {
        "bg": "#0F0C1A", "card": "#181327", "card2": "#1F1933", "border": "#2B2442",
        "text": "#EEEBFA", "muted": "#A79FC6", "primary": "#8B63F0", "primary-d": "#7448E0",
        "soft": "#2A2145", "bot": "#241D3B", "shadow": "0 6px 24px rgba(0,0,0,.4)",
        "hero": "linear-gradient(120deg,#2B2050 0%,#1E1741 100%)",
        "sb1": "#1B1040", "sb2": "#0B0719", "track": "#2A2342",
    },
}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&family=Cairo:wght@400;500;600;700&display=swap');
:root{ --green:#1FA971; --orange:#F2994A; --blue:#3B82F6; --red:#E5484D; --sbw:248px; }
.stApp, .stApp div, .stApp p, .stApp li, .stApp h1, .stApp h2, .stApp h3, .stApp button, .stApp textarea, .stApp input{
  font-family:'Plus Jakarta Sans','Cairo',sans-serif; }
.stApp, [data-testid="stAppViewContainer"]{ background:var(--bg) !important; color:var(--text) !important; }
header[data-testid="stHeader"], [data-testid="stToolbar"], [data-testid="stDecoration"], footer, #MainMenu,
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"]{ display:none !important; }
.block-container{ max-width:none !important; margin:0 !important; margin-inline-start:var(--sbw) !important;
  padding:22px 28px 30px !important; width:calc(100% - var(--sbw)) !important; box-sizing:border-box; }
[data-testid="stMarkdownContainer"]{ text-align:start; }
[data-testid="stMarkdownContainer"] p{ margin:0; }
.stElementContainer:has(iframe), .stElementContainer:has(style), .stElementContainer:has(.sb){ position:absolute; height:0; margin:0; overflow:visible; }
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"]{ gap:14px; }

.sb{ position:fixed; top:0; bottom:0; inset-inline-start:0; width:var(--sbw); z-index:50; display:flex; flex-direction:column;
  padding:22px 16px 16px; background:linear-gradient(180deg,var(--sb1),var(--sb2)); color:#fff;
  pointer-events:none; user-select:none; cursor:default; }
.sb-brand{ display:flex; align-items:center; gap:12px; padding:2px 8px 22px; border-bottom:1px solid rgba(255,255,255,.08); }
.sb-name{ font-size:24px; font-weight:800; line-height:1.1; }
.sb-tag{ font-size:12px; color:#C9BCEF; margin-top:2px; }
.sb-nav{ display:flex; flex-direction:column; gap:6px; margin-top:20px; }
.sb-item{ display:flex; align-items:center; gap:14px; padding:12px 14px; border-radius:12px; font-size:15px; font-weight:500; color:#D8CFF3; }
.sb-item.on{ background:#6C3FD1; color:#fff; font-weight:600; box-shadow:0 6px 16px rgba(108,63,209,.45); }
.sb-sep{ height:1px; background:rgba(255,255,255,.08); margin:12px 8px; }
.sb-card{ margin-top:auto; border:1px solid rgba(255,255,255,.12); background:rgba(255,255,255,.05); border-radius:16px;
  padding:18px 14px 14px; text-align:center; overflow:hidden; }
.sb-card b{ display:block; font-size:14px; margin:6px 0 2px; }
.sb-card span{ font-size:12px; color:#C9BCEF; }
.sb-user{ display:flex; align-items:center; gap:12px; padding:16px 8px 0; margin-top:14px; font-weight:600; }
.sb-av{ width:38px; height:38px; border-radius:50%; background:#7C52E6; display:flex; align-items:center; justify-content:center; font-weight:700; }
.sb-user svg:last-child{ margin-inline-start:auto; }

.st-key-top [data-testid="stHorizontalBlock"]{ flex-wrap:nowrap !important; gap:12px !important; align-items:center; }
.st-key-top [data-testid="stColumn"]{ min-width:0 !important; }
.st-key-top{ margin-bottom:8px; }
.search{ display:flex; align-items:center; gap:10px; height:48px; padding:0 18px; border-radius:16px; background:var(--card);
  border:1px solid var(--border); color:var(--muted); font-size:15px; user-select:none; }
.search kbd{ margin-inline-start:auto; font-family:inherit; font-size:12px; color:var(--muted); direction:ltr; }
.bell{ position:relative; width:44px; height:44px; display:flex; align-items:center; justify-content:center; color:var(--text); }
.bell i{ position:absolute; top:9px; inset-inline-end:11px; width:9px; height:9px; border-radius:50%; background:var(--red); border:2px solid var(--bg); }
.st-key-top .stButton button{ min-height:44px; height:44px; border-radius:14px; background:var(--card); border:1px solid var(--border);
  color:var(--text); font-weight:700; padding:0 10px; }
.st-key-top .stButton button:hover{ border-color:var(--primary); color:var(--primary); background:var(--card); }

.hero{ position:relative; display:flex; align-items:center; justify-content:space-between; gap:12px; overflow:hidden;
  background:var(--hero); border:1px solid var(--border); border-radius:24px; padding:30px 34px; min-height:218px; }
.hero h1, .hero h2, .kb-t h2, .resolved h3{ padding:0; }
.hero h1{ font-size:30px; font-weight:800; margin:0; color:var(--text); line-height:1.3; }
.hero h1 em{ font-style:normal; color:var(--primary); }
.hero h2{ font-size:19px; font-weight:700; margin:10px 0 8px; color:var(--text); }
.hero p{ color:var(--muted); font-size:15px; line-height:1.8; max-width:420px; margin:0 0 18px; }
.hero-btn{ display:inline-flex; align-items:center; gap:10px; background:var(--primary); color:#fff !important; text-decoration:none !important;
  font-weight:700; font-size:15px; padding:12px 22px; border-radius:12px; box-shadow:0 8px 18px rgba(108,63,209,.35); }
.robot{ width:250px; flex:none; }
.card{ background:var(--card); border:1px solid var(--border); border-radius:18px; box-shadow:var(--shadow); }
.kb-head{ display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; margin-top:20px; }
.kb-t{ display:flex; align-items:center; gap:14px; }
.kb-ic{ width:54px; height:54px; border-radius:16px; background:var(--soft); color:var(--primary); display:flex; align-items:center; justify-content:center; flex:none; }
.kb-t h2{ margin:0; font-size:23px; font-weight:800; color:var(--text); line-height:1.3; }
.kb-t p{ margin:2px 0 0; font-size:14px; color:var(--muted); }
.pill{ font-size:13.5px; padding:10px 16px; border:1px solid var(--border); background:var(--card); border-radius:14px; color:var(--text); display:flex; gap:10px; align-items:center; }
.kb-cards{ display:grid; grid-template-columns:repeat(4,1fr); gap:14px; margin-top:16px; }
.stat{ display:flex; align-items:center; gap:10px; padding:14px 12px; min-width:0; }
.stat-ic{ width:42px; height:42px; border-radius:12px; background:var(--soft); color:var(--primary); display:flex; align-items:center; justify-content:center; flex:none; }
.stat-v{ font-size:26px; font-weight:800; line-height:1.1; color:var(--text); }
.stat-l{ font-size:12.5px; color:var(--text); margin-top:2px; }
.stat-s{ font-size:12px; color:var(--muted); }
.stat.ok{ background:rgba(31,169,113,.1); border-color:rgba(31,169,113,.45); }
.stat.ok .stat-ic{ background:var(--green); color:#fff; }
.panels{ display:grid; grid-template-columns:1.35fr 1fr; gap:14px; margin-top:14px; }
.panel{ padding:18px 20px; }
.panel-h{ display:flex; align-items:center; gap:8px; margin-bottom:16px; }
.panel-h b{ display:flex; align-items:center; gap:10px; font-size:16px; color:var(--text); }
.panel-h b svg{ color:var(--primary); }
.hb{ display:grid; grid-template-columns:132px 1fr 84px; align-items:center; gap:10px; margin-bottom:15px; font-size:13px; }
.hb-l{ color:var(--text); font-weight:500; }
.hb-t{ height:18px; border-inline-start:1px solid var(--muted); }
.hb-t i{ display:block; height:100%; border-start-end-radius:6px; border-end-end-radius:6px; background:linear-gradient(90deg,var(--primary),#A68BF2); }
.hb-v{ direction:ltr; text-align:left; }
.hb-v b{ color:var(--text); font-weight:800; margin-right:6px; }
.hb-v span{ color:var(--muted); font-size:12.5px; }
.hb-ticks{ display:flex; justify-content:space-between; font-size:11px; color:var(--muted); border-top:1px solid var(--muted); padding-top:4px; }
.vr{ display:flex; align-items:center; justify-content:center; gap:24px; flex-wrap:wrap; margin:4px 0 18px; }
.vr svg{ width:170px; height:170px; flex:none; }
.vr text{ font-family:inherit; text-anchor:middle; }
.d-big{ font-size:22px; font-weight:800; fill:var(--primary); }
.d-sm{ font-size:10px; fill:var(--muted); }
.leg > div{ display:flex; gap:10px; align-items:flex-start; margin-bottom:14px; font-size:13.5px; color:var(--text); }
.leg i{ width:14px; height:14px; border-radius:50%; margin-top:5px; flex:none; }
.leg b{ display:block; font-weight:700; }
.vr-note{ display:flex; gap:10px; align-items:center; justify-content:center; padding:12px; background:var(--soft); border-radius:12px; color:var(--text); font-weight:600; font-size:13.5px; }
.vr-note svg{ color:var(--primary); flex:none; }
.insight{ display:flex; gap:18px; align-items:center; padding:18px 22px; margin-top:14px; background:var(--soft); border:1px solid var(--border); border-radius:18px; }
.insight > svg{ color:var(--primary); flex:none; }
.insight .vl{ width:1px; align-self:stretch; background:var(--border); }
.insight b{ display:block; color:var(--primary); font-size:16px; margin-bottom:2px; }
.insight p{ color:var(--text); font-size:14px; line-height:1.7; }
.kb-foot{ display:flex; gap:8px; align-items:center; color:var(--muted); font-size:12.5px; margin-top:14px; }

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
.st-key-msgs{ padding:16px 14px; background:var(--card); height:100% !important; }
div:has(> .st-key-msgs){ height:calc(100vh - 300px) !important; min-height:380px; }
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

@media (max-width:1180px){
  .kb-cards{ grid-template-columns:repeat(2,1fr); }
  .panels{ grid-template-columns:1fr; }
  [data-testid="stHorizontalBlock"]:has(.st-key-chat){ flex-wrap:wrap !important; }
  [data-testid="stHorizontalBlock"]:has(.st-key-chat) > [data-testid="stColumn"]{ flex:1 1 100% !important; width:100% !important; min-width:100% !important; }
  [data-testid="stColumn"]:has(.st-key-chat){ order:-1; }
}
@media (max-width:900px){
  .sb{ display:none; }
  .block-container{ margin-inline-start:0 !important; width:100% !important; padding:14px 12px 24px !important; }
  .hero{ padding:22px 20px; } .hero h1{ font-size:24px; } .robot{ display:none; }
  .search kbd{ display:none; }
  .kb-cards{ grid-template-columns:1fr; }
  .hb{ grid-template-columns:105px 1fr 78px; }
  .kb-t h2{ font-size:19px; }
  .insight{ flex-direction:column; align-items:flex-start; }
  .insight .vl{ display:none; }
  .st-key-top [data-testid="stColumn"]{ flex:0 0 auto !important; width:auto !important; min-width:44px !important; }
  .st-key-top [data-testid="stColumn"]:first-child{ flex:1 1 0 !important; min-width:0 !important; }
  .st-key-top .stButton button{ padding:0 8px; }
}
</style>
"""


def ico(name, size=20, sw=1.8):
    paths = {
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


LOGO = (
    '<svg viewBox="0 0 48 48" width="44" height="44"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1">'
    '<stop offset="0" stop-color="#9B6DFF"/><stop offset="1" stop-color="#5B2FC4"/></linearGradient></defs>'
    '<rect width="48" height="48" rx="14" fill="url(#lg)"/>'
    '<path d="M24 11c-7.2 0-13 4.7-13 10.6 0 3.3 1.8 6.2 4.6 8.2L14.5 37l6.2-3.4c1.1.2 2.2.3 3.3.3 7.2 0 13-4.7 13-10.6S31.2 11 24 11z" fill="#fff"/>'
    '<circle cx="19" cy="22" r="1.9" fill="#6C3FD1"/><circle cx="24" cy="22" r="1.9" fill="#6C3FD1"/><circle cx="29" cy="22" r="1.9" fill="#6C3FD1"/></svg>'
)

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


def tr(key):
    return TX[ss.lang][key]


def init_prefs():
    qp = st.query_params
    if "lang" not in ss:
        ss.lang = qp.get("lang") if qp.get("lang") in TX else "ar"
    if "theme" not in ss:
        ss.theme = qp.get("theme") if qp.get("theme") in THEMES else "light"


def toggle_lang():
    ss.lang = "en" if ss.lang == "ar" else "ar"
    st.query_params["lang"] = ss.lang


def toggle_theme():
    ss.theme = "dark" if ss.theme == "light" else "light"
    st.query_params["theme"] = ss.theme


def now():
    return datetime.now().strftime("%H:%M")


def reset_chat():
    ss.messages = []
    ss.ticket_id = None
    ss.ticket_status = None
    ss.agent_replied = False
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
    ss.ticket_id, ss.ticket_status, ss.agent_replied = str(tid), "waiting", False
    add("bot", CHAT["escalate"], actions=False)
    add("ticket", ss.ticket_id)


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
    reply = (t.get("agent_reply") or "").strip()
    closed = t.get("status") == "closed"
    if reply and not ss.agent_replied:
        add("agent", reply)
        ss.agent_replied = True
    if closed:
        ss.ticket_status = "closed"
    elif reply:
        ss.ticket_status = "answered"
    else:
        ss.notice = "no_reply"


AVATARS = {"user": ":material/person:", "bot": ":material/smart_toy:", "agent": ":material/headset_mic:"}


def sidebar_html():
    def item(icon, key, on=False):
        return f'<div class="sb-item{" on" if on else ""}">{ico(icon, 22)}<span>{tr(key)}</span></div>'

    return H(f"""
    <div class="sb" aria-hidden="true">
      <div class="sb-brand">{LOGO}<div><div class="sb-name">{tr("brand")}</div><div class="sb-tag">{tr("tagline")}</div></div></div>
      <div class="sb-nav">
        {item("home", "nav_dash", True)}{item("chat", "nav_chat")}{item("book", "nav_kb")}{item("bars", "nav_an")}{item("gear", "nav_set")}
        <div class="sb-sep"></div>
        {item("help", "nav_help")}
      </div>
      <div class="sb-card">
        <svg viewBox="0 0 24 24" width="30" height="30" fill="#A98BFF"><path d="M12 2l2.2 6.8L21 11l-6.8 2.2L12 20l-2.2-6.8L3 11l6.8-2.2z"/></svg>
        <b>{tr("powered")} ⚡</b><span>{tr("powered_sub")}</span>
      </div>
      <div class="sb-user"><div class="sb-av">{tr("user_ini")}</div><span>{tr("user")}</span>{ico("chev", 18)}</div>
    </div>""")


def load_faq():
    paths = [
        os.getenv("FAQ_PATH"),
        os.path.join(ROOT, "data", "kb.json"),
        os.path.join(ROOT, "faq", "kb.json"),
    ]
    for path in paths:
        if not path or not os.path.isfile(path):
            continue
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(data, dict):
            data = next((v for v in data.values() if isinstance(v, list)), [])
        rows = [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []
        if rows:
            return rows
    return None


def faq_stats():
    rows = load_faq()
    if rows is None:
        return SNAPSHOT
    counts = {}
    for r in rows:
        name = str(r.get("category") or "-").strip()
        counts[name] = counts.get(name, 0) + 1
    alts = [r.get("paraphrases") for r in rows]
    alts = [a if isinstance(a, list) else [] for a in alts]
    return {
        "total": len(rows),
        "cats": sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])),
        "alt_total": sum(len(a) for a in alts),
        "alt_faqs": sum(1 for a in alts if a),
        "answered": sum(1 for r in rows if str(r.get("answer") or "").strip()),
    }


def kb_html():
    st_ = faq_stats()
    total = st_["total"] or 1
    cats = st_["cats"]
    pct = lambda n: f"{n / total * 100:.1f}%"
    top = max(n for _, n in cats)
    axis = -(-top // 5) * 5
    bars = "".join(
        f'<div class="hb"><div class="hb-l">{esc(name)}</div>'
        f'<div class="hb-t"><i style="width:{n / axis * 100:.1f}%"></i></div>'
        f'<div class="hb-v"><b>{n}</b><span>{pct(n)}</span></div></div>'
        for name, n in cats
    )
    ticks = "".join(f"<span>{t}</span>" for t in range(0, axis + 1, 5))
    axis_row = f'<div class="hb"><div></div><div class="hb-ticks">{ticks}</div><div></div></div>'

    with_alt = st_["alt_faqs"]
    without = total - with_alt
    circ = 2 * 3.14159265 * 56
    arc = with_alt / total * circ
    donut = (
        '<svg viewBox="0 0 170 170"><circle cx="85" cy="85" r="56" fill="none" stroke="rgba(139,99,240,.32)" stroke-width="20"/>'
        f'<circle cx="85" cy="85" r="56" fill="none" stroke="var(--primary)" stroke-width="20" stroke-dasharray="{arc:.1f} {circ - arc:.1f}" transform="rotate(-90 85 85)"/>'
        f'<text class="d-big" x="85" y="86">{pct(with_alt)}</text><text class="d-sm" x="85" y="104">{tr("donut_l")}</text></svg>'
    )
    legend = (
        f'<div class="leg"><div><i style="background:var(--primary)"></i><span>{tr("with_alt")}<b>{with_alt} ({pct(with_alt)})</b></span></div>'
        f'<div><i style="background:rgba(139,99,240,.4)"></i><span>{tr("no_alt")}<b>{without} ({pct(without)})</b></span></div></div>'
    )
    big, small = cats[0], cats[-1]
    insight = tr("insight_txt").format(
        a=esc(big[0]), an=big[1], ap=pct(big[1]), b=esc(small[0]), bn=small[1], bp=pct(small[1])
    )
    cov = round(st_["answered"] / total * 100)

    def stat(icon, value, label, sub="", ok=False):
        sub_html = f'<div class="stat-s">{sub}</div>' if sub else ""
        return (
            f'<div class="card stat{" ok" if ok else ""}"><div class="stat-ic">{ico(icon, 26)}</div>'
            f'<div><div class="stat-v">{value}</div><div class="stat-l">{label}</div>{sub_html}</div></div>'
        )

    return H(f"""
    <div class="kb-head">
      <div class="kb-t"><div class="kb-ic">{ico("book", 28)}</div><div><h2>{tr("kb_title")}</h2><p>{tr("kb_sub")}</p></div></div>
      <span class="pill">{ico("db", 18)}{tr("dataset")}{ico("chev", 16)}</span>
    </div>
    <div class="kb-cards">
      {stat("book", st_["total"], tr("c_total"))}
      {stat("layers", len(cats), tr("c_cats"))}
      {stat("branch", st_["alt_total"], tr("c_alt"))}
      {stat("check", f"{cov}%", tr("c_cov"), tr("cov_sub").format(a=st_["answered"], b=st_["total"]), True)}
    </div>
    <div class="panels">
      <div class="card panel">
        <div class="panel-h"><b>{ico("bars", 22)}{tr("by_cat")}</b></div>
        {bars}{axis_row}
      </div>
      <div class="card panel">
        <div class="panel-h"><b>{ico("star", 22)}{tr("variations")}</b></div>
        <div class="vr">{donut}{legend}</div>
        <div class="vr-note">{ico("chat", 18)}{tr("alt_line").format(n=st_["alt_total"], m=with_alt)}</div>
      </div>
    </div>
    <div class="insight">{ico("bulb", 34, 1.6)}<div class="vl"></div><div><b>{tr("insight")}</b><p>{insight}</p></div></div>
    <div class="kb-foot">{ico("info", 16)}<span>{tr("foot").format(n=st_["total"])}</span></div>""")


def dashboard_html():
    title = tr("hero_t")
    brand = tr("brand")
    title_html = esc(title).replace(brand, f"<em>{brand}</em>") + " 👋"
    return H(f"""
    <div class="hero"><div>
      <h1>{title_html}</h1><h2>{tr("hero_s")}</h2><p>{tr("hero_p")}</p>
      <a class="hero-btn" href="#chat-anchor"><span>{tr("hero_btn")}</span>{ico("arrow", 18, 2)}</a>
    </div>{ROBOT}</div>""") + kb_html()


def render_topbar():
    with st.container(key="top"):
        c1, c2, c3, c4 = st.columns([10, 1, 0.7, 0.7], vertical_alignment="center")
        c1.markdown(
            H(f'<div class="search">{ico("search", 20)}<span>{tr("search")}</span><kbd>Ctrl + K</kbd></div>'),
            unsafe_allow_html=True,
        )
        c2.button(tr("lang_btn"), key="btn_lang", on_click=toggle_lang, help=tr("lang_help"))
        c3.markdown(H(f'<div class="bell">{ico("bell", 22)}<i></i></div>'), unsafe_allow_html=True)
        icon = ":material/dark_mode:" if ss.theme == "light" else ":material/light_mode:"
        c4.button(" ", key="btn_theme", icon=icon, on_click=toggle_theme, help=tr("theme_help"))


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
    if ss.ticket_id:
        if ss.ticket_status == "waiting":
            if err == "poll":
                render_notice(CHAT["err_poll"])
            elif ss.notice == "no_reply":
                render_notice(CHAT["no_reply"], "⏳")
            label = CHAT["retry"] if err == "poll" else CHAT["refresh"]
            if st.button(label, key="refresh", icon=":material/refresh:"):
                refresh_ticket()
                st.rerun()
        else:
            st.button(CHAT["resolved_btn"], key="resolve", on_click=resolve)
        return
    last = ss.messages[-1] if ss.messages else None
    if last and last["kind"] == "bot" and last.get("actions", True):
        st.markdown(f'<div class="helpful">{CHAT["helpful"]}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        c1.button(CHAT["resolved_btn"], key="resolve", on_click=resolve)
        c2.button(CHAT["help_btn"], key="help", on_click=request_help)


def keep_scrolled():
    script = (
        "<script>const go=()=>{const el=window.parent.document.querySelector('.st-key-msgs');"
        "if(el){el.scrollTop=el.scrollHeight}};go();setTimeout(go,120);setTimeout(go,400);"
        f"/*{len(ss.messages)}-{ss.ticket_status}-{bool(ss.error)}*/</script>"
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
                H(f'<div id="chat-anchor" class="ch-t">{ico("chat", 24)}<b>{CHAT["title"]}</b>'
                  f'<span class="ch-on"><i></i>{CHAT["online"]}</span></div>'),
                unsafe_allow_html=True,
            )
            c2.button(CHAT["new"], key="newchat", icon=":material/add_comment:", on_click=reset_chat)

        if not ss.resolved:
            with foot:
                prompt = st.chat_input(
                    CHAT["placeholder_locked"] if ss.ticket_id else CHAT["placeholder"],
                    disabled=bool(ss.ticket_id),
                    max_chars=500,
                )
                if not ss.ticket_id and not ss.pending and not ss.error:
                    st.button(CHAT["human"], key="human", icon=":material/support_agent:", on_click=request_help)
            if prompt and prompt.strip():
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
            keep_scrolled()


init_prefs()
if "messages" not in ss:
    reset_chat()

theme_vars = ";".join(f"--{k}:{v}" for k, v in THEMES[ss.theme].items())
direction = "rtl" if ss.lang == "ar" else "ltr"
flip = ".arr{transform:scaleX(-1)}" if ss.lang == "ar" else ""
st.markdown(
    f"<style>:root{{{theme_vars};color-scheme:{ss.theme}}}.stApp{{direction:{direction}}}{flip}</style>",
    unsafe_allow_html=True,
)
st.markdown(CSS, unsafe_allow_html=True)
st.markdown(sidebar_html(), unsafe_allow_html=True)

render_topbar()
left, right = st.columns([1.9, 1], gap="large")
with left:
    st.markdown(dashboard_html(), unsafe_allow_html=True)
with right:
    render_chat()

def render_agent_panel():
    expected_pass = os.getenv("AGENT_PASS", "")
    with st.expander("🎧 بوابة موظف خدمة العملاء (Agent)", expanded=False):
        if not expected_pass:
            st.warning("لم يتم ضبط AGENT_PASS في ملف البيئة (.env).")
            return

        if not ss.get("agent_authed", False):
            pwd = st.text_input("كلمة مرور الموظف", type="password", key="agent_pass_input")
            if st.button("دخول الموظف", key="agent_login_btn"):
                if pwd == expected_pass:
                    ss.agent_authed = True
                    st.rerun()
                else:
                    st.error("كلمة المرور غير صحيحة.")
            return

        top_c1, top_c2 = st.columns([2, 1])
        with top_c1:
            status_filter = st.selectbox("حالة التذاكر", ["الكل", "open", "closed"], key="agent_status_filter")
        with top_c2:
            if st.button("خروج", key="agent_logout_btn"):
                ss.agent_authed = False
                st.rerun()

        try:
            tickets = list_tickets(None if status_filter == "الكل" else status_filter)
        except Exception as exc:
            st.error(f"تعذر قراءة التذاكر: {exc}")
            return

        if not tickets:
            st.info("لا توجد تذاكر مطابقة حالياً.")
            return

        options = [f"{t['ticket_id']} | {t.get('status', '')} | {t.get('reason', '')}" for t in tickets]
        selected_idx = st.selectbox("اختر تذكرة", range(len(options)), format_func=lambda i: options[i], key="agent_ticket_select")
        t = tickets[selected_idx]
        tid = t["ticket_id"]

        st.markdown(f"**رقم التذكرة:** `{tid}` — **الحالة:** `{t.get('status')}` — **السبب:** {t.get('reason') or '-'}")
        if t.get("agent_reply"):
            st.success(f"رد الموظف الحالي: {t['agent_reply']}")

        for msg in (t.get("conversation") or []):
            role = msg.get("role", "user")
            content = msg.get("content", "")
            st.caption(f"{role}: {content}")

        reply_text = st.text_area("اكتب رد الموظف", value=t.get("agent_reply") or "", key=f"agent_reply_{tid}")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("حفظ الرد", key=f"save_reply_{tid}"):
                try:
                    reply_ticket(tid, reply_text)
                    st.success("تم حفظ الرد.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"تعذر حفظ الرد: {exc}")
        with b2:
            if st.button("قفل التذكرة", key=f"close_t_{tid}"):
                try:
                    close_ticket(tid)
                    st.success("تم قفل التذكرة.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"تعذر قفل التذكرة: {exc}")


render_agent_panel()
