"""
Main Streamlit application for RV monitoring.

Performance strategy:
  - Heavy data load + carry calc cached via @st.cache_data (one big init run).
  - Structure generation + table building done per-issuer-tab on demand,
    but all computation is vectorised (no Python for-loops over structures).
  - Tab switching is instant: only re-renders the table, data is already in memory.
"""

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime
from constants import ISSUERCODES, CARRY_TENORS, COLORMAP
from data_prep import load_issuer_data, get_key_bonds, generate_spreads, generate_flies
from structures import build_bonds_table, build_structures_table
from bond_filters import AVAILABLE_FILTERS
import warnings
warnings.filterwarnings('ignore')


# Page config
st.set_page_config(
    page_title="RV Monitoring Dashboard",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.title("RV Monitoring Dashboard")


# -----------------------------------------------------------------------
# Cached data loading — runs once per (issuer, date), survives tab switches
# -----------------------------------------------------------------------

@st.cache_data(ttl=600, show_spinner="Loading data...")
def cached_load_issuer_data(issuer_code: str, pricing_date: str):
    """Load + return issuer data. Cached across reruns."""
    return load_issuer_data(issuer_code, pricing_date)


@st.cache_data(ttl=600, show_spinner=False)
def cached_get_key_bonds(issuer_code: str, pricing_date: str, _data_id: str):
    """Cache key bonds lookup. _data_id forces re-eval when data changes."""
    data = cached_load_issuer_data(issuer_code, pricing_date)
    return get_key_bonds(issuer_code, pricing_date, data)


@st.cache_data(ttl=600, show_spinner=False)
def cached_generate_spreads(
    issuer_code: str, pricing_date: str,
    key_bonds_only: bool, key_bonds_tuple: tuple,
):
    data = cached_load_issuer_data(issuer_code, pricing_date)
    return generate_spreads(
        data, pricing_date,
        key_bonds_only=key_bonds_only,
        key_bonds=list(key_bonds_tuple) if key_bonds_tuple else None,
    )


@st.cache_data(ttl=600, show_spinner=False)
def cached_generate_flies(
    issuer_code: str, pricing_date: str,
    key_bonds_only: bool, key_bonds_tuple: tuple,
):
    data = cached_load_issuer_data(issuer_code, pricing_date)
    return generate_flies(
        data, pricing_date,
        key_bonds_only=key_bonds_only,
        key_bonds=list(key_bonds_tuple) if key_bonds_tuple else None,
    )


@st.cache_data(ttl=600, show_spinner=False)
def cached_build_bonds_table(
    issuer_code: str, pricing_date: str,
    isins_tuple: tuple, weight_method: str, carry_tenor: str,
):
    data = cached_load_issuer_data(issuer_code, pricing_date)
    return build_bonds_table(data, list(isins_tuple), weight_method, carry_tenor, pricing_date)


@st.cache_data(ttl=600, show_spinner=False)
def cached_build_structures_table(
    issuer_code: str, pricing_date: str,
    structures_tuple: tuple, structure_type: str,
    weight_method: str, carry_tenor: str,
):
    data = cached_load_issuer_data(issuer_code, pricing_date)
    return build_structures_table(
        data, [tuple(s) for s in structures_tuple],
        structure_type, weight_method, carry_tenor, pricing_date,
    )


# -----------------------------------------------------------------------
# Session state defaults
# -----------------------------------------------------------------------

if 'pricing_date' not in st.session_state:
    st.session_state.pricing_date = datetime.now().strftime('%Y-%m-%d')

if 'global_key_bonds_only' not in st.session_state:
    st.session_state.global_key_bonds_only = False

if 'global_filter' not in st.session_state:
    st.session_state.global_filter = 'No Filter'


# -----------------------------------------------------------------------
# Sidebar — Global controls
# -----------------------------------------------------------------------

st.sidebar.header("Global Settings")

pricing_date = st.sidebar.date_input(
    "Pricing Date",
    value=datetime.strptime(st.session_state.pricing_date, '%Y-%m-%d'),
    max_value=datetime.now()
)
st.session_state.pricing_date = pricing_date.strftime('%Y-%m-%d')

if st.sidebar.button("Refresh Data", type="primary"):
    st.cache_data.clear()
    st.rerun()

st.sidebar.markdown("---")

st.session_state.global_key_bonds_only = st.sidebar.checkbox(
    "Key Bonds Only (All Issuers)",
    value=st.session_state.global_key_bonds_only
)

st.session_state.global_filter = st.sidebar.selectbox(
    "Bond Filter (All Issuers)",
    options=list(AVAILABLE_FILTERS.keys()),
    index=list(AVAILABLE_FILTERS.keys()).index(st.session_state.global_filter)
)

st.sidebar.markdown("---")
st.sidebar.info("Use per-issuer overrides in each tab to customize settings.")


# -----------------------------------------------------------------------
# Issuer tab rendering
# -----------------------------------------------------------------------

def display_issuer_tab(issuer_code: str, pricing_date: str):
    """Display content for one issuer tab — all computation is cached/vectorised."""

    # Per-issuer overrides
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        override_key_bonds = st.checkbox(
            "Override: Key Bonds Only",
            value=False,
            key=f"override_kb_{issuer_code}"
        )
    with col2:
        override_filter = st.selectbox(
            "Override: Bond Filter",
            options=['Use Global'] + list(AVAILABLE_FILTERS.keys()),
            key=f"override_filter_{issuer_code}"
        )
    with col3:
        spread_weight_method = st.selectbox(
            "Spread Weights",
            options=['naive', 'ttm', 'carry', 'ttm_carry'],
            key=f"spread_weights_{issuer_code}"
        )
    with col4:
        fly_weight_method = st.selectbox(
            "Fly Weights",
            options=['naive', 'ttm', 'carry', 'ttm_carry'],
            key=f"fly_weights_{issuer_code}"
        )

    col5, col6 = st.columns(2)
    with col5:
        carry_tenor_spreads = st.selectbox(
            "Carry Tenor (Spreads)",
            options=CARRY_TENORS,
            key=f"carry_tenor_spreads_{issuer_code}"
        )
    with col6:
        carry_tenor_flies = st.selectbox(
            "Carry Tenor (Flies)",
            options=CARRY_TENORS,
            key=f"carry_tenor_flies_{issuer_code}"
        )

    st.markdown("---")

    # Resolve settings
    use_key_bonds_only = override_key_bonds or st.session_state.global_key_bonds_only
    active_filter = override_filter if override_filter != 'Use Global' else st.session_state.global_filter

    # --- Load data (cached) ---
    data = cached_load_issuer_data(issuer_code, pricing_date)

    # Key bonds
    data_id = f"{issuer_code}_{pricing_date}"
    key_bonds = cached_get_key_bonds(issuer_code, pricing_date, data_id)

    # Available ISINs
    date_dt = pd.to_datetime(pricing_date)
    if date_dt not in data['ttm'].index:
        st.warning(f"No data for {pricing_date}.")
        return

    available_isins = data['ttm'].loc[date_dt].dropna().index.tolist()

    # Apply filter
    filter_func = AVAILABLE_FILTERS[active_filter]
    filtered_isins = filter_func(available_isins, data, pricing_date)

    # Generate structures (cached)
    kb_tuple = tuple(key_bonds) if key_bonds else ()
    spreads = cached_generate_spreads(issuer_code, pricing_date, use_key_bonds_only, kb_tuple)
    flies = cached_generate_flies(issuer_code, pricing_date, use_key_bonds_only, kb_tuple)

    # Filter structures — vectorised set lookups
    filtered_set = set(filtered_isins)
    spreads = [(i1, i2) for i1, i2 in spreads if i1 in filtered_set and i2 in filtered_set]
    flies = [(i1, i2, i3) for i1, i2, i3 in flies if i1 in filtered_set and i2 in filtered_set and i3 in filtered_set]

    st.info(f"Active: Key Bonds={use_key_bonds_only} | Filter={active_filter} | Bonds={len(filtered_isins)} | Spreads={len(spreads)} | Flies={len(flies)}")

    # --- Sub-tabs ---
    bonds_tab, spreads_tab, flies_tab = st.tabs(["Bonds", "Spreads", "Butterflies"])

    with bonds_tab:
        st.subheader(f"Bonds - {issuer_code}")
        bonds_df = cached_build_bonds_table(
            issuer_code, pricing_date, tuple(filtered_isins),
            'naive', carry_tenor_spreads,
        )
        _render_table(bonds_df, f"{issuer_code}_bonds_{pricing_date}")

    with spreads_tab:
        st.subheader(f"Spreads - {issuer_code}")
        if spreads:
            spreads_tuple = tuple(tuple(s) for s in spreads)
            spreads_df = cached_build_structures_table(
                issuer_code, pricing_date, spreads_tuple,
                'spread', spread_weight_method, carry_tenor_spreads,
            )
            _render_table(spreads_df, f"{issuer_code}_spreads_{pricing_date}", fmt='{:.4f}')
        else:
            st.warning("No spreads to display.")

    with flies_tab:
        st.subheader(f"Butterflies - {issuer_code}")
        if flies:
            flies_tuple = tuple(tuple(f) for f in flies)
            flies_df = cached_build_structures_table(
                issuer_code, pricing_date, flies_tuple,
                'fly', fly_weight_method, carry_tenor_flies,
            )
            _render_table(flies_df, f"{issuer_code}_flies_{pricing_date}", fmt='{:.4f}')
        else:
            st.warning("No butterflies to display.")


def _render_table(df: pd.DataFrame, file_prefix: str, fmt: str = '{:.2f}'):
    """Render a styled dataframe with download button."""
    if df.empty:
        st.warning("No data to display.")
        return

    numeric_cols = [
        c for c in df.columns
        if c.startswith('Dev') or c in ('Y', 'Z', 'RV', 'gamma')
    ]
    existing_numeric = [c for c in numeric_cols if c in df.columns]

    if existing_numeric:
        styled = df.style.background_gradient(
            cmap=COLORMAP, subset=existing_numeric, axis=0
        ).format({c: fmt for c in existing_numeric})
        st.dataframe(styled, use_container_width=True, height=600)
    else:
        st.dataframe(df, use_container_width=True, height=600)

    csv = df.to_csv(index=False)
    st.download_button(
        label="Download CSV",
        data=csv,
        file_name=f"{file_prefix}.csv",
        mime="text/csv",
        key=f"dl_{file_prefix}",
    )


# -----------------------------------------------------------------------
# Main — issuer tabs
# -----------------------------------------------------------------------

issuer_tabs = st.tabs(ISSUERCODES)

for i, issuer_code in enumerate(ISSUERCODES):
    with issuer_tabs[i]:
        try:
            display_issuer_tab(issuer_code, st.session_state.pricing_date)
        except Exception as e:
            st.error(f"Error loading data for {issuer_code}: {str(e)}")
            st.exception(e)
