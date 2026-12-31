"""The look of the app: a light workspace, a green accent and rounded white cards."""

import streamlit as st

GREEN = "#0f5c4c"
DARK_GREEN = "#0b3b30"
TEAL = "#2f7d78"
LIME = "#cfe845"
INK = "#14201c"
MUTED = "#6b776f"

_CSS = """
<style>
[data-testid="stHeader"] { background: transparent; height: 0; }
[data-testid="stDecoration"], footer { display: none; }
.block-container { padding: 1.4rem 2rem 3rem; max-width: 1400px; }

/* Sidebar */
[data-testid="stSidebar"] { background: #f4f6f2; border-right: 1px solid #e3e7df; min-width: 260px; }
[data-testid="stSidebarHeader"] { height: 1rem; padding: 0.4rem; }
[data-testid="stSidebar"] [data-testid="stVerticalBlock"] { gap: 0.1rem; }
.brand { display: flex; align-items: center; gap: 10px; font-weight: 700; font-size: 1.1rem; margin: 0 0 14px; }
.brand b { display: inline-grid; place-items: center; width: 34px; height: 34px; border-radius: 10px;
  background: #0b3b30; color: #cfe845; font-size: 1.1rem; }
.group { font-size: 0.68rem; letter-spacing: .09em; text-transform: uppercase; color: #8a958d;
  margin: 14px 0 4px 8px; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a { border-radius: 10px; padding: 5px 10px; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover { background: #e9ede5; }
[data-testid="stSidebar"] [data-testid="stPageLink"] a[aria-current="page"] { background: #fff;
  box-shadow: 0 1px 3px rgba(20,32,28,.08); font-weight: 600; }
[data-testid="stSidebar"] [data-testid="stPageLink"] p { font-size: 0.9rem; }
/* The wrapper is what sticks: the box itself has no room to move inside it. */
[data-testid="stSidebar"] div:has(> .st-key-userbox) { position: sticky; bottom: 0; z-index: 5; }
.st-key-userbox { background: #f4f6f2; padding: 12px 0 10px; gap: 0; }
.st-key-logout, .st-key-logout .stButton { width: 100%; }
[data-testid="stSidebarUserContent"] { padding-bottom: 0; }
.usercard { background: #fff; border: 1px solid #e3e7df; border-radius: 14px 14px 0 0; padding: 11px 14px; }
.usercard .n { font-weight: 650; font-size: .92rem; }
.usercard .r { color: #6b776f; font-size: .8rem; }
.st-key-logout button { width: 100%; justify-content: flex-start; background: #fff; border: 1px solid #e3e7df;
  border-top: 0; border-radius: 0 0 14px 14px; color: #a23b2a; padding-left: 14px; }

/* Page header */
.crumb { color: #6b776f; font-size: .82rem; }
.title { font-size: 1.55rem; font-weight: 700; margin: 0 0 6px; line-height: 1.25; }

/* Cards */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [class*="st-key-card"]),
[class*="st-key-card"] { background: #fff; border-radius: 16px; }
.metric { background: #fff; border: 1px solid #e3e7df; border-radius: 16px; padding: 15px 17px; height: 100%; }
.metric .h { display: flex; align-items: center; gap: 9px; color: #46524b; font-size: .84rem; }
.metric .i { display: inline-grid; place-items: center; width: 30px; height: 30px; border-radius: 9px;
  background: #e7f1ee; color: #0f5c4c; font-size: 1rem; }
.metric { container-type: inline-size; }
.metric .v { font-size: clamp(1.05rem, 13cqi, 1.75rem); font-weight: 700; margin: 9px 0 6px;
  line-height: 1.3; white-space: nowrap; }
.metric .v small { font-size: .82rem; color: #6b776f; font-weight: 500; margin-left: 5px; }
.badge { display: inline-block; border-radius: 999px; padding: 2px 10px; font-size: .74rem; font-weight: 600; }
.good { background: #e3f3e9; color: #17663f; } .warn { background: #fdf1d6; color: #8a5a06; }
.bad { background: #fbe4e0; color: #9c2f1f; } .info { background: #e3eefb; color: #1d4f8f; }
.plain { background: #eef1ea; color: #4d5a52; }
.note { color: #6b776f; font-size: .76rem; margin-left: 6px; }
.rows { display: flex; flex-direction: column; }
.row { display: flex; justify-content: space-between; align-items: center; gap: 10px; padding: 9px 0;
  border-bottom: 1px solid #eef1ea; font-size: .88rem; }
.row:last-child { border-bottom: 0; }

/* Buttons and pill tabs */
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primaryFormSubmit"] {
  background: #0f5c4c; border-color: #0f5c4c; border-radius: 11px; }
[data-testid="stDataFrame"] { border: 1px solid #e3e7df; border-radius: 12px; overflow: hidden; }
</style>
"""

_LOGIN_CSS = """
<style>
.stApp { background: linear-gradient(135deg, #071a15 0%, #0b3b30 55%, #1fa386 100%); }
.block-container { max-width: 1120px; padding-top: 6vh; }
.st-key-loginbox { background: #fff; border-radius: 26px; padding: 14px; box-shadow: 0 24px 60px rgba(0,0,0,.35); }
.st-key-loginform { padding: 40px 46px; }
.st-key-loginform h1 { font-size: 2rem; text-align: center; line-height: 1.2; }
.st-key-loginform input { background: #f4f5f4; }
.st-key-loginform [data-testid="stForm"] { border: 0; padding: 0; }
.st-key-loginform .stFormSubmitButton button { width: 100%; border-radius: 999px; padding: .75rem;
  background: #0b3b30; border-color: #0b3b30; color: #fff; margin-top: 14px; }
.help { text-align: center; color: #6b776f; font-size: .82rem; margin-top: 12px; }
.hero { border-radius: 18px; color: #fff; padding: 54px 46px; min-height: 560px;
  background: radial-gradient(circle at 75% 12%, #21b08d 0%, #12705b 38%, #0b3b30 100%); }
.hero .logo { font-weight: 700; font-size: 1.25rem; margin-bottom: 52px; }
.hero h2 { color: #fff; font-size: 2.5rem; margin: 0; padding: 0; letter-spacing: .01em; }
.hero > p { color: #d5ebe5; margin: 10px 0 34px; }
.feature { display: flex; gap: 20px; margin-bottom: 24px; }
.feature .ico { display: grid; place-items: center; min-width: 54px; height: 54px; border-radius: 13px;
  background: #c9ede4; font-size: 1.4rem; }
.feature b { font-size: 1.05rem; }
.feature div p { color: #d5ebe5; font-size: .9rem; margin: 5px 0 0; }
</style>
"""


def apply() -> None:
    st.html(_CSS)


def apply_login() -> None:
    st.html(_CSS + _LOGIN_CSS)
