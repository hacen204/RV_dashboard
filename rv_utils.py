"""
Mock rv_utils module for testing.
Replace this with your actual rv_utils implementation.

Generates 41 bonds per issuer with realistic structure:
  3x2Y, 5x3Y, 10x7Y, 10x10Y, 10x30Y, 3x50Y
Each series has 2 issuances: ~1 month ago and ~3 months ago.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta


# Bond distribution per issuer
BOND_SPEC = [
    # (length_label, tenor_years, count)
    (2, 2, 3),
    (3, 3, 5),
    (7, 7, 10),
    (10, 10, 10),
    (30, 30, 10),
    (50, 50, 3),
]

NUM_HISTORY_DAYS = 252 * 10  # 10 years of business days
REFERENCE_DATE = datetime(2026, 9, 2)


def _build_bonds(issuer_code: str, rng: np.random.Generator) -> pd.DataFrame:
    """Build bonds dataframe for an issuer — fully vectorized."""
    rows = []
    idx = 0
    ref = pd.Timestamp(REFERENCE_DATE)

    for length, tenor_years, count in BOND_SPEC:
        for j in range(count):
            idx += 1
            # Stagger maturities: spread issuances across the tenor bucket
            # Two issuance waves: ~1 month ago and ~3 months ago
            if j % 2 == 0:
                issue_offset_days = 30  # issued ~1 month ago
            else:
                issue_offset_days = 90  # issued ~3 months ago

            # Maturity = reference + tenor_years - small stagger per bond in bucket
            stagger_months = (j - count // 2) * 2  # spread maturities a few months apart
            maturity = ref + pd.DateOffset(years=tenor_years, months=stagger_months)

            coupon = round(rng.uniform(0.0, 5.0), 3)
            isin = f"{issuer_code}{idx:08d}"

            rows.append({
                'isin': isin,
                'coupon': coupon,
                'maturity': maturity,
                'length': length,
            })

    df = pd.DataFrame(rows).set_index('isin')
    df['maturity'] = pd.to_datetime(df['maturity'])
    return df


def get_bonds_data(issuer_code: str) -> dict:
    """
    Generate sample bond data for an issuer.
    All time-series are generated via vectorized numpy operations.
    """
    rng = np.random.default_rng(42 + abs(hash(issuer_code)) % 10000)

    bonds = _build_bonds(issuer_code, rng)
    isins = bonds.index.tolist()
    n_bonds = len(isins)

    dates = pd.bdate_range(end=REFERENCE_DATE, periods=NUM_HISTORY_DAYS)
    n_dates = len(dates)

    # --- Vectorised time-series generation ---

    # Price: random walk around 100
    price_noise = rng.standard_normal((n_dates, n_bonds)).cumsum(axis=0) * 0.05
    price = pd.DataFrame(
        100.0 + price_noise,
        index=dates, columns=isins,
    )

    # Yield: base curve + noise
    tenor_years = bonds['length'].values.astype(float)
    # Simple Nelson-Siegel-ish base curve
    base_curve = 0.5 + 2.0 * (1 - np.exp(-tenor_years / 10))  # (n_bonds,)
    yield_noise = rng.standard_normal((n_dates, n_bonds)) * 0.15
    # Small random walk component
    yield_rw = rng.standard_normal((n_dates, n_bonds)).cumsum(axis=0) * 0.005
    Y = pd.DataFrame(
        base_curve[np.newaxis, :] + yield_noise + yield_rw,
        index=dates, columns=isins,
    )

    # Z-spread: yield + small positive spread
    z_spread_base = rng.uniform(0.05, 0.30, size=n_bonds)
    Z = pd.DataFrame(
        Y.values + z_spread_base[np.newaxis, :] + rng.standard_normal((n_dates, n_bonds)) * 0.02,
        index=dates, columns=isins,
    )

    # TTM: vectorised (maturity_j - date_i) / 365.25
    maturities_ns = bonds['maturity'].values.astype('datetime64[ns]')  # (n_bonds,)
    dates_ns = dates.values.astype('datetime64[ns]')  # (n_dates,)
    # Broadcast: (n_dates, n_bonds)
    ttm_days = (maturities_ns[np.newaxis, :] - dates_ns[:, np.newaxis]).astype('timedelta64[D]').astype(float)
    ttm_vals = np.maximum(ttm_days / 365.25, 0.0)
    ttm = pd.DataFrame(ttm_vals, index=dates, columns=isins)

    # Duration: approximate as TTM * discount factor
    D = pd.DataFrame(
        ttm_vals * np.clip(1.0 - Y.values * 0.03, 0.7, 1.0),
        index=dates, columns=isins,
    )

    # Gamma (convexity proxy): roughly duration^2 / 100
    G = pd.DataFrame(
        D.values ** 2 / 100.0 + rng.standard_normal((n_dates, n_bonds)) * 0.05,
        index=dates, columns=isins,
    )

    # RV (rich/cheap): random walk
    RV = pd.DataFrame(
        rng.standard_normal((n_dates, n_bonds)).cumsum(axis=0) * 0.3,
        index=dates, columns=isins,
    )

    return {
        'bonds': bonds,
        'price': price,
        'Y': Y,
        'Z': Z,
        'D': D,
        'G': G,
        'ttm': ttm,
        'RV': RV,
    }


def carry_vectorized(data: dict, tenor: str) -> pd.DataFrame:
    """
    Vectorized carry calculation for ALL bonds and ALL dates at once.
    Returns a DataFrame of carry values (dates x isins).

    Carry ≈ (forward_yield - spot_yield) annualised in bps.
    Mock: deterministic function of yield level + tenor.
    """
    Y = data['Y']
    ttm = data['ttm']

    tenor_months = {'3m': 3, '6m': 6, '1Y': 12}[tenor]
    tenor_frac = tenor_months / 12.0

    # Simple carry model: slope * tenor_fraction + noise based on yield level
    # carry ≈ yield_change per unit time along the curve (roll-down)
    # Use diff of yields as proxy for slope, scaled by tenor
    slope = Y.diff(axis=1).fillna(0.0)
    carry = slope * tenor_frac * 100  # in bps
    # Add small deterministic perturbation based on ttm
    carry = carry + (ttm.values * 0.1 - 1.0) * tenor_frac

    # Mask out bonds with < 6 months to maturity
    carry = carry.where(ttm >= 0.5, np.nan)

    return carry


def get_key_bonds(issuer_code: str, pricing_date: str) -> list:
    """
    Return key bonds: the latest-maturity ISIN per length bucket.
    """
    data = get_bonds_data(issuer_code)
    bonds = data['bonds']
    key = []
    for length in sorted(bonds['length'].unique()):
        subset = bonds[bonds['length'] == length]
        latest = subset['maturity'].idxmax()
        key.append(latest)
    return key
