"""
Weight calculation methods for structures (spreads and butterflies).
All weights are in risk space (DV01-weighted).

Supports both single-structure and batch (matrix) computation.
"""

import numpy as np
import pandas as pd
from typing import Literal, Dict, List, Tuple

WeightMethod = Literal['naive', 'ttm', 'carry', 'ttm_carry']


# ---------------------------------------------------------------------------
# Batch (vectorised) weight computation — operates on arrays of structures
# ---------------------------------------------------------------------------

def batch_spread_weights(
    ttm_vals: np.ndarray,
    carry_vals: np.ndarray | None,
    method: WeightMethod,
) -> np.ndarray:
    """
    Compute weights for many spreads at once.

    Parameters
    ----------
    ttm_vals : (N, 2) array of TTM values for each spread leg
    carry_vals : (N, 2) array of carry values (needed for 'carry' / 'ttm_carry')
    method : weight method

    Returns
    -------
    weights : (N, 2) array
    """
    n = ttm_vals.shape[0]

    if method == 'naive':
        w = np.empty((n, 2))
        w[:, 0] = 1.0
        w[:, 1] = -1.0
        return w

    if method == 'ttm':
        t1, t2 = ttm_vals[:, 0], ttm_vals[:, 1]
        s = t1 + t2
        w1 = t2 / s
        w2 = -t1 / s
        return np.column_stack([w1, w2])

    if method == 'carry':
        c1, c2 = carry_vals[:, 0], carry_vals[:, 1]
        diff = c1 - c2
        safe = np.where(np.abs(diff) < 1e-6, 1.0, diff)
        w1 = 1.0 / safe
        w2 = -1.0 / safe
        # Fallback to naive where carry diff is ~0
        mask = np.abs(diff) < 1e-6
        w1[mask] = 1.0
        w2[mask] = -1.0
        return np.column_stack([w1, w2])

    if method == 'ttm_carry':
        t1, t2 = ttm_vals[:, 0], ttm_vals[:, 1]
        s = t1 + t2
        w1_ttm = t2 / s
        w2_ttm = -t1 / s

        c1, c2 = carry_vals[:, 0], carry_vals[:, 1]
        sc = w1_ttm * c1 + w2_ttm * c2
        safe_sc = np.where(np.abs(sc) < 1e-6, 1.0, sc)
        scale = 1.0 / safe_sc
        mask = np.abs(sc) < 1e-6
        scale[mask] = 1.0
        return np.column_stack([w1_ttm * scale, w2_ttm * scale])

    raise ValueError(f"Unknown method: {method}")


def batch_fly_weights(
    ttm_vals: np.ndarray,
    carry_vals: np.ndarray | None,
    method: WeightMethod,
) -> np.ndarray:
    """
    Compute weights for many butterflies at once.

    Parameters
    ----------
    ttm_vals : (N, 3) array of TTM values [wing1, belly, wing2]
    carry_vals : (N, 3) array of carry values
    method : weight method

    Returns
    -------
    weights : (N, 3) array
    """
    n = ttm_vals.shape[0]

    if method == 'naive':
        w = np.empty((n, 3))
        w[:, 0] = -0.5
        w[:, 1] = 1.0
        w[:, 2] = -0.5
        return w

    if method == 'ttm':
        t1, t2, t3 = ttm_vals[:, 0], ttm_vals[:, 1], ttm_vals[:, 2]
        s12 = t1 + t2
        s23 = t2 + t3
        w1 = t2 / s12
        w2 = -t1 / s12 + t3 / s23
        w3 = -t2 / s23
        return np.column_stack([w1, w2, w3])

    if method == 'carry':
        c1, c2, c3 = carry_vals[:, 0], carry_vals[:, 1], carry_vals[:, 2]
        fc = -0.5 * c1 + 1.0 * c2 - 0.5 * c3
        safe_fc = np.where(np.abs(fc) < 1e-6, 1.0, fc)
        scale = 1.0 / safe_fc
        mask = np.abs(fc) < 1e-6
        scale[mask] = 1.0
        return np.column_stack([-0.5 * scale, 1.0 * scale, -0.5 * scale])

    if method == 'ttm_carry':
        t1, t2, t3 = ttm_vals[:, 0], ttm_vals[:, 1], ttm_vals[:, 2]
        s12 = t1 + t2
        s23 = t2 + t3
        w1_ttm = t2 / s12
        w2_ttm = -t1 / s12 + t3 / s23
        w3_ttm = -t2 / s23

        c1, c2, c3 = carry_vals[:, 0], carry_vals[:, 1], carry_vals[:, 2]
        sc = w1_ttm * c1 + w2_ttm * c2 + w3_ttm * c3
        safe_sc = np.where(np.abs(sc) < 1e-6, 1.0, sc)
        scale = 1.0 / safe_sc
        mask = np.abs(sc) < 1e-6
        scale[mask] = 1.0
        return np.column_stack([w1_ttm * scale, w2_ttm * scale, w3_ttm * scale])

    raise ValueError(f"Unknown method: {method}")


def batch_structure_gamma(
    weights: np.ndarray,
    gammas: np.ndarray,
    durations: np.ndarray,
) -> np.ndarray:
    """
    Vectorised gamma for N structures.

    Parameters
    ----------
    weights : (N, k) risk weights
    gammas : (N, k) gamma per bond
    durations : (N, k) duration per bond

    Returns
    -------
    (N,) structure gamma values
    """
    safe_d = np.where(np.abs(durations) < 1e-8, 1.0, durations)
    return np.sum(weights * gammas / safe_d, axis=1)


# ---------------------------------------------------------------------------
# Legacy single-structure API (kept for compatibility, delegates to batch)
# ---------------------------------------------------------------------------

def structure_weights(
    bond_data: Dict[str, pd.DataFrame],
    isins: List[str],
    structure_type: str,
    method: WeightMethod,
    carry_tenor: str = '3m',
    pricing_date: str = None,
) -> np.ndarray:
    """Single-structure weight calculation (delegates to batch)."""
    if pricing_date is None:
        pricing_date = bond_data['ttm'].index[-1]

    date_dt = pd.to_datetime(pricing_date)
    ttm_row = bond_data['ttm'].loc[date_dt, isins].values.reshape(1, -1)

    carry_key = f'carry_{carry_tenor}'
    if carry_key in bond_data and date_dt in bond_data[carry_key].index:
        carry_row = bond_data[carry_key].loc[date_dt, isins].values.reshape(1, -1)
    else:
        carry_row = np.zeros_like(ttm_row)

    if structure_type == 'spread':
        return batch_spread_weights(ttm_row, carry_row, method)[0]
    elif structure_type == 'fly':
        return batch_fly_weights(ttm_row, carry_row, method)[0]
    else:
        raise ValueError(f"Unknown structure_type: {structure_type}")


def calculate_structure_gamma(
    weights: np.ndarray,
    gammas: np.ndarray,
    durations: np.ndarray,
) -> float:
    """Single-structure gamma (legacy wrapper)."""
    return batch_structure_gamma(
        weights.reshape(1, -1),
        gammas.reshape(1, -1),
        durations.reshape(1, -1),
    )[0]
