"""
Main Streamlit application for RV monitoring.
"""

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from datetime import datetime, timedelta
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

st.title("📊 RV Monitoring Dashboard")


# Initialize session state
if 'pricing_date' not in st.session_state:
    st.session_state.pricing_date = datetime.now().strftime('%Y-%m-%d')

if 'data_cache' not in st.session_state:
    st.session_state.data_cache = {}

if 'global_key_bonds_only' not in st.session_state:
    st.session_state.global_key_bonds_only = False

if 'global_filter' not in st.session_state:
    st.session_state.global_filter = 'No Filter'


# Sidebar - Global controls
st.sidebar.header("🌍 Global Settings")

# Date picker
pricing_date = st.sidebar.date_input(
    "Pricing Date",
    value=datetime.strptime(st.session_state.pricing_date, '%Y-%m-%d'),
    max_value=datetime.now()
)
st.session_state.pricing_date = pricing_date.strftime('%Y-%m-%d')

# Refresh button
if st.sidebar.button("🔄 Refresh Data", type="primary"):
    st.session_state.data_cache = {}
    st.rerun()

st.sidebar.markdown("---")

# Global key bonds filter
st.session_state.global_key_bonds_only = st.sidebar.checkbox(
    "Key Bonds Only (All Issuers)",
    value=st.session_state.global_key_bonds_only
)

# Global bond filter
st.session_state.global_filter = st.sidebar.selectbox(
    "Bond Filter (All Issuers)",
    options=list(AVAILABLE_FILTERS.keys()),
    index=list(AVAILABLE_FILTERS.keys()).index(st.session_state.global_filter)
)

st.sidebar.markdown("---")
st.sidebar.info("💡 Tip: Use per-issuer overrides in each tab to customize settings for specific issuers.")


def apply_colormap(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    """Apply color mapping to specified numeric columns."""
    def color_func(val):
        if pd.isna(val):
            return ''
        # Normalize to -1 to 1 range for coloring
        cmap = plt.cm.get_cmap(COLORMAP)
        norm_val = np.clip((val + 100) / 200, 0, 1)  # Adjust range as needed
        rgba = cmap(norm_val)
        return f'background-color: rgba({int(rgba[0]*255)}, {int(rgba[1]*255)}, {int(rgba[2]*255)}, 0.3)'
    
    styled = df.style
    for col in columns:
        if col in df.columns:
            styled = styled.applymap(color_func, subset=[col])
    
    return styled


def load_data_with_cache(issuer_code: str, pricing_date: str):
    """Load data with caching to avoid repeated loads."""
    cache_key = f"{issuer_code}_{pricing_date}"
    
    if cache_key not in st.session_state.data_cache:
        with st.spinner(f"Loading data for {issuer_code}..."):
            st.session_state.data_cache[cache_key] = load_issuer_data(issuer_code, pricing_date)
    
    return st.session_state.data_cache[cache_key]


def display_issuer_tab(issuer_code: str, pricing_date: str):
    """Display content for one issuer tab."""
    
    # Load data
    data = load_data_with_cache(issuer_code, pricing_date)
    
    # Per-issuer overrides
    col1, col2, col3, col4 = st.columns([2, 2, 2, 2])
    
    with col1:
        override_key_bonds = st.checkbox(
            f"Override: Key Bonds Only",
            value=False,
            key=f"override_kb_{issuer_code}"
        )
    
    with col2:
        override_filter = st.selectbox(
            f"Override: Bond Filter",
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
    
    # Determine which settings to use
    use_key_bonds_only = override_key_bonds if override_key_bonds else st.session_state.global_key_bonds_only
    
    if override_filter != 'Use Global':
        active_filter = override_filter
    else:
        active_filter = st.session_state.global_filter
    
    # Get key bonds
    key_bonds = get_key_bonds(issuer_code, pricing_date, data)
    
    # Get available ISINs and apply filters
    date_dt = pd.to_datetime(pricing_date)
    available_isins = data['ttm'].loc[date_dt].dropna().index.tolist()
    
    # Apply bond filter
    filter_func = AVAILABLE_FILTERS[active_filter]
    filtered_isins = filter_func(available_isins, data, pricing_date)
    
    # Generate structures
    spreads = generate_spreads(
        data, pricing_date,
        key_bonds_only=use_key_bonds_only,
        key_bonds=key_bonds
    )
    
    flies = generate_flies(
        data, pricing_date,
        key_bonds_only=use_key_bonds_only,
        key_bonds=key_bonds
    )
    
    # Filter structures to only include bonds that pass the filter
    spreads = [(i1, i2) for i1, i2 in spreads if i1 in filtered_isins and i2 in filtered_isins]
    flies = [(i1, i2, i3) for i1, i2, i3 in flies if i1 in filtered_isins and i2 in filtered_isins and i3 in filtered_isins]
    
    # Display summary
    st.info(f"📌 **Active Settings:** Key Bonds: {use_key_bonds_only} | Filter: {active_filter} | Bonds: {len(filtered_isins)} | Spreads: {len(spreads)} | Flies: {len(flies)}")
    
    # Create tabs for different views
    bonds_tab, spreads_tab, flies_tab = st.tabs(["📋 Bonds", "↔️ Spreads", "🦋 Butterflies"])
    
    with bonds_tab:
        st.subheader(f"Bonds - {issuer_code}")
        
        bonds_df = build_bonds_table(
            data, filtered_isins, 'naive', carry_tenor_spreads, pricing_date
        )
        
        if not bonds_df.empty:
            # Columns to colormap
            numeric_cols = [col for col in bonds_df.columns if col.startswith('Dev') or col in ['Y', 'Z', 'RV']]
            
            st.dataframe(
                bonds_df.style.background_gradient(
                    cmap=COLORMAP,
                    subset=numeric_cols,
                    axis=0
                ).format({
                    col: '{:.2f}' for col in numeric_cols
                }),
                use_container_width=True,
                height=600
            )
            
            # Download button
            csv = bonds_df.to_csv(index=False)
            st.download_button(
                label="⬇️ Download Bonds Data",
                data=csv,
                file_name=f"{issuer_code}_bonds_{pricing_date}.csv",
                mime="text/csv"
            )
        else:
            st.warning("No bonds to display.")
    
    with spreads_tab:
        st.subheader(f"Spreads - {issuer_code}")
        
        spreads_df = build_structures_table(
            data, spreads, 'spread', spread_weight_method, carry_tenor_spreads, pricing_date
        )
        
        if not spreads_df.empty:
            numeric_cols = [col for col in spreads_df.columns if col.startswith('Dev') or col in ['Y', 'Z', 'RV', 'gamma']]
            
            st.dataframe(
                spreads_df.style.background_gradient(
                    cmap=COLORMAP,
                    subset=numeric_cols,
                    axis=0
                ).format({
                    col: '{:.4f}' for col in numeric_cols
                }),
                use_container_width=True,
                height=600
            )
            
            csv = spreads_df.to_csv(index=False)
            st.download_button(
                label="⬇️ Download Spreads Data",
                data=csv,
                file_name=f"{issuer_code}_spreads_{pricing_date}.csv",
                mime="text/csv"
            )
        else:
            st.warning("No spreads to display.")
    
    with flies_tab:
        st.subheader(f"Butterflies - {issuer_code}")
        
        flies_df = build_structures_table(
            data, flies, 'fly', fly_weight_method, carry_tenor_flies, pricing_date
        )
        
        if not flies_df.empty:
            numeric_cols = [col for col in flies_df.columns if col.startswith('Dev') or col in ['Y', 'Z', 'RV', 'gamma']]
            
            st.dataframe(
                flies_df.style.background_gradient(
                    cmap=COLORMAP,
                    subset=numeric_cols,
                    axis=0
                ).format({
                    col: '{:.4f}' for col in numeric_cols
                }),
                use_container_width=True,
                height=600
            )
            
            csv = flies_df.to_csv(index=False)
            st.download_button(
                label="⬇️ Download Flies Data",
                data=csv,
                file_name=f"{issuer_code}_flies_{pricing_date}.csv",
                mime="text/csv"
            )
        else:
            st.warning("No butterflies to display.")


# Main content - Create tabs for each issuer
issuer_tabs = st.tabs(ISSUERCODES)

for i, issuer_code in enumerate(ISSUERCODES):
    with issuer_tabs[i]:
        try:
            display_issuer_tab(issuer_code, st.session_state.pricing_date)
        except Exception as e:
            st.error(f"Error loading data for {issuer_code}: {str(e)}")
            st.exception(e)
