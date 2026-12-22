"""Бүх CSS нэг дор. Гишүүн 3 өнгө, хэлбэрийг эндээс засна."""
import streamlit as st
from html import escape
from mascot import FAMILY_COLOR, mascot_img

SLUG = {"Баяртай": "baya", "Хүчтэй": "huch", "Тайван": "tai",
        "Гунигтай": "guni", "Айсан": "ais", "Ууртай": "uur"}


def _lighten(h, f=0.78):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(int(c + (255 - c) * f) for c in (r, g, b))


def admin_hero(title: str, subtitle: str) -> None:
    st.markdown(
        '<div class="mm-admin-hero">'
        f'{mascot_img("thinking_smart", "#A99AFF", 78, "mm-admin-mascot")}'
        '<div><div class="mm-admin-kicker">СЭТГЭЛИЙН АЖИГЛАЛТ</div>'
        f'<h1>{escape(title)}</h1><p>{escape(subtitle)}</p></div></div>',
        unsafe_allow_html=True,
    )


def render_night_mode_toggle() -> bool:
    preferred_mode = st.session_state.get(
        "night_mode_preference",
        st.session_state.get("night_mode", False),
    )
    st.session_state["night_mode"] = bool(preferred_mode)

    def remember_preference() -> None:
        st.session_state["night_mode_preference"] = bool(st.session_state["night_mode"])

    st.toggle(
        "Шөнийн горим",
        key="night_mode",
        on_change=remember_preference,
    )
    remember_preference()
    return bool(st.session_state["night_mode"])


def inject(
    night_mode: bool = False,
    login_page: bool = False,
    admin_page: bool = False,
) -> None:
    fam_css = ""
    for fam, col in FAMILY_COLOR.items():
        k = SLUG[fam]
        fam_css += f"""
.st-key-fc_{k} {{ background:{_lighten(col)}; border:3px solid {col}; border-radius:26px; padding:10px 10px 12px; }}
.st-key-fc_{k} button {{ background:{col}; color:#2B2D42; border:none; border-radius:16px; font-weight:800; }}
.st-key-fc_{k} button:hover {{ filter:brightness(1.06); color:#2B2D42; }}
"""
    night_css = ""
    if night_mode:
        night_css = """
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stSidebar"] {
  background-color:#171923; color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"], .stApp [data-testid="stMarkdownContainer"] p,
.stApp [data-testid="stMarkdownContainer"] h1, .stApp [data-testid="stMarkdownContainer"] h2,
.stApp [data-testid="stMarkdownContainer"] h3, .stApp [data-testid="stCheckbox"] label,
.stApp [data-testid="stToggle"] label { color:#F5F6FA; }
.stApp [data-testid="stHeader"] { background:rgba(23,25,35,.9); }
.stApp [data-testid="stExpander"] details { background:#272B39; border-color:#41475B; }
.stApp [data-testid="stExpander"] summary { color:#F5F6FA; }
.stApp [data-testid="stSelectbox"] label { color:#F5F6FA; }
.stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div {
  background:#34394A; border-color:#596176; color:#F5F6FA; }
.stApp .stButton > button { background:#34394A; color:#F5F6FA; border:1px solid #596176; }
.stApp .stButton > button:hover { background:#454B60; color:#fff; border-color:#A7B2D0; }
.stApp [data-testid="stMarkdownContainer"] .mm-family-card { color:#2B2D42; }
.stApp [data-testid="stMarkdownContainer"] .mm-feeling-sticker { background:#34394A; }
.stApp [data-testid="stMarkdownContainer"] .mm-feeling-card { background:#34394A; color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mm-feeling-name { color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mm-student-hero {
  border-color:#41475B; background:linear-gradient(115deg,#29283B,#263A40 58%,#3A2D3C); }
.stApp [data-testid="stMarkdownContainer"] .mm-student-hero h1 { color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mm-student-hero p { color:#D2D5E0; }
.stApp [data-testid="stMarkdownContainer"] .mm-student-kicker { color:#C2B7FF; }
.stApp [data-testid="stMarkdownContainer"] .mm-student-summary {
  border-color:#41475B; background:rgba(39,43,57,.9); }
.stApp [data-testid="stMarkdownContainer"] .mm-student-summary span { color:#D2D5E0; }
.stApp [data-testid="stMarkdownContainer"] .mm-student-summary strong { color:#C2B7FF; }
.stApp [data-testid="stMarkdownContainer"] .mood-card {
  background:#272B39; color:#F5F6FA; border:1px solid #41475B; }
.stApp [data-testid="stMarkdownContainer"] .mood-card p { color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mood-advice {
  background:#34394A; color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mm-support-note {
  background:#34394A !important; color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .mm-week-card {
  border-color:#41475B; background:linear-gradient(110deg,#272B39,#303746); }
.stApp [data-testid="stMarkdownContainer"] .mm-week-card-label { color:#C2B7FF; }
.stApp .mm-sleep-quality-card { border-color:#596176; background:#272B39; color:#F5F6FA; }
.stApp [data-testid="stAlert"] { background:#34394A; color:#F5F6FA; }
.stApp [data-testid="stAlert"] p { color:#F5F6FA; }
.stApp [data-testid="stMarkdownContainer"] .step-label { color:#F5F6FA; }
.stApp .mm-wellness-hero { border-color:#41475B; background:linear-gradient(115deg,#29283B,#263A40 58%,#3A2D3C); }
.stApp .mm-wellness-hero h1, .stApp .mm-wellness-tip strong { color:#F5F6FA; }
.stApp .mm-wellness-hero p, .stApp .mm-wellness-tip p { color:#D2D5E0; }
.stApp .mm-wellness-kicker { color:#C2B7FF; }
.stApp .mm-wellness-tip { border-color:#41475B; background:#272B39; color:#F5F6FA; }
.stApp .mm-sleep-history { border-color:#41475B; background:#272B39; color:#F5F6FA; }
.stApp hr { border-color:#596176; }
"""
    login_css = ""
    if login_page:
        login_css = """
.stApp {
  background:
    radial-gradient(circle at 9% 12%, rgba(155, 132, 255, .22), transparent 28%),
    radial-gradient(circle at 91% 18%, rgba(76, 214, 200, .20), transparent 25%),
    radial-gradient(circle at 78% 92%, rgba(255, 131, 190, .20), transparent 31%),
    linear-gradient(140deg, #F8FAFF 0%, #F0EDFF 52%, #E9FAFF 100%);
}
[data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stMainBlockContainer"] { background:transparent; }
[data-testid="stMainBlockContainer"] { max-width:900px; padding-top:4vh; padding-bottom:5vh; }
.st-key-login_shell {
  max-width:820px; margin:0 auto; padding:clamp(24px, 5vw, 52px);
  border:1px solid rgba(255,255,255,.82); border-radius:34px;
  background:rgba(255,255,255,.72);
  box-shadow:0 28px 80px rgba(92, 82, 166, .16);
  backdrop-filter:blur(18px);
}
.mm-login-brand { display:flex; align-items:center; gap:20px; margin:0 0 12px; }
.mm-login-brand .mm-login-mascot { width:80px; height:80px; margin:0; flex:0 0 auto;
  filter:drop-shadow(0 10px 12px rgba(104, 92, 170, .22)); }
.mm-login-brand h1 { margin:0; font-size:clamp(2.6rem, 6vw, 4rem); line-height:1;
  font-weight:900; letter-spacing:-.055em; color:#6C5CE7;
  background:linear-gradient(95deg, #695BEE 5%, #34BFA8 52%, #E96EAA 100%);
  -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; }
.mm-login-kicker { margin-bottom:8px; color:#7668D7; font-size:.78rem;
  font-weight:900; letter-spacing:.16em; }
.st-key-login_shell h2 { margin:0 0 8px; color:#28263F; font-size:1.75rem; font-weight:900; }
.st-key-login_shell [data-testid="stCaptionContainer"] { color:#77738F; }
.st-key-login_shell [data-testid="stTextInput"] input {
  border-radius:15px; border-color:#DDD8F5; background:rgba(255,255,255,.88); }
.st-key-login_shell [data-testid="stTextInput"] input:focus {
  border-color:#8C7BFA; box-shadow:0 0 0 3px rgba(140,123,250,.18); }
.st-key-login_shell [data-testid="stBaseButton-primary"] {
  min-height:52px; border:0; border-radius:16px;
  background:linear-gradient(100deg, #7568F5, #55B8E9 58%, #43CBB0);
  box-shadow:0 10px 22px rgba(103, 105, 220, .22); font-weight:900;
  transition:transform .18s ease, box-shadow .18s ease; }
.st-key-login_shell [data-testid="stBaseButton-primary"]:hover {
  transform:translateY(-2px); box-shadow:0 14px 28px rgba(103, 105, 220, .28); }
.st-key-login_shell [data-testid="stAlert"] {
  border:1px solid rgba(122, 154, 255, .16); border-radius:16px;
  background:rgba(231, 240, 255, .76); color:#435A9D; }
.mm-login-features { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:12px; margin-top:18px; }
.mm-login-feature { min-height:104px; padding:14px; border:1px solid #E5E1F7;
  border-radius:18px; background:rgba(255,255,255,.68); }
.mm-login-feature-icon { display:block; width:40px; height:40px; margin-bottom:8px; }
.mm-login-feature-icon img { width:40px; height:40px; }
.mm-login-feature strong { display:block; color:#37334F; font-size:.92rem; line-height:1.3; }
.mm-login-feature span { display:block; margin-top:4px; color:#77738F; font-size:.78rem; line-height:1.35; }
@media (max-width:600px) {
  .st-key-login_shell { padding:24px 20px; border-radius:26px; }
  .mm-login-brand { gap:12px; }
  .mm-login-brand .mm-login-mascot { width:64px; height:64px; }
  .mm-login-features { grid-template-columns:1fr; gap:8px; }
  .mm-login-feature { min-height:0; display:grid; grid-template-columns:40px 1fr; column-gap:10px; padding:12px; }
  .mm-login-feature-icon { grid-row:span 2; margin:0; }
  .mm-login-feature span { margin-top:2px; }
}
"""
    admin_css = ""
    if admin_page:
        admin_css = """
.stApp {
  background:
    radial-gradient(circle at 8% 10%, rgba(155,132,255,.17), transparent 28%),
    radial-gradient(circle at 92% 18%, rgba(76,214,200,.16), transparent 25%),
    linear-gradient(140deg,#F8FAFF 0%,#F2F0FF 55%,#EAF8FF 100%);
}
[data-testid="stAppViewContainer"], [data-testid="stMain"],
[data-testid="stMainBlockContainer"] { background:transparent; }
[data-testid="stMainBlockContainer"] { max-width:1500px; padding-top:2rem; padding-bottom:4rem; }
.mm-admin-hero {
  display:flex; align-items:center; gap:18px; margin:4px 0 22px; padding:18px 24px;
  border:1px solid rgba(255,255,255,.85); border-radius:28px;
  background:linear-gradient(115deg,rgba(230,225,255,.94),rgba(222,249,245,.92) 58%,rgba(255,233,244,.94));
  box-shadow:0 18px 50px rgba(89,80,155,.12);
}
.mm-admin-mascot { width:78px; height:78px; margin:0; flex:0 0 auto;
  filter:drop-shadow(0 8px 10px rgba(104,92,170,.18)); }
.mm-admin-kicker { color:#7668D7; font-size:.72rem; font-weight:900; letter-spacing:.16em; }
.mm-admin-hero h1 { margin:2px 0 4px; color:#2B2D42; font-size:clamp(1.55rem,3vw,2.2rem); font-weight:900; }
.mm-admin-hero p { margin:0; color:#66627F; font-size:.95rem; font-weight:700; }
.mm-admin-section-label { margin:18px 0 10px; color:#7668D7; font-size:.78rem;
  font-weight:900; letter-spacing:.1em; text-transform:uppercase; }
.st-key-admin_filters {
  margin:0 0 20px; padding:18px 20px 8px; border:1px solid rgba(255,255,255,.9);
  border-radius:22px; background:rgba(255,255,255,.72);
  box-shadow:0 12px 32px rgba(89,80,155,.08); }
.stApp [data-testid="stMetric"] {
  height:100%; padding:16px 18px; border:1px solid rgba(210,205,238,.8);
  border-radius:20px; background:linear-gradient(145deg,rgba(255,255,255,.95),rgba(246,244,255,.9));
  box-shadow:0 10px 24px rgba(89,80,155,.08); }
.stApp [data-testid="stMetricLabel"] { color:#7668D7; font-weight:800; }
.stApp [data-testid="stMetricValue"] { color:#2B2D42; font-weight:900; }
.stApp [data-testid="stSelectbox"] [data-baseweb="select"] > div {
  border-color:#D8D2F2; border-radius:13px; background:rgba(255,255,255,.9); }
.stApp [data-testid="stPlotlyChart"], .stApp [data-testid="stDataFrame"] {
  overflow:hidden; border:1px solid rgba(210,205,238,.75); border-radius:20px;
  background:rgba(255,255,255,.82); box-shadow:0 12px 30px rgba(89,80,155,.07); }
.stApp .stButton > button, .stApp .stDownloadButton > button {
  border-radius:13px; font-weight:800; }
.stApp [data-testid="stAlert"] { border-radius:16px; }
@media (max-width:700px) {
  .mm-admin-hero { gap:12px; padding:16px; border-radius:22px; }
  .mm-admin-mascot { width:62px; height:62px; }
  .st-key-admin_filters { padding:14px 14px 6px; }
}
"""
    st.markdown(f"""<style>
@import url('https://fonts.googleapis.com/css2?family=Nunito:wght@500;700;800;900&display=swap');
.stApp, .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp li, .stApp label, .stApp button,
.stApp input, .stApp textarea, .stApp [data-testid="stMarkdownContainer"] {{
  font-family:'Nunito','Noto Sans','Segoe UI',system-ui,-apple-system,'Apple Color Emoji','Segoe UI Emoji','Noto Color Emoji',sans-serif; }}
.mm-student-hero {{ display:flex; align-items:center; justify-content:space-between; gap:16px;
  margin:4px 0 16px; padding:20px 22px; border:1px solid rgba(255,255,255,.88);
  border-radius:26px; background:linear-gradient(115deg,#FFF0D7,#FCE4EF 56%,#E2F3FF);
  box-shadow:0 14px 36px rgba(89,80,155,.1); }}
.mm-student-kicker {{ margin-bottom:4px; color:#7668D7; font-size:.72rem; font-weight:900; letter-spacing:.14em; }}
.mm-student-hero h1 {{ margin:0; color:#2B2D42; font-size:clamp(1.55rem,4vw,2.1rem); line-height:1.16; font-weight:900; }}
.mm-student-hero p {{ margin:6px 0 0; color:#5F5B73; font-size:.98rem; font-weight:700; }}
.mm-student-summary {{ flex:0 0 142px; padding:12px 14px; border:1px solid rgba(255,255,255,.9);
  border-radius:18px; background:rgba(255,255,255,.66); text-align:center; }}
.mm-student-summary span {{ display:block; color:#66627F; font-size:.76rem; font-weight:800; }}
.mm-student-summary strong {{ display:block; margin:2px 0; color:#6C5CE7; font-size:1.65rem; line-height:1.1; font-weight:900; }}
.mm-wellness-hero {{ display:flex; align-items:center; gap:18px; margin:4px 0 20px; padding:20px 24px;
  border:1px solid rgba(255,255,255,.88); border-radius:26px;
  background:linear-gradient(115deg,#E7E3FF,#DDF7F0 58%,#FFE8F1);
  box-shadow:0 14px 36px rgba(89,80,155,.1); }}
.mm-wellness-mascot {{ width:100px; height:100px; flex:0 0 auto; margin:0;
  filter:drop-shadow(0 8px 10px rgba(104,92,170,.16)); }}
.mm-wellness-kicker {{ margin-bottom:4px; color:#7668D7; font-size:.72rem; font-weight:900; letter-spacing:.13em; }}
.mm-wellness-hero h1 {{ margin:0; color:#2B2D42; font-size:clamp(1.55rem,4vw,2.1rem); line-height:1.16; font-weight:900; }}
.mm-wellness-hero p {{ margin:6px 0 0; color:#5F5B73; font-size:.98rem; font-weight:700; }}
.mm-wellness-section {{ margin:16px 0 8px; color:#7668D7; font-size:.78rem; font-weight:900; letter-spacing:.1em; }}
.mm-wellness-tip {{ height:100%; padding:16px; border:1px solid #E5E1F7; border-radius:18px;
  background:rgba(255,255,255,.78); color:#5F5B73; }}
.mm-wellness-tip strong {{ display:block; margin-bottom:6px; color:#37334F; font-size:1rem; }}
.mm-wellness-tip p {{ margin:0; color:#66627F; font-size:.9rem; line-height:1.5; }}
.mm-sleep-history {{ margin:10px 0; padding:15px 18px; border:1px solid #E5E1F7;
  border-radius:18px; background:rgba(255,255,255,.78); }}
.mm-sleep-history strong {{ color:#37334F; }}
.mm-week-card {{ display:flex; align-items:center; justify-content:space-between; gap:12px;
  margin:18px 0 8px; padding:16px 18px; border:1px solid #E5E1F7; border-radius:20px;
  background:linear-gradient(110deg,rgba(255,255,255,.94),rgba(239,248,255,.92)); }}
.mm-week-card-label {{ color:#7668D7; font-size:.7rem; font-weight:900; letter-spacing:.12em; }}
.mm-week-moods {{ display:flex; flex:0 0 auto; align-items:center; gap:2px; }}
.mm-week-mascot {{ width:44px; height:44px; }}
.st-key-sleep_quality_grid [data-testid="stHorizontalBlock"] {{
  flex-direction:row !important; flex-wrap:nowrap !important; gap:10px; margin-bottom:10px; }}
.st-key-sleep_quality_grid [data-testid="stColumn"] {{
  position:relative; min-width:0 !important; min-height:126px; flex:1 1 0 !important; }}
.st-key-sleep_quality_grid [class*="st-key-sleep_quality_choice_"] {{
  position:absolute; inset:0; z-index:3; }}
.st-key-sleep_quality_grid [class*="st-key-sleep_quality_choice_"] [data-testid="stButton"] {{ height:100%; }}
.st-key-sleep_quality_grid [class*="st-key-sleep_quality_choice_"] button {{
  position:absolute; inset:0; width:100%; height:100%; opacity:0;
  padding:0; border:0; cursor:pointer; }}
.st-key-sleep_quality_grid [class*="st-key-sleep_quality_choice_"] button:focus-visible {{
  opacity:.12; outline:3px solid #2B2D42; }}
.mm-sleep-quality-card {{ display:flex; min-height:118px; flex-direction:column; align-items:center;
  justify-content:center; gap:2px; padding:6px; border:2px solid #E5E1F7; border-radius:18px;
  background:rgba(255,255,255,.82); color:#37334F; text-align:center; font-weight:800; }}
.mm-sleep-quality-card.selected {{ border-color:#7668D7; box-shadow:0 0 0 2px rgba(118,104,215,.15); }}
.mm-sleep-quality-card img {{ width:66px; height:66px; }}
.mm-mascot {{ display:block; margin:0 auto; }}
.mm-hero {{ display:flex; align-items:center; gap:14px; padding:16px 18px; border-radius:30px;
  background:linear-gradient(135deg,#FFE7C2 0%,#FFD1DC 55%,#D9E8FF 100%); margin-bottom:14px; }}
.mm-hero h1 {{ font-size:1.7rem; font-weight:900; margin:0; padding:0; line-height:1.15; }}
.mm-hero p {{ margin:4px 0 0; font-size:1.02rem; font-weight:700; opacity:.85; }}
.mm-step {{ display:inline-block; background:#2B2D42; color:#fff; border-radius:999px;
  padding:3px 14px; font-weight:800; font-size:.85rem; margin:6px 0 10px; }}
.mm-result {{ border-radius:30px; padding:18px 16px 16px; text-align:center; animation:mm-pop .5s ease-out; }}
.mm-result h2 {{ margin:6px 0 4px; font-weight:900; font-size:1.6rem; }}
.mm-result .mm-explain {{ font-size:1.02rem; line-height:1.5; text-align:left; background:#ffffffaa; border-radius:18px; padding:12px 14px; }}
.mm-tip {{ margin-top:12px; text-align:left; background:#fff; border:3px dashed #2B2D42; border-radius:20px; padding:12px 14px; font-weight:700; line-height:1.5; }}
.mood-advice {{ margin-top:14px; padding:14px; border-radius:14px; background:#f2f5ff;
  color:#2B2D42; line-height:1.55; }}
.mm-week {{ font-size:1.5rem; letter-spacing:6px; }}
/* хоёр/гурван баганыг утсан дээр ч хажуу тийш нь байлгана */
.st-key-fam_grid [data-testid="stHorizontalBlock"], .st-key-feel_grid [data-testid="stHorizontalBlock"] {{
  flex-direction:row !important; flex-wrap:nowrap !important; gap:12px; margin-bottom:12px; }}
.st-key-fam_grid [data-testid="stColumn"], .st-key-feel_grid [data-testid="stColumn"] {{ min-width:0 !important; flex:1 1 0 !important; }}
.st-key-fam_grid [data-testid="stColumn"] {{ position:relative; min-height:158px; }}
.st-key-feel_grid [data-testid="stColumn"] {{ position:relative; min-height:140px; }}
.st-key-fam_grid [class*="st-key-family_choice_"],
.st-key-feel_grid [class*="st-key-feeling_choice_"] {{ position:absolute; inset:0; z-index:3; }}
.st-key-fam_grid [class*="st-key-family_choice_"] [data-testid="stButton"],
.st-key-feel_grid [class*="st-key-feeling_choice_"] [data-testid="stButton"] {{ height:100%; }}
.st-key-fam_grid [class*="st-key-family_choice_"] button,
.st-key-feel_grid [class*="st-key-feeling_choice_"] button {{
  position:absolute; inset:0; width:100%; height:100%; opacity:0;
  padding:0; border:0; cursor:pointer; }}
.st-key-fam_grid [class*="st-key-family_choice_"] button:focus-visible,
.st-key-feel_grid [class*="st-key-feeling_choice_"] button:focus-visible {{
  opacity:.12; outline:3px solid #2B2D42; }}
.st-key-fam_grid [data-testid="stColumn"]:hover .mm-family-card {{ filter:brightness(1.03); }}
.st-key-feel_grid [data-testid="stColumn"]:hover .mm-feeling-card {{ border-color:#FF8A5B; }}
.st-key-feel_grid button {{ border-radius:16px; font-weight:800; border:2px solid #2B2D4222; background:#fff; padding:4px 2px; }}
.st-key-feel_grid button:hover {{ border-color:#FF8A5B; color:#FF8A5B; }}
.st-key-student_root {{ max-width:560px; margin:0 auto; }}
{fam_css}
.mm-family-card {{ min-height:150px; border-radius:24px; padding:12px; text-align:center;
  margin-bottom:8px; }}
.mm-family-card img {{ width:100px; height:100px; }}
.mm-family-card div {{ font-size:18px; font-weight:800; margin-top:4px; }}
.mm-feeling-card {{ min-height:140px; border:2px solid transparent; border-radius:18px;
  padding:4px 4px 8px; background:#fff; text-align:center; cursor:pointer; }}
.mm-feeling-sticker {{ min-height:100px; display:flex; align-items:center; justify-content:center;
  border-radius:14px 14px 0 0; background:#fff; }}
.mm-feeling-sticker img {{ width:88px; height:88px; }}
.mm-feeling-name {{ font-size:16px; font-weight:800; line-height:1.2; }}
.mm-result-mascot {{ width:220px; height:220px; }}
{night_css}
{login_css}
{admin_css}
@keyframes mm-pop {{ 0% {{ transform:scale(.85); opacity:0; }} 100% {{ transform:scale(1); opacity:1; }} }}
@keyframes mm-float {{ 0%,100% {{ transform:translateY(0); }} 50% {{ transform:translateY(-6px); }} }}
@keyframes mm-bounce {{ 0%,100% {{ transform:translateY(0) scale(1,1); }} 40% {{ transform:translateY(-14px) scale(.97,1.04); }} 60% {{ transform:translateY(0) scale(1.04,.96); }} }}
@keyframes mm-shake {{ 0%,100% {{ transform:translateX(0); }} 25% {{ transform:translateX(-3px) rotate(-1deg); }} 75% {{ transform:translateX(3px) rotate(1deg); }} }}
@keyframes mm-sway {{ 0%,100% {{ transform:rotate(-2deg); }} 50% {{ transform:rotate(2deg) translateY(2px); }} }}
.mm-float {{ animation:mm-float 3s ease-in-out infinite; }}
.mm-bounce {{ animation:mm-bounce 1.2s ease-in-out infinite; }}
.mm-shake {{ animation:mm-shake .35s linear infinite; }}
.mm-sway {{ animation:mm-sway 3.5s ease-in-out infinite; transform-origin:50% 90%; }}
@media (prefers-reduced-motion: reduce) {{ .mm-float,.mm-bounce,.mm-shake,.mm-sway,.mm-result {{ animation:none !important; }} }}
@media (max-width:600px) {{
  .mm-student-hero {{ align-items:flex-start; flex-direction:column; padding:17px; border-radius:22px; }}
  .mm-student-summary {{ width:100%; display:flex; align-items:center; justify-content:center; gap:7px; flex-basis:auto; }}
  .mm-student-summary strong {{ margin:0; font-size:1.15rem; }}
  .mm-wellness-hero {{ align-items:flex-start; flex-direction:column; gap:10px; padding:17px; border-radius:22px; }}
  .mm-wellness-mascot {{ width:76px; height:76px; }}
  .mm-week-card {{ align-items:flex-start; flex-direction:column; padding:14px; }}
  .mm-week-moods {{ width:100%; justify-content:flex-start; flex-wrap:wrap; }}
}}
</style>""", unsafe_allow_html=True)


apply_styles = inject
