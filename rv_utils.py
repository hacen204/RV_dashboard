"""
Mock rv_utils module for testing.
Replace this with your actual rv_utils implementation.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta


def get_bonds_data(issuer_code: str) -> dict:
    """
    Mock function - returns sample bond data.
    Replace with actual implementation that reads from parquet files.
    """
    # Create sample bonds
    bonds = pd.DataFrame({
        'coupon': [0.0, 0.5, 1.0, 2.5, 3.5, 4.0],
        'maturity': pd.to_datetime([
            '2027-04-25', '2030-05-25', '2033-05-25', 
            '2040-05-25', '2050-05-25', '2055-05-25'
        ]),
        'name': [
            f'{issuer_code} 0.0 04/2027',
            f'{issuer_code} 0.5 05/2030',
            f'{issuer_code} 1.0 05/2033',
            f'{issuer_code} 2.5 05/2040',
            f'{issuer_code} 3.5 05/2050',
            f'{issuer_code} 4.0 05/2055'
        ],
        'length': [3, 5, 7, 10, 10, 10]
    }, index=[f'{issuer_code}0000000{i}' for i in range(1, 7)])
    
    # Create sample time series data
    dates = pd.date_range(end=datetime(2026,9,2), periods=252*10, freq='B')  # 10 years of business days
    isins = bonds.index.tolist()
    
    # Generate sample price data
    np.random.seed(42 + hash(issuer_code) % 1000)
    price = pd.DataFrame(
        np.random.uniform(95, 105, size=(len(dates), len(isins))),
        index=dates,
        columns=isins
    )
    
    # Generate sample yield data
    base_yields = np.array([0.5, 1.0, 1.5, 2.0, 2.3, 2.5])
    Y = pd.DataFrame(
        base_yields + np.random.randn(len(dates), len(isins)) * 0.2,
        index=dates,
        columns=isins
    )
    
    # Generate sample z-spread data
    Z = Y + np.random.uniform(0.1, 0.3, size=(len(dates), len(isins)))
    
    # Generate sample duration data
    ttm_base = np.array([3, 7, 10, 17, 27, 32])
    D = pd.DataFrame(
        np.tile(ttm_base, (len(dates), 1)) * 0.95,  # Approximate duration
        index=dates,
        columns=isins
    )
    
    # Generate sample gamma data
    G = pd.DataFrame(
        np.random.uniform(0.5, 2.0, size=(len(dates), len(isins))),
        index=dates,
        columns=isins
    )
    
    # Generate sample TTM data
    ttm_data = []
    for date in dates:
        ttm_row = []
        for maturity in bonds['maturity']:
            years_to_maturity = (maturity - date).days / 365.25
            ttm_row.append(max(0, years_to_maturity))
        ttm_data.append(ttm_row)
    
    ttm = pd.DataFrame(ttm_data, index=dates, columns=isins)
    
    # Generate sample RV data (rich/cheap indicator)
    RV = pd.DataFrame(
        np.random.randn(len(dates), len(isins)) * 5,  # Random walk RV
        index=dates,
        columns=isins
    )
    
    return {
        'bonds': bonds,
        'price': price,
        'Y': Y,
        'Z': Z,
        'D': D,
        'G': G,
        'ttm': ttm,
        'RV': RV
    }


def carry(isin: str, pricing_date: str, tenor: str) -> float:
    """
    Mock function - returns sample carry.
    Replace with actual implementation.
    
    Carry = forward yield - spot yield (annualized, in bps)
    """
    # Generate deterministic but varied carry based on inputs
    seed = hash(isin + pricing_date + tenor) % 10000
    np.random.seed(seed)
    
    # Typical carry range: -50 to +50 bps
    base_carry = np.random.uniform(-30, 30)
    
    # Add some structure
    if tenor == '3m':
        carry_val = base_carry
    elif tenor == '6m':
        carry_val = base_carry * 1.2
    else:  # 1Y
        carry_val = base_carry * 1.5
    
    return carry_val


def get_key_bonds(issuer_code: str, pricing_date: str) -> list:
    """
    Mock function - returns sample key bonds.
    Replace with actual implementation.
    
    Should return ISINs of benchmark/CTD bonds.
    """
    # For mock: return first 3 bonds as "key bonds"
    return [f'{issuer_code}0000000{i}' for i in range(1, 4)]
