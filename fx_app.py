"""Streamlit shell for the FXR Studio replay simulator.

The simulator itself is a self-contained HTML/JS component. Python only serves
the static component and hides the Streamlit chrome so the app fills the window.
"""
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

st.markdown(
    """
    <style>
    [data-testid="stHeader"], [data-testid="stToolbar"], #MainMenu, footer {
        display: none !important;
    }
    [data-testid="stAppViewContainer"] > .main {
        padding: 0 !important;
    }
    .block-container {
        padding: 0 !important;
        max-width: 100% !important;
    }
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

fxr_replay = components.declare_component("fxr_replay", path=str(COMPONENT_DIR))
fxr_replay(key="fxr_replay")
