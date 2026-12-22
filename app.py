import streamlit as st

from auth import authenticate
from mascot import mascot_img
from styles import inject

st.set_page_config(page_title="MoodMate", page_icon=":material/mood:", layout="wide")

if "user" not in st.session_state:
    st.session_state.user = None
inject(login_page=st.session_state.user is None)

if st.session_state.user is None:
    with st.container(key="login_shell"):
        st.markdown(
            '<div class="mm-login-brand">'
            f'{mascot_img("happy", "#FFB74D", 80, "mm-login-mascot")}'
            '<h1>MoodMate</h1></div>'
            '<div class="mm-login-kicker">YOUR MOOD · YOUR SPACE</div>',
            unsafe_allow_html=True,
        )
        st.subheader("Сэтгэл санаагаа тэмдэглэх")
        st.caption("Демо дансаар орж үзээрэй")

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Хэрэглэгчийн нэр", key="login_username")
            password = st.text_input("Нууц үг / PIN", type="password", key="login_password")
            submitted = st.form_submit_button("Нэвтрэх", type="primary", width="stretch")
        if submitted:
            user = authenticate(username, password)
            if user is None:
                st.error("Нэр эсвэл нууц үг буруу байна.")
            elif user["role"] not in ("student", "psychologist"):
                # Багш, админы хэсэг зөвхөн Flask хувилбарт бий. Сэтгэл зүйчийн самбарыг харуулахгүй.
                st.error("Багш, админ Flask хувилбараар нэвтэрнэ үү.")
            else:
                st.session_state.user = user
                st.session_state.family = None
                st.session_state.feeling = None
                st.session_state.step = 1
                st.rerun()
        st.info(
            "Энэ бол туршилтын хувилбар. Бодит нэвтрэлтийн баталгаажуулалт, хууль зүйн "
            "хяналт болон эцэг эх, асран хамгаалагчийн зөвшөөрлийн үйл явц хэрэгжээгүй."
        )
        st.markdown(
            '<div class="mm-login-features">'
            '<div class="mm-login-feature"><div class="mm-login-feature-icon">'
            f'{mascot_img("thinking_smart", "#FFB74D", 40)}</div>'
            '<strong>Өнөөдрийн мэдрэмж</strong><span>Мэдрэмжээ сонгож тэмдэглээрэй</span></div>'
            '<div class="mm-login-feature"><div class="mm-login-feature-icon">'
            f'{mascot_img("happy", "#8FA3C7", 40)}</div>'
            '<strong>Өөрийн Мүүди</strong><span>Дүрээ өөрийнхөөрөө тохируулаарай</span></div>'
            '<div class="mm-login-feature"><div class="mm-login-feature-icon">'
            f'{mascot_img("proud", "#7FD1A0", 40)}</div>'
            '<strong>7 хоногийн ахиц</strong><span>Тэмдэглэлээ эргэн хараарай</span></div>'
            '</div>',
            unsafe_allow_html=True,
        )
else:
    user = st.session_state.user
    if st.sidebar.button("Гарах", width="stretch"):
        st.session_state.user = None
        st.session_state.family = None
        st.session_state.feeling = None
        st.rerun()

    st.sidebar.caption(f"Нэвтэрсэн: {user['username']}")
    if user["role"] == "student":
        student = st.Page("views/student.py", title="Өнөөдөр", icon=":material/mood:", default=True)
        breathing = st.Page(
            "views/breathing.py",
            title="Мүүдитай амьсгалын дасгал",
            icon=":material/air:",
        )
        sleep = st.Page(
            "views/sleep.py",
            title="Нойр ба амралт",
            icon=":material/bedtime:",
        )
        pg = st.navigation([student, breathing, sleep])
    else:
        psychologist = st.Page("views/psychologist.py", title="Сэтгэл зүйчийн самбар", icon=":material/psychology:", default=True)
        algorithm = st.Page("views/algorithm_check.py", title="Алгоритмын шалгалт", icon=":material/analytics:")
        pg = st.navigation([psychologist, algorithm])
    pg.run()
