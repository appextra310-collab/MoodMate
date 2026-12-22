import pandas as pd
import streamlit as st

from logic import load_data, analyze, DATA
from styles import admin_hero, apply_styles

apply_styles(admin_page=True)
user = st.session_state.get("user")
if not user or user["role"] != "psychologist":
    st.stop()

admin_hero(
    "Өөрчлөлт илрүүлэх дүрмийн шалгалт",
    "Зохиомол өгөгдөл дээрх илрүүлэлтийн мэдрэг чанар (recall), "
    "эерэг таамаглах утга (precision)-ын шалгалт.",
)

res = analyze(load_data())
truth = pd.read_csv(DATA / "ground_truth.csv", encoding="utf-8")
m = res.merge(truth, on="student_id")
m["flagged"] = m.level.isin(["Улаан", "Шар"])
m["actual"] = m.planted != "none"

tp = int((m.flagged & m.actual).sum())
fp = int((m.flagged & ~m.actual).sum())
fn = int((~m.flagged & m.actual).sum())
recall = tp / (tp + fn) if tp + fn else 0
precision = tp / (tp + fp) if tp + fp else 0

a, b, c, d, e = st.columns(5)
a.metric("Үнэн эерэг (TP)", tp)
b.metric("Хуурамч эерэг (FP)", fp)
c.metric("Хуурамч сөрөг (FN)", fn)
d.metric("Мэдрэг чанар (recall)", f"{recall:.0%}")
e.metric("Эерэг таамаглах утга (precision)", f"{precision:.0%}")

st.markdown('<div class="mm-admin-section-label">Туршилтын бүртгэлүүд</div>', unsafe_allow_html=True)
st.dataframe(
    m[["name", "planted", "level", "z", "reason"]].rename(columns={
        "name": "Сурагч", "planted": "Зориудаар (бодит)",
        "level": "Дүрмийн үр дүн", "z": "z", "reason": "Шалтгаан",
    }),
    width="stretch",
    hide_index=True,
)
