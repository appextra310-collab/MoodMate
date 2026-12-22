import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from feelings import FEELINGS, FAMILIES
from logic import load_data, analyze, RECENT_DAYS, reset_checkins
from styles import admin_hero, apply_styles

apply_styles(admin_page=True)
user = st.session_state.get("user")
if not user or user["role"] != "psychologist":
    st.stop()

school_scope = user["school"]
df = load_data()
df = df[df["school"] == school_scope].copy()
res = analyze(df)

admin_hero(
    "Сэтгэл зүйчийн самбар",
    f"{school_scope} · зөвхөн энэ сургуулийн туршилтын өгөгдөл. "
    "Системийн дохио нь онош биш бөгөөд сэтгэл зүйчийн мэргэжлийн үнэлгээг орлохгүй.",
)

with st.container(key="admin_filters"):
    st.subheader("Шүүлтүүр")
    level = st.pills(
        "Түвшин",
        ["Сургуулиар", "Ангиар", "Бүлгээр", "Сурагч тус бүрээр"],
        default="Сургуулиар",
    )
    days = st.pills(
        "Хугацаа",
        [7, 14, 28],
        format_func=lambda d: f"Сүүлийн {d} хоног",
        default=28,
    )

    schools = sorted(df["school"].dropna().unique())
    selected_school = st.selectbox(
        "Сургууль",
        schools,
        index=schools.index(school_scope) if school_scope in schools else 0,
    )

    selected_class = None
    selected_group = None
    selected_sid = None
    if level in ["Ангиар", "Бүлгээр", "Сурагч тус бүрээр"]:
        classes = sorted(df[df["school"] == selected_school]["class"].dropna().unique())
        selected_class = st.selectbox("Анги", classes)
    if level in ["Бүлгээр", "Сурагч тус бүрээр"]:
        groups = sorted(
            df[(df["school"] == selected_school) & (df["class"] == selected_class)]["group"]
            .dropna()
            .unique()
        )
        selected_group = st.selectbox("Бүлэг", groups)
    if level == "Сурагч тус бүрээр":
        students = df[
            (df["school"] == selected_school)
            & (df["class"] == selected_class)
            & (df["group"] == selected_group)
        ][["student_id", "name"]].drop_duplicates()
        selected_sid = st.selectbox(
            "Сурагч",
            students["student_id"].tolist(),
            format_func=lambda i: students.loc[students.student_id == i, "name"].iloc[0],
        )

subset = df[df["school"] == selected_school].copy()
if selected_class:
    subset = subset[subset["class"] == selected_class]
if selected_group:
    subset = subset[subset["group"] == selected_group]
if selected_sid:
    subset = subset[subset["student_id"] == selected_sid]

max_date = df["date"].max()
period_start = max_date - pd.Timedelta(days=int(days) - 1)
period = subset[subset["date"] >= period_start].copy()

res_subset = res.copy()
ids = subset["student_id"].unique()
res_subset = res_subset[res_subset["student_id"].isin(ids)]

if level != "Сурагч тус бүрээр":
    st.markdown('<div class="mm-admin-section-label">Энэ хугацааны тойм</div>', unsafe_allow_html=True)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Улаан түвшин", int((res_subset.level == "Улаан").sum()))
    c2.metric("Шар түвшин", int((res_subset.level == "Шар").sum()))
    c3.metric("Ногоон түвшин", int((res_subset.level == "Ногоон").sum()))
    c4.metric("Ярилцах хүсэлт", int(res_subset.wants_talk.sum()))

    mean_mood = period["mood"].mean()
    completion = period["date"].nunique() / int(days) if len(period) else 0
    a, b = st.columns(2)
    a.metric("Сэтгэл санааны дундаж үнэлгээ", f"{mean_mood:.1f}" if pd.notna(mean_mood) else "—")
    b.metric("Бүртгэлтэй өдрийн эзлэх хувь", f"{completion:.0%}")

    st.markdown('<div class="mm-admin-section-label">Сэтгэл санааны өөрчлөлт</div>', unsafe_allow_html=True)
    fig = go.Figure()
    trend = period.groupby("date", as_index=False)["mood"].mean()
    fig.add_trace(go.Scatter(x=trend["date"], y=trend["mood"], mode="lines+markers", name="Дундаж"))
    fig.update_yaxes(range=[0.5, 5.5])
    fig.update_layout(height=330, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, width="stretch")

    feeling_to_family = {}
    for family, names in {f: [] for f in FAMILIES}.items():
        pass
    for feeling, info in FEELINGS.items():
        for family in FAMILIES:
            if feeling in [x for x in []]:
                pass
    named_feelings = period[period["feeling"].fillna("") != ""]
    family_counts = []
    from feelings import feelings_of
    for family in FAMILIES:
        count = int(named_feelings["feeling"].isin(feelings_of(family)).sum())
        family_counts.append((family, count))
    dist = pd.DataFrame(family_counts, columns=["Мэдрэмжийн бүлэг", "Тоо"])
    st.subheader("Мэдрэмжийн бүлгүүд")
    st.bar_chart(dist.set_index("Мэдрэмжийн бүлэг"))

    show = pd.DataFrame({
        "Анхаарлын түвшин": res_subset["level"] if "level" in res_subset else "",
        "Сурагч": res_subset["name"],
        "Анги": res_subset["class"],
        "Бүлэг": res_subset["group"],
        "Шалтгаан": res_subset["reason"],
        "Ярилцах хүсэлт": res_subset["wants_talk"].map({1: "Тийм", 0: ""}),
    })
    st.subheader("Анхаарал хандуулах шаардлагатай бүртгэлүүд")
    if len(show):
        st.dataframe(show, width="stretch", hide_index=True)
        for _, row in res_subset[res_subset["level"].isin(["Улаан", "Шар"])].iterrows():
            if st.button(f"{row['name']} — сурагчийн мэдээлэл", key=f"open_{row['student_id']}"):
                st.session_state.selected_student = int(row["student_id"])
                st.rerun()
    st.download_button(
        "CSV тайлан татах",
        show.to_csv(index=False).encode("utf-8-sig"),
        "moodmate_admin.csv",
        "text/csv",
    )
else:
    row = res_subset[res_subset["student_id"] == selected_sid].iloc[0]
    g = subset.sort_values("date")
    fig = go.Figure()
    if pd.notna(row["baseline_mean"]):
        fig.add_hrect(y0=row["baseline_mean"] - row["baseline_sd"],
                      y1=row["baseline_mean"] + row["baseline_sd"],
                      fillcolor="#DFF3E8", opacity=0.25, line_width=0)
        fig.add_hline(y=row["baseline_mean"], line_dash="dash", line_color="green")
    fig.add_trace(go.Scatter(x=g["date"], y=g["mood"], mode="lines+markers", name="Сэтгэл санаа"))
    fig.update_yaxes(range=[0.5, 5.5])
    fig.update_layout(height=360, margin=dict(l=10, r=10, t=20, b=10))
    st.plotly_chart(fig, width="stretch")

    st.write(f"**{row['level']}:** {row['reason']}")
    if row["wants_talk"]:
        st.warning("Ярилцмаар байна.")
    recent_feelings = g[g["feeling"].fillna("") != ""].tail(5)
    st.subheader("Сүүлд тэмдэглэсэн мэдрэмжүүд")
    st.write(", ".join(recent_feelings["feeling"].tolist()) if len(recent_feelings) else "Бүртгэл алга")

    one = g.copy()
    st.download_button(
        "Сурагчийн CSV тайлан татах",
        one.to_csv(index=False).encode("utf-8-sig"),
        f"s{selected_sid:02d}_moodmate.csv",
        "text/csv",
    )

with st.expander("Демо өгөгдлийг шинэчлэх"):
    if st.button("Сурагчдын шинэ бүртгэлийг устгах"):
        reset_checkins()
        st.rerun()
