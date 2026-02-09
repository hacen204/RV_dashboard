"""
Calculate structure metrics (spreads and butterflies).

All table-building is vectorised:
  - Weights computed in batch via weights.batch_*_weights
  - Current values computed via matrix multiply (weights @ field_values)
  - Deviations computed via pre-computed rolling means
  - No per-structure Python loops for metrics
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple

from weights import (
    batch_spread_weights, batch_fly_weights, batch_structure_gamma,
)
from data_prep import calculate_deviations, precompute_all_deviations
from constants import DEVIATION_WINDOWS


# -----------------------------------------------------------------------
# Vectorised structure table builders
# -----------------------------------------------------------------------

def build_structures_table(
    data: Dict[str, pd.DataFrame],
    structures: List[Tuple],
    structure_type: str,
    weight_method: str,
    carry_tenor: str,
    pricing_date: str,
) -> pd.DataFrame:
    """
    Build a table with all structure metrics — fully vectorised.

    Instead of looping over each structure and calling per-structure functions,
    we gather all ISINs into index arrays and do batch numpy operations.
    """
    if not structures:
        return pd.DataFrame()

    date_dt = pd.to_datetime(pricing_date)
    n_structs = len(structures)
    k = len(structures[0])  # 2 for spreads, 3 for flies

    # --- Gather ISIN indices into (N, k) array ---
    isin_matrix = np.array(structures)  # (N, k) string array

    # --- Look up TTM, carry, field values for all legs at once ---
    def _lookup(field_df, isin_mat):
        """Look up values for (N, k) ISINs at date_dt. Returns (N, k) float array."""
        if date_dt not in field_df.index:
            return np.full(isin_mat.shape, np.nan)
        row = field_df.loc[date_dt]
        # Vectorised: reindex gets values for all ISINs at once
        flat = row.reindex(isin_mat.ravel()).values
        return flat.reshape(isin_mat.shape)

    ttm_vals = _lookup(data['ttm'], isin_matrix)

    carry_key = f'carry_{carry_tenor}'
    if carry_key in data:
        carry_vals = _lookup(data[carry_key], isin_matrix)
    else:
        carry_vals = np.zeros_like(ttm_vals)

    # --- Batch weight computation ---
    if structure_type == 'spread':
        weights = batch_spread_weights(ttm_vals, carry_vals, weight_method)
    else:
        weights = batch_fly_weights(ttm_vals, carry_vals, weight_method)

    # --- Current values: w @ field for each field ---
    result = {
        'Structure': [],
        'ISINs': [],
        'Weights': [],
    }

    # Display names
    bonds = data['bonds']
    display_names = bonds['display_name']

    # Build structure names vectorised (list comp is fast for strings)
    if structure_type == 'spread':
        result['Structure'] = [
            f"{display_names.get(s[0], s[0])} - {display_names.get(s[1], s[1])}"
            for s in structures
        ]
    else:
        result['Structure'] = [
            f"{display_names.get(s[0], s[0])} / {display_names.get(s[1], s[1])} / {display_names.get(s[2], s[2])}"
            for s in structures
        ]

    result['ISINs'] = [' | '.join(s) for s in structures]
    result['Weights'] = [' | '.join(f"{w:.4f}" for w in row) for row in weights]

    # --- Compute field values: sum(weights * field_values) vectorised ---
    for field in ('Y', 'Z', 'RV'):
        field_vals = _lookup(data[field], isin_matrix)  # (N, k)
        result[field] = np.sum(weights * field_vals, axis=1)

    # --- Carry for all tenors ---
    for tenor in ('3m', '6m', '1Y'):
        ckey = f'carry_{tenor}'
        if ckey in data:
            c_vals = _lookup(data[ckey], isin_matrix)
            result[ckey] = np.sum(weights * c_vals, axis=1)
        else:
            result[ckey] = np.full(n_structs, np.nan)

    # --- Gamma ---
    g_vals = _lookup(data['G'], isin_matrix)
    d_vals = _lookup(data['D'], isin_matrix)
    result['gamma'] = batch_structure_gamma(weights, g_vals, d_vals)

    # --- Deviations: pre-compute rolling means for each field, then apply weights ---
    for field in ('Y', 'Z', 'RV'):
        field_df = data[field]
        if date_dt not in field_df.index:
            for wn in DEVIATION_WINDOWS:
                result[f'Dev{field}_{wn}'] = np.full(n_structs, np.nan)
            continue

        current_vals = _lookup(field_df, isin_matrix)  # (N, k)
        current_struct = np.sum(weights * current_vals, axis=1)  # (N,)

        for window_name, window_days in DEVIATION_WINDOWS.items():
            rolling_mean_df = field_df.rolling(
                window=window_days, min_periods=window_days // 2
            ).mean()

            if date_dt in rolling_mean_df.index:
                mean_vals = _lookup(rolling_mean_df, isin_matrix)  # (N, k)
                mean_struct = np.sum(weights * mean_vals, axis=1)  # (N,)
                result[f'Dev{field}_{window_name}'] = current_struct - mean_struct
            else:
                result[f'Dev{field}_{window_name}'] = np.full(n_structs, np.nan)

    return pd.DataFrame(result)


def build_bonds_table(
    data: Dict[str, pd.DataFrame],
    isins: List[str],
    weight_method: str,
    carry_tenor: str,
    pricing_date: str,
) -> pd.DataFrame:
    """
    Build a table with bond-level metrics — vectorised.
    No per-bond loops: uses pandas reindex / loc operations on whole arrays.
    """
    if not isins:
        return pd.DataFrame()

    date_dt = pd.to_datetime(pricing_date)
    bonds = data['bonds']
    isin_arr = np.array(isins)
    n = len(isins)

    # --- Static bond info (from bonds df, all at once) ---
    bonds_sub = bonds.reindex(isins)
    result = pd.DataFrame({
        'ISIN': isins,
        'Name': bonds_sub['display_name'].values,
        'Coupon': bonds_sub['coupon'].values,
        'Maturity': bonds_sub['maturity'].values,
        'Length': bonds_sub['length'].values,
    })

    # --- Time-series fields at pricing date ---
    def _row_vals(field_key):
        df = data[field_key]
        if date_dt in df.index:
            return df.loc[date_dt].reindex(isins).values
        return np.full(n, np.nan)

    result['TTM'] = _row_vals('ttm')

    for field in ('price', 'Y', 'Z', 'RV', 'D', 'G'):
        result[field] = _row_vals(field)

    for tenor in ('3m', '6m', '1Y'):
        ckey = f'carry_{tenor}'
        result[ckey] = _row_vals(ckey) if ckey in data else np.full(n, np.nan)

    # --- Deviations (vectorised) ---
    devs_all = precompute_all_deviations(data, pricing_date)
    for field in ('Y', 'Z', 'RV'):
        for window_name in DEVIATION_WINDOWS:
            dev_key = f'Dev{window_name}'
            if dev_key in devs_all[field]:
                dev_series = devs_all[field][dev_key]
                result[f'Dev{field}_{window_name}'] = dev_series.reindex(isins).values
            else:
                result[f'Dev{field}_{window_name}'] = np.full(n, np.nan)

    # --- Weight column ---
    if weight_method == 'carry':
        carry_vals = _row_vals(f'carry_{carry_tenor}')
        safe_carry = np.where(
            (np.abs(carry_vals) < 1e-6) | np.isnan(carry_vals),
            1.0,
            carry_vals,
        )
        w = np.where(
            (np.abs(carry_vals) < 1e-6) | np.isnan(carry_vals),
            1.0,
            1.0 / safe_carry,
        )
        result['Weight'] = w
    else:
        result['Weight'] = 1.0

    return result
