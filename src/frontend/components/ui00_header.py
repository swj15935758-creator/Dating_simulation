import streamlit as st
from session import S, logout, go
from ui_actions import act, call


def header(title):
    st.title(title)


def account_header(page=None):

    if not S.user:
        return

    language = S.get("language", "ko")

    # 홈 버튼을 표시할 페이지
    show_home = page in (
        "characters",
        "history",
        "history_detail",
        "history_analysis"
    )

    st.html("""
        <style>

        .st-key-account_header [data-testid="stHorizontalBlock"] {
            align-items: center !important;
        }

        .st-key-account_actions {
            width: 220px !important;
            max-width: 100% !important;
            margin-left: auto !important;
        }

        .st-key-account_actions [data-testid="stButton"] {
            display: flex !important;
            justify-content: flex-end !important;
            width: 100% !important;
        }

        .st-key-account_actions button {
            width: 100px !important;
            min-height: 36px !important;
            height: 36px !important;

            margin: 0 0 0 auto !important;
            padding: 0 10px !important;

            background: #ffffff !important;
            color: #963c58 !important;

            border: 1px solid #dccdd3 !important;
            border-radius: 20px !important;

            font-size: 14px !important;
            font-weight: 500 !important;

            display: flex !important;
            align-items: center !important;
            justify-content: center !important;
        }

        .st-key-account_actions button p {
            font-size: 14px !important;
            color: inherit !important;
        }

        .st-key-account_actions button:hover {
            background: #963c58 !important;
            border-color: #963c58 !important;
            color: #ffffff !important;
        }

        </style>
    """)

    left, right = st.columns(
        [7, 3],
        vertical_alignment="center"
    )

    # 사용자 이름
    with left:

        if page != "game_guide":
            st.caption(
                S.user["name"]
                + ("님" if language == "ko" else "")
            )

    # 상단 우측 버튼
    with right:
        with st.container(key="account_actions"):

            # 홈 버튼이 필요한 페이지
            if show_home:

                home_col, logout_col = st.columns(
                    [1, 1],
                    gap="small",
                    vertical_alignment="center"
                )

                with home_col:

                    if st.button(
                        "홈으로" if language == "ko" else "Home",
                        key="account_home_btn"
                    ):
                        S.pop("guide_intro_open", None)
                        go("game_guide")

            # 홈 버튼이 필요 없는 페이지
            else:

                logout_col = st.container()

            # 로그아웃 버튼
            with logout_col:

                if st.button(
                    "로그아웃" if language == "ko" else "Logout",
                    key="account_logout_btn"
                ):

                    ok, _ = act(
                        lambda: call("POST", "/auth/logout")
                    )

                    if ok:
                        logout()