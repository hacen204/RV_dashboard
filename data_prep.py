"""
Data preparation and carry calculation for RV monitoring.

Design:
  - "init" path: runs once (can be slow), pre-computes carry + rolling stats.
  - "fast" path: on data change, only re-computes the latest row(s).
  - All heavy loops replaced with numpy / pandas vectorised ops.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from datetime import datetime
import os
import pickle

from constants import (
    ISSUERCODES, CARRY_TENORS, DEVIATION_WINDOWS,
    MAX_SPREAD_MATURITY_GAP, MAX_FLY_WING_GAP,
)
import rv_utils


CARRY_DATA_PATH = 'carry_data'


# -----------------------------------------------------------------------
# Bond name formatting (vectorised via apply — tiny df, negligible cost)
# -----------------------------------------------------------------------

def format_bond_name(row: pd.Series) -> str:
    coupon = row['coupon']
    maturity = pd.to_datetime(row['maturity'])
    return f"{coupon:.2f} {maturity.strftime('%m/%Y')}"


# -----------------------------------------------------------------------
# Carry initialisation — fully vectorised, replaces per-date/per-bond loop
# -----------------------------------------------------------------------

def initiate_carry_data(issuer_code: str, force_recalc: bool = False):
    """
    Compute carry for ALL dates × ALL bonds × ALL tenors in one vectorised call.
    Saves result to pickle.
    """
    os.makedirs(CARRY_DATA_PATH, exist_ok=True)
    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')

    if os.path.exists(cache_file) and not force_recalc:
        print(f"Carry data for {issuer_code} already exists. Use force_recalc=True to recalculate.")
        return

    print(f"Initiating carry calculation for {issuer_code}...")
    data = rv_utils.get_bonds_data(issuer_code)

    carry_data = {}
    for tenor in CARRY_TENORS:
        carry_data[f'carry_{tenor}'] = rv_utils.carry_vectorized(data, tenor)

    with open(cache_file, 'wb') as f:
        pickle.dump(carry_data, f)

    print(f"Carry data for {issuer_code} saved to {cache_file}")


def update_carry_data(issuer_code: str, pricing_date: str):
    """
    Incremental carry update for a single date — still vectorised across bonds.
    """
    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')

    if not os.path.exists(cache_file):
        initiate_carry_data(issuer_code)
        return

    with open(cache_file, 'rb') as f:
        carry_data = pickle.load(f)

    data = rv_utils.get_bonds_data(issuer_code)
    date_dt = pd.to_datetime(pricing_date)

    for tenor in CARRY_TENORS:
        key = f'carry_{tenor}'
        full_carry = rv_utils.carry_vectorized(data, tenor)

        if date_dt in full_carry.index:
            new_row = full_carry.loc[[date_dt]]
        else:
            # date not in mock range — skip
            continue

        if date_dt in carry_data[key].index:
            carry_data[key].loc[date_dt] = new_row.iloc[0]
        else:
            carry_data[key] = pd.concat([carry_data[key], new_row])

    with open(cache_file, 'wb') as f:
        pickle.dump(carry_data, f)


# -----------------------------------------------------------------------
# Data loading
# -----------------------------------------------------------------------

def load_issuer_data(issuer_code: str, pricing_date: str = None) -> Dict[str, pd.DataFrame]:
    """
    Load all data for an issuer including carry.
    Fast: just reads pickle + dict merge. No loops.
    """
    data = rv_utils.get_bonds_data(issuer_code)

    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')

    if not os.path.exists(cache_file):
        # Compute on the fly (vectorised) — no pickle yet
        for tenor in CARRY_TENORS:
            data[f'carry_{tenor}'] = rv_utils.carry_vectorized(data, tenor)
    else:
        with open(cache_file, 'rb') as f:
            carry_data = pickle.load(f)
        data.update(carry_data)

    # Display names (vectorised apply on small df)
    data['bonds']['display_name'] = data['bonds'].apply(format_bond_name, axis=1)

    return data


# -----------------------------------------------------------------------
# Key bonds
# -----------------------------------------------------------------------

def get_key_bonds(issuer_code: str, pricing_date: str, data: Dict[str, pd.DataFrame] = None) -> List[str]:
    """Get the latest-maturity ISIN per length bucket."""
    if data is None:
        data = load_issuer_data(issuer_code, pricing_date)

    bonds = data['bonds']
    # Vectorised: groupby + idxmax
    return bonds.groupby('length')['maturity'].idxmax().tolist()


# -----------------------------------------------------------------------
# Structure generation — vectorised with numpy broadcasting
# -----------------------------------------------------------------------

def generate_spreads(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    max_maturity_gap: float = MAX_SPREAD_MATURITY_GAP,
    key_bonds_only: bool = False,
    key_bonds: List[str] = None,
) -> List[Tuple[str, str]]:
    """
    Generate all valid spread pairs using vectorised distance matrix.
    """
    date_dt = pd.to_datetime(pricing_date)
    ttm_series = data['ttm'].loc[date_dt].dropna()
    isins = ttm_series.index.tolist()
    ttm_arr = ttm_series.values  # (n,)
    n = len(isins)

    if n == 0:
        return []

    # Pairwise maturity gap matrix (upper triangle only)
    gap = np.abs(ttm_arr[:, np.newaxis] - ttm_arr[np.newaxis, :])  # (n, n)
    # Upper triangle mask (i < j)
    mask = np.triu(np.ones((n, n), dtype=bool), k=1)
    # Gap constraint
    mask &= gap <= max_maturity_gap

    if key_bonds_only and key_bonds:
        kb_set = set(key_bonds)
        kb_mask = np.array([isin in kb_set for isin in isins])
        # isin2 (column) must be a key bond
        mask &= kb_mask[np.newaxis, :]

    rows, cols = np.where(mask)
    return [(isins[r], isins[c]) for r, c in zip(rows, cols)]


def generate_flies(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    max_wing_gap: float = MAX_FLY_WING_GAP,
    key_bonds_only: bool = False,
    key_bonds: List[str] = None,
) -> List[Tuple[str, str, str]]:
    """
    Generate all valid butterfly combinations using vectorised operations.
    Uses sorted TTM array + broadcasting to find valid (wing1, belly, wing2) triples.
    """
    date_dt = pd.to_datetime(pricing_date)
    ttm_series = data['ttm'].loc[date_dt].dropna()

    # Sort by TTM for efficient generation
    ttm_sorted = ttm_series.sort_values()
    isins = ttm_sorted.index.tolist()
    ttm_arr = ttm_sorted.values
    n = len(isins)

    if n < 3:
        return []

    if key_bonds_only and key_bonds:
        kb_set = set(key_bonds)
        kb_mask = np.array([isin in kb_set for isin in isins])
    else:
        kb_mask = np.ones(n, dtype=bool)

    # For each belly b, find valid wing1 (shorter) and wing2 (longer)
    # Using vectorised gap computation
    # gap[i, j] = ttm[j] - ttm[i]  (since sorted, positive when j > i)
    flies = []
    # Precompute pairwise differences (sorted, so diff[i,j] = ttm[j] - ttm[i])
    diff = ttm_arr[np.newaxis, :] - ttm_arr[:, np.newaxis]  # (n, n)

    for b_idx in range(1, n - 1):
        if not kb_mask[b_idx]:
            continue

        # Valid wing1: indices < b_idx where gap <= max_wing_gap
        left_gaps = diff[: b_idx, b_idx]  # should be negative (wing1 shorter)
        # Actually diff[w1, b] = ttm[b] - ttm[w1] > 0 since sorted
        valid_w1 = np.where((diff[:b_idx, b_idx] > 0) & (diff[:b_idx, b_idx] <= max_wing_gap))[0]

        # Valid wing2: indices > b_idx where gap <= max_wing_gap
        valid_w2 = np.where(
            (diff[b_idx, b_idx+1:] > 0) & (diff[b_idx, b_idx+1:] <= max_wing_gap)
        )[0] + b_idx + 1

        if len(valid_w1) == 0 or len(valid_w2) == 0:
            continue

        # Cartesian product of valid wings
        w1_grid, w2_grid = np.meshgrid(valid_w1, valid_w2, indexing='ij')
        for w1, w2 in zip(w1_grid.ravel(), w2_grid.ravel()):
            flies.append((isins[w1], isins[b_idx], isins[w2]))

    return flies


# -----------------------------------------------------------------------
# Deviations — vectorised rolling
# -----------------------------------------------------------------------

def calculate_deviations(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    field: str = 'RV',
) -> Dict[str, pd.Series]:
    """
    Calculate deviations from rolling means — fully vectorised via pandas rolling.
    Returns one Series per window (cross-section at pricing_date).
    """
    df = data[field]
    date_dt = pd.to_datetime(pricing_date)

    if date_dt not in df.index:
        return {f'Dev{wn}': pd.Series(dtype=float) for wn in DEVIATION_WINDOWS}

    deviations = {}
    current = df.loc[date_dt]

    for window_name, window_days in DEVIATION_WINDOWS.items():
        rolling_mean = df.rolling(window=window_days, min_periods=window_days // 2).mean()
        if date_dt in rolling_mean.index:
            deviations[f'Dev{window_name}'] = current - rolling_mean.loc[date_dt]
        else:
            deviations[f'Dev{window_name}'] = pd.Series(dtype=float)

    return deviations


# -----------------------------------------------------------------------
# Pre-compute all deviations for all fields at once (init path)
# -----------------------------------------------------------------------

def precompute_all_deviations(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
) -> Dict[str, Dict[str, pd.Series]]:
    """
    Pre-compute deviations for Y, Z, RV in one pass.
    Returns nested dict: {field: {window_name: Series}}.
    """
    result = {}
    for field in ('Y', 'Z', 'RV'):
        result[field] = calculate_deviations(data, pricing_date, field)
    return result
