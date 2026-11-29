"""FXR Studio's market replay and Treasury Yield Trend pages."""
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent
COMPONENT_DIR = ROOT / "fx_replay_component"

st.set_page_config(
    page_title="FXR Studio | FX Replay Simulator",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="collapsed",
)

fxr_replay = components.declare_component("fxr_replay", path=str(COMPONENT_DIR))


def show_market_replay():
    st.markdown(
        """
        <style>
        [data-testid="stHeader"] {background: #0b0e11; border-bottom: 1px solid #232b38;}
        [data-testid="stAppDeployButton"], #MainMenu, footer {display: none !important;}
        [data-testid="stAppViewContainer"] > .main {padding: 0 !important;}
        .block-container {padding: 3.75rem 0 0 !important; max-width: 100% !important;}
        [data-testid="stVerticalBlock"] {gap: 0 !important;}
        iframe {border: none !important; display: block;}
        body {background: #0b0e11;}
        </style>
        """,
        unsafe_allow_html=True,
    )
    if not (COMPONENT_DIR / "data.js").exists():
        st.error(
            "Missing fx_replay_component/data.js. Run `python build_fx_data.py` "
            "once to download the dataset."
        )
        st.stop()
    fxr_replay(key="fxr_replay")


page = st.navigation(
    [
        st.Page(show_market_replay, title="Market Replay", default=True),
        st.Page(
            "views/treasury_yield_trend.py",
            title="Treasury Yield Trend",
            url_path="Treasury_Yield_Trend",
        ),
        st.Page(
            "views/momentum_lowvol.py",
            title="Momentum × Low Vol",
            url_path="Momentum_Low_Vol",
        ),
    ],
    position="top",
)
page.run()
