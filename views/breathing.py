from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from mascot import mascot_img
from styles import inject, render_night_mode_toggle

user = st.session_state.get("user")
if not user or user["role"] != "student":
    st.stop()

night_mode = render_night_mode_toggle()
inject(night_mode)

st.markdown(
    '<section class="mm-wellness-hero">'
    '<div><div class="mm-wellness-kicker">МҮҮДИ · 4–4–4 ХЭМНЭЛ</div>'
    '<h1>Мүүдитай амьсгалын дасгал</h1>'
    '<p>Дөрвөн хэмнэлээр Мүүдитай хамт тайвшраарай.</p>'
    '</div></section>',
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="mm-wellness-tip">'
    '<strong>Хэрхэн хийх вэ?</strong>'
    '<p>Хамраараа зөөлөн амьсгалаа аваарай, амьсгалаа түгжээрэй, '
    'амаараа амьсгалаа зөөлөн үлээж гаргаарай. '
    'Амьсгалаа барихад тухгүй бол тэр алхмыг алгасаарай. '
    'Толгой эргэх эсвэл тухгүй санагдвал шууд зогсоод хэвийн амьсгалаарай.</p></div>',
    unsafe_allow_html=True,
)

component_path = Path(__file__).parent.parent / "components" / "breathing_guide" / "index.html"
component_html = component_path.read_text(encoding="utf-8")
theme = "night" if night_mode else "day"
component_html = component_html.replace('class="theme-placeholder"', f'class="{theme}"')
component_html = component_html.replace(
    "<!-- MUDI_IMAGE -->",
    mascot_img("calm", "#7FD1A0", 220, "breathing-mudi"),
)
if hasattr(st, "iframe"):
    st.iframe(component_html, width="stretch", height=540)
else:
    components.html(component_html, height=540, scrolling=False)
