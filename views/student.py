from html import escape

import pandas as pd
import streamlit as st

from avatar_component import avatar_drag_drop
from advice import SUPPORT_NOTE
from feelings import FAMILIES, FEELINGS, feelings_of
from logic import (
    count_checkin_days,
    load_avatar_customization,
    load_data,
    save_avatar_customization,
    save_checkin,
)
from mascot import (
    ACCESSORY_CATALOG,
    FAMILY_COLOR,
    FAMILY_EXPR,
    FEELING_EXPR,
    anim_for,
    mascot_img,
)
from styles import inject, render_night_mode_toggle


user = st.session_state.get("user")
if not user or user["role"] != "student":
    st.stop()

night_mode = render_night_mode_toggle()
inject(night_mode)

sid = int(user["student_id"])
avatar = load_avatar_customization(sid)
checkin_days = count_checkin_days(sid)
unlocked_ids = {
    item["id"]
    for item in ACCESSORY_CATALOG
    if checkin_days >= item["unlock_days"]
}
avatar_items = [item for item in avatar if item["id"] in unlocked_ids]
df = load_data()
mine = df[df["student_id"] == sid].copy().sort_values("date")
name = mine["name"].iloc[0] if len(mine) else f"Сурагч {sid}"
today = mine["date"].max()
week_start = today - pd.Timedelta(days=6)
week_rows = mine[(mine["date"] >= week_start) & (mine["date"] <= today)]
week_count = int(week_rows["date"].nunique())

COLORS = {
    "Ууртай": "#FDE2E4",
    "Айсан": "#FFE9D6",
    "Баяртай": "#FFF0DD",
    "Хүчтэй": "#E8EDF8",
    "Тайван": "#DFF3E8",
    "Гунигтай": "#DDECF7",
}

if "step" not in st.session_state:
    st.session_state.step = 1
if "family" not in st.session_state:
    st.session_state.family = None
if "feeling" not in st.session_state:
    st.session_state.feeling = None
if "checkin_response" not in st.session_state:
    st.session_state.checkin_response = None

if st.session_state.step in (3, 4) and (
    st.session_state.family not in FAMILIES or st.session_state.feeling not in FEELINGS
):
    st.session_state.step = 1
    st.session_state.family = None
    st.session_state.feeling = None
    st.session_state.checkin_response = None

if st.session_state.step in (1, 2):
    prompt = (
        "Өнөөдөр өөрийгөө хэрхэн мэдэрч байгаагаа сонгоорой."
        if st.session_state.step == 1
        else "Сонгосон бүлэгтээ тохирох мэдрэмжээ сонгоорой."
    )
    st.markdown(
        '<section class="mm-student-hero">'
        '<div><div class="mm-student-kicker">ӨНӨӨДРИЙН ЗАМ</div>'
        f'<h1>Өдрийн мэнд, {escape(name)}!</h1><p>{prompt}</p></div>'
        '<div class="mm-student-summary"><span>Энэ долоо хоногт</span>'
        f'<strong>{week_count}/7</strong><span>өдөр мэдрэмжээ тэмдэглэсэн</span></div>'
        '</section>',
        unsafe_allow_html=True,
    )

if st.session_state.step == 1:
    st.markdown('<div class="step-label">1/2 · Мэдрэмжийн бүлгээ сонгоорой</div>', unsafe_allow_html=True)
    families = list(FAMILIES)
    with st.container(key="fam_grid"):
        for i in range(0, len(families), 2):
            cols = st.columns(2)
            for col, family in zip(cols, families[i:i+2]):
                with col:
                    st.markdown(
                        f'<div class="mm-family-card" style="background:{COLORS[family]}">'
                        f'{mascot_img(FAMILY_EXPR[family], FAMILY_COLOR[family], 100, anim_for(FAMILY_EXPR[family]), avatar_items)}'
                        f'<div>{family}</div></div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        family,
                        key=f"family_choice_{families.index(family)}",
                        width="stretch",
                    ):
                        st.session_state.family = family
                        st.session_state.feeling = None
                        st.session_state.checkin_response = None
                        st.session_state.step = 2
                        st.rerun()
elif st.session_state.step == 2:
    family = st.session_state.family
    st.markdown('<div class="step-label">2/2 · Төрж буй мэдрэмжээ тодорхойлоорой</div>', unsafe_allow_html=True)
    options = feelings_of(family)
    with st.container(key="feel_grid"):
        for i in range(0, len(options), 2):
            cols = st.columns(2)
            for col, feeling in zip(cols, options[i:i+2]):
                with col:
                    expr = FEELING_EXPR[feeling]
                    st.markdown(
                        f'<div class="mm-feeling-card">'
                        f'<div class="mm-feeling-sticker">'
                        f'{mascot_img(expr, FAMILY_COLOR[family], 88, anim_for(expr), avatar_items)}</div>'
                        f'<div class="mm-feeling-name">{feeling}</div></div>',
                        unsafe_allow_html=True,
                    )
                    if st.button(
                        feeling,
                        key=f"feeling_choice_{options.index(feeling)}",
                        width="stretch",
                    ):
                        st.session_state.feeling = feeling
                        st.session_state.checkin_response = None
                        info = FEELINGS[feeling]
                        talk_key = f"talk_{sid}_{feeling}"
                        save_checkin(sid, info["score"], st.session_state.get(talk_key, False), feeling)
                        st.session_state.step = 3
                        st.rerun()

elif st.session_state.step in (3, 4):
    family = st.session_state.family
    feeling = st.session_state.feeling
    info = FEELINGS[feeling]
    expr = FEELING_EXPR[feeling]
    mascot = mascot_img(
        expr,
        FAMILY_COLOR[family],
        180 if st.session_state.step == 3 else 220,
        "mm-result-mascot " + anim_for(expr),
        avatar_items,
    )

    if st.session_state.step == 3:
        st.title("Мэдрэмж тэмдэглэгдлээ")
        st.markdown(
            f'<div class="mood-card" style="text-align:center">'
            f'<div>{mascot}</div>'
            f'<h2 style="margin:6px 0">{feeling}</h2>'
            '<p>Чиний мэдрэмж чухал.</p></div>',
            unsafe_allow_html=True,
        )
        if st.button("Мэдрэмжийн тайлбар, зөвлөмжийг харах", type="primary", width="stretch"):
            st.session_state.step = 4
            st.rerun()
    else:
        st.title("Мэдрэмжийн тухай ба өөртөө туслах арга")
        st.markdown(
            f'<div class="mood-card">'
            f'<div>{mascot}</div>'
            f'<h2 style="margin:6px 0">{feeling}</h2>'
            f'<p><strong>Мэдрэмжийн тайлбар</strong><br>{info["explain"]}</p>'
            f'<div class="mood-advice">'
            f'<strong>Өөртөө туслах арга</strong><br>{info["advice"]}</div></div>',
            unsafe_allow_html=True,
        )
        if info["score"] <= 2:
            st.info(SUPPORT_NOTE)

        response = st.session_state.checkin_response
        if response is None:
            st.write("Уншсаны дараа өөрт тохирох нэг сонголтыг сонгоорой.")
            if st.button("Ойлголоо", key="response_ok", width="stretch"):
                response = "ok"
            elif st.button("Зөвлөгөөг туршаад үзье", key="response_try_advice", width="stretch"):
                response = "try_advice"
            elif st.button("Сэтгэл зүйчтэй ярилцмаар байна", key="response_talk", width="stretch"):
                response = "talk"

            if response is not None:
                st.session_state.checkin_response = response
                if response == "talk":
                    st.session_state[f"talk_{sid}_{feeling}"] = True
                    save_checkin(sid, info["score"], True, feeling)
                st.rerun()
        else:
            response_messages = {
                "ok": "Ойлголоо. Мэдрэмжээ анзаарч, бүртгэсэнд баярлалаа.",
                "try_advice": "Энэ аргыг өөрт эвтэйхэн байдлаар туршаад үзээрэй.",
                "talk": "Ярилцах хүсэлтийг тэмдэглэлд бүртгэлээ. Сургуулийн сэтгэл зүйчтэй холбогдоорой.",
            }
            st.success(response_messages[response])
            if st.button("Дуусгах", type="primary", width="stretch"):
                st.session_state.step = 1
                st.session_state.family = None
                st.session_state.feeling = None
                st.session_state.checkin_response = None
                st.rerun()

if st.session_state.step in (1, 2):
    checkin_days = count_checkin_days(sid)
    unlocked_ids = {
        item["id"]
        for item in ACCESSORY_CATALOG
        if checkin_days >= item["unlock_days"]
    }
    avatar_items = [item for item in avatar if item["id"] in unlocked_ids]
    catalog = [
        {**item, "unlocked": item["id"] in unlocked_ids}
        for item in ACCESSORY_CATALOG
    ]

    with st.expander("Мүүдигаа өөрийнхөөрөө тохируулах", expanded=True):
        upcoming = [item for item in ACCESSORY_CATALOG if item["unlock_days"] > checkin_days]
        if upcoming:
            next_days = min(item["unlock_days"] for item in upcoming)
            next_names = [
                item["name"] for item in upcoming
                if item["unlock_days"] == next_days
            ]
            remaining = next_days - checkin_days
            st.caption(
                f"Та {checkin_days} өөр өдөр мэдрэмжээ тэмдэглэжээ. Дараагийн "
                f"сонголтыг нээхэд дахиад {remaining} өдөр хэрэгтэй: "
                f"{', '.join(next_names)} нээгдэнэ."
            )
        else:
            st.caption("Туршилтын хувилбарт бүх хэрэгсэл нээлттэй.")
        if upcoming:
            st.progress(min(checkin_days / 30, 1.0))

        preview_family = st.session_state.get("family") or "Баяртай"
        preview_feeling = st.session_state.get("feeling")
        preview_expr = FEELING_EXPR.get(preview_feeling, FAMILY_EXPR[preview_family])
        new_avatar_items = avatar_drag_drop(
            catalog=catalog,
            layout=avatar_items,
            expr=preview_expr,
            color=FAMILY_COLOR[preview_family],
            night_mode=night_mode,
            key=f"avatar_drag_drop_{sid}",
        )
        new_avatar_items = [
            item for item in new_avatar_items if item["id"] in unlocked_ids
        ]
        if new_avatar_items != avatar_items:
            save_avatar_customization(sid, new_avatar_items, unlocked_ids)
            st.rerun()

    st.divider()
    last7 = mine[mine["date"] >= today - pd.Timedelta(days=6)].tail(7)
    mood_mascots = {
        1: ("cry", "#8EC5F0"),
        2: ("sad_small", "#8EC5F0"),
        3: ("calm", "#8FA3C7"),
        4: ("happy", "#7FD1A0"),
        5: ("joy_big", "#FFB74D"),
    }
    week_mascots = []
    for _, row in last7.iterrows():
        mood = int(row["mood"])
        expr, color = mood_mascots.get(mood, ("thinking", "#A99AFF"))
        day = row["date"].strftime("%Y-%m-%d")
        week_mascots.append(
            f'<span title="{day}">{mascot_img(expr, color, 44, "mm-week-mascot")}</span>'
        )
    st.markdown(
        '<div class="mm-week-card"><div class="mm-week-card-label">ТАНЫ ӨНГӨРСӨН 7 ХОНОГ</div>'
        '<div class="mm-week-moods">' + "".join(week_mascots) + '</div></div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        '<div class="mm-wellness-section">АМРАЛТ, ТАЙВШРАЛ</div>',
        unsafe_allow_html=True,
    )
    breathing_col, sleep_col = st.columns(2)
    with breathing_col:
        st.page_link(
            "views/breathing.py",
            label="Мүүдитай амьсгалын дасгал",
            icon=":material/air:",
            width="stretch",
        )
    with sleep_col:
        st.page_link(
            "views/sleep.py",
            label="Нойр ба амралт",
            icon=":material/bedtime:",
            width="stretch",
        )
