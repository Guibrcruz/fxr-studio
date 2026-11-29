"""Shared Streamlit custom-component declarations.

Declaring the component outside a page module keeps Streamlit's caller-frame
lookup valid when the page is executed by ``st.navigation``.
"""
from pathlib import Path

import streamlit.components.v1 as components

ROOT = Path(__file__).resolve().parent

treasury_chart = components.declare_component(
    "treasury_chart",
    path=str(ROOT / "treasury_component"),
)

factor_chart = components.declare_component(
    "factor_chart",
    path=str(ROOT / "factor_component"),
)
