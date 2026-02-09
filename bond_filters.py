"""
Bond filtering functions.
Each filter takes (isins, data, date) and returns filtered isins.
"""

import pandas as pd
from typing import List, Dict
from datetime import datetime, timedelta


def no_filter(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    """No filtering - return all ISINs."""
    return isins


def liquid_only(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    """Filter to keep only liquid bonds (on-the-run + previous on-the-run)."""
    bonds = data['bonds']
    
    # Get on-the-runs by length
    on_the_runs = []
    for length in bonds['length'].unique():
        length_bonds = bonds[bonds['length'] == length]
        # Latest issued bond for each length
        latest = length_bonds.sort_values('maturity', ascending=False).index[0]
        on_the_runs.append(latest)
        
        # Also include the previous issuance if available
        if len(length_bonds) > 1:
            second_latest = length_bonds.sort_values('maturity', ascending=False).index[1]
            on_the_runs.append(second_latest)
    
    return [isin for isin in isins if isin in on_the_runs]


def maturity_range_filter(
    min_years: float = 2.0, 
    max_years: float = 30.0
) -> callable:
    """
    Returns a filter function that keeps bonds within a TTM range.
    
    Parameters:
    -----------
    min_years : float
        Minimum time to maturity in years
    max_years : float
        Maximum time to maturity in years
    """
    def filter_func(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
        ttms = data['ttm'].loc[date, isins]
        mask = (ttms >= min_years) & (ttms <= max_years)
        return ttms[mask].index.tolist()
    
    return filter_func


def exclude_short_dated(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    """Exclude bonds with less than 1 year to maturity."""
    ttms = data['ttm'].loc[date, isins]
    return ttms[ttms >= 1.0].index.tolist()


def high_coupon_only(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    """Keep only bonds with coupon >= 2%."""
    bonds = data['bonds']
    high_coupon_isins = bonds[bonds['coupon'] >= 2.0].index.tolist()
    return [isin for isin in isins if isin in high_coupon_isins]


def low_coupon_only(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    """Keep only bonds with coupon < 2%."""
    bonds = data['bonds']
    low_coupon_isins = bonds[bonds['coupon'] < 2.0].index.tolist()
    return [isin for isin in isins if isin in low_coupon_isins]


# Registry of available filters
AVAILABLE_FILTERS = {
    'No Filter': no_filter,
    'Liquid Only (OTR + Previous)': liquid_only,
    'Maturity 2-10Y': maturity_range_filter(2.0, 10.0),
    'Maturity 10-30Y': maturity_range_filter(10.0, 30.0),
    'Exclude Short Dated (<1Y)': exclude_short_dated,
    'High Coupon (>=2%)': high_coupon_only,
    'Low Coupon (<2%)': low_coupon_only,
}
