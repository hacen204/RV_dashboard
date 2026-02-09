"""
Data preparation and carry calculation for RV monitoring.
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from datetime import datetime, timedelta
import os
import pickle
from constants import ISSUERCODES, CARRY_TENORS, DEVIATION_WINDOWS, MAX_SPREAD_MATURITY_GAP, MAX_FLY_WING_GAP
from weights import structure_weights, calculate_structure_gamma
import rv_utils


CARRY_DATA_PATH = 'carry_data'


def format_bond_name(row: pd.Series) -> str:
    """
    Format bond name for display.
    
    Parameters:
    -----------
    row : pd.Series
        Row from bonds dataframe with 'coupon' and 'maturity' columns
        
    Returns:
    --------
    formatted_name : str
        E.g., "2.5 04/2055"
    """
    coupon = row['coupon']
    maturity = pd.to_datetime(row['maturity'])
    return f"{coupon:.2f} {maturity.strftime('%m/%Y')}"


def initiate_carry_data(issuer_code: str, force_recalc: bool = False):
    """
    Initialize carry data for an issuer by calculating it for all historical dates.
    Saves to disk to avoid recalculation.
    
    Parameters:
    -----------
    issuer_code : str
        Issuer code (e.g., 'FR')
    force_recalc : bool
        If True, recalculate even if cached data exists
    """
    os.makedirs(CARRY_DATA_PATH, exist_ok=True)
    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')
    
    if os.path.exists(cache_file) and not force_recalc:
        print(f"Carry data for {issuer_code} already exists. Use force_recalc=True to recalculate.")
        return
    
    print(f"Initiating carry calculation for {issuer_code}...")
    
    # Load bond data
    data = rv_utils.get_bonds_data(issuer_code)
    bonds = data['bonds']
    price_df = data['price']
    
    # Initialize carry dataframes
    carry_data = {}
    for tenor in CARRY_TENORS:
        carry_data[f'carry_{tenor}'] = pd.DataFrame(
            index=price_df.index,
            columns=price_df.columns,
            dtype=float
        )
    
    # Calculate carry for each date and bond
    total_calculations = len(price_df.index) * len(bonds.index)
    calc_count = 0
    
    for date in price_df.index:
        date_str = date.strftime('%Y-%m-%d') if isinstance(date, pd.Timestamp) else str(date)
        
        for isin in bonds.index:
            # Check if price exists and bond has more than 6 months to maturity
            if pd.notna(price_df.loc[date, isin]):
                maturity = pd.to_datetime(bonds.loc[isin, 'maturity'])
                date_dt = pd.to_datetime(date)
                
                months_to_maturity = (maturity - date_dt).days / 30.44
                
                if months_to_maturity >= 6:
                    # Calculate carry for each tenor
                    for tenor in CARRY_TENORS:
                        try:
                            carry = rv_utils.carry(isin, date_str, tenor)
                            carry_data[f'carry_{tenor}'].loc[date, isin] = carry
                        except Exception as e:
                            # Skip if calculation fails
                            pass
            
            calc_count += 1
            if calc_count % 10000 == 0:
                print(f"  Progress: {calc_count}/{total_calculations} ({100*calc_count/total_calculations:.1f}%)")
    
    # Save to disk
    with open(cache_file, 'wb') as f:
        pickle.dump(carry_data, f)
    
    print(f"Carry data for {issuer_code} saved to {cache_file}")


def update_carry_data(issuer_code: str, pricing_date: str):
    """
    Update carry data for a specific pricing date (incremental update).
    
    Parameters:
    -----------
    issuer_code : str
        Issuer code (e.g., 'FR')
    pricing_date : str
        Date in YYYY-MM-DD format
    """
    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')
    
    # Load existing carry data
    if os.path.exists(cache_file):
        with open(cache_file, 'rb') as f:
            carry_data = pickle.load(f)
    else:
        print(f"No existing carry data for {issuer_code}. Running initiate_carry_data first...")
        initiate_carry_data(issuer_code)
        with open(cache_file, 'rb') as f:
            carry_data = pickle.load(f)
    
    # Load bond data
    data = rv_utils.get_bonds_data(issuer_code)
    bonds = data['bonds']
    price_df = data['price']
    
    date_dt = pd.to_datetime(pricing_date)
    
    # Ensure date exists in index
    for tenor in CARRY_TENORS:
        key = f'carry_{tenor}'
        if date_dt not in carry_data[key].index:
            # Add new row
            new_row = pd.Series(index=carry_data[key].columns, dtype=float)
            carry_data[key].loc[date_dt] = new_row
    
    # Calculate carry for this date
    for isin in bonds.index:
        if pd.notna(price_df.loc[date_dt, isin]):
            maturity = pd.to_datetime(bonds.loc[isin, 'maturity'])
            months_to_maturity = (maturity - date_dt).days / 30.44
            
            if months_to_maturity >= 6:
                for tenor in CARRY_TENORS:
                    try:
                        carry = rv_utils.carry(isin, pricing_date, tenor)
                        carry_data[f'carry_{tenor}'].loc[date_dt, isin] = carry
                    except Exception as e:
                        pass
    
    # Save updated data
    with open(cache_file, 'wb') as f:
        pickle.dump(carry_data, f)
    
    print(f"Carry data updated for {issuer_code} on {pricing_date}")


def load_issuer_data(issuer_code: str, pricing_date: str = None) -> Dict[str, pd.DataFrame]:
    """
    Load all data for an issuer including carry data.
    
    Parameters:
    -----------
    issuer_code : str
        Issuer code (e.g., 'FR')
    pricing_date : str, optional
        Specific pricing date to update carry for
        
    Returns:
    --------
    data : dict
        Combined dictionary with bond data and carry data
    """
    # Load base data
    data = rv_utils.get_bonds_data(issuer_code)
    
    # Load carry data
    cache_file = os.path.join(CARRY_DATA_PATH, f'{issuer_code}_carry.pkl')
    
    if not os.path.exists(cache_file):
        print(f"No carry data found for {issuer_code}. Please run initiate_carry_data first.")
        # Initialize empty carry dataframes as fallback
        for tenor in CARRY_TENORS:
            data[f'carry_{tenor}'] = pd.DataFrame()
    else:
        with open(cache_file, 'rb') as f:
            carry_data = pickle.load(f)
        
        # Merge carry data into main data dict
        data.update(carry_data)
        
        # Update for current pricing date if specified
        if pricing_date:
            update_carry_data(issuer_code, pricing_date)
            # Reload after update
            with open(cache_file, 'rb') as f:
                carry_data = pickle.load(f)
            data.update(carry_data)
    
    # Add formatted names to bonds dataframe
    data['bonds']['display_name'] = data['bonds'].apply(format_bond_name, axis=1)
    
    return data


def get_key_bonds(issuer_code: str, pricing_date: str, data: Dict[str, pd.DataFrame] = None) -> List[str]:
    """
    Get key bonds (benchmarks/CTDs) for an issuer.
    Falls back to on-the-run bonds if no external key bonds available.
    
    Parameters:
    -----------
    issuer_code : str
        Issuer code
    pricing_date : str
        Pricing date
    data : dict, optional
        Pre-loaded data dict to avoid reloading
        
    Returns:
    --------
    key_isins : list
        List of key bond ISINs
    """
    # Try external function first
    try:
        key_isins = rv_utils.get_key_bonds(issuer_code, pricing_date)
        if key_isins and len(key_isins) > 0:
            return key_isins
    except (AttributeError, Exception):
        pass
    
    # Fallback: deduce on-the-runs from bonds dataframe
    if data is None:
        data = load_issuer_data(issuer_code, pricing_date)
    
    bonds = data['bonds']
    key_isins = []
    
    # For each length, find the latest issued bond
    for length in bonds['length'].unique():
        length_bonds = bonds[bonds['length'] == length]
        # Sort by maturity descending (latest maturity = most recent issuance)
        latest = length_bonds.sort_values('maturity', ascending=False).index[0]
        key_isins.append(latest)
    
    return key_isins


def generate_spreads(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    max_maturity_gap: float = MAX_SPREAD_MATURITY_GAP,
    key_bonds_only: bool = False,
    key_bonds: List[str] = None
) -> List[Tuple[str, str]]:
    """
    Generate all valid spread combinations.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    pricing_date : str
        Pricing date
    max_maturity_gap : float
        Maximum maturity gap in years
    key_bonds_only : bool
        If True, only generate spreads where bond2 is a key bond
    key_bonds : list, optional
        List of key bond ISINs
        
    Returns:
    --------
    spreads : list of tuples
        List of (isin1, isin2) tuples
    """
    bonds = data['bonds']
    ttm_df = data['ttm']
    
    date_dt = pd.to_datetime(pricing_date)
    available_isins = ttm_df.loc[date_dt].dropna().index.tolist()
    
    spreads = []
    
    for i, isin1 in enumerate(available_isins):
        for isin2 in available_isins[i+1:]:
            ttm1 = ttm_df.loc[date_dt, isin1]
            ttm2 = ttm_df.loc[date_dt, isin2]
            
            # Check maturity gap constraint
            if abs(ttm1 - ttm2) <= max_maturity_gap:
                if key_bonds_only:
                    # Only keep if isin2 is a key bond
                    if key_bonds and isin2 in key_bonds:
                        spreads.append((isin1, isin2))
                else:
                    spreads.append((isin1, isin2))
    
    return spreads


def generate_flies(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    max_wing_gap: float = MAX_FLY_WING_GAP,
    key_bonds_only: bool = False,
    key_bonds: List[str] = None
) -> List[Tuple[str, str, str]]:
    """
    Generate all valid butterfly combinations.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    pricing_date : str
        Pricing date
    max_wing_gap : float
        Maximum gap between wings and belly in years
    key_bonds_only : bool
        If True, only generate flies where belly is a key bond
    key_bonds : list, optional
        List of key bond ISINs
        
    Returns:
    --------
    flies : list of tuples
        List of (wing1_isin, belly_isin, wing2_isin) tuples
    """
    bonds = data['bonds']
    ttm_df = data['ttm']
    
    date_dt = pd.to_datetime(pricing_date)
    available_isins = ttm_df.loc[date_dt].dropna().index.tolist()
    
    flies = []
    
    for belly in available_isins:
        if key_bonds_only and key_bonds and belly not in key_bonds:
            continue
            
        ttm_belly = ttm_df.loc[date_dt, belly]
        
        # Find suitable wings
        for wing1 in available_isins:
            if wing1 == belly:
                continue
            ttm_w1 = ttm_df.loc[date_dt, wing1]
            
            # Wing1 should be shorter than belly
            if ttm_w1 >= ttm_belly:
                continue
            
            # Check wing1-belly gap
            if abs(ttm_belly - ttm_w1) > max_wing_gap:
                continue
            
            for wing2 in available_isins:
                if wing2 == belly or wing2 == wing1:
                    continue
                    
                ttm_w2 = ttm_df.loc[date_dt, wing2]
                
                # Wing2 should be longer than belly
                if ttm_w2 <= ttm_belly:
                    continue
                
                # Check belly-wing2 gap
                if abs(ttm_w2 - ttm_belly) > max_wing_gap:
                    continue
                
                flies.append((wing1, belly, wing2))
    
    return flies


def calculate_deviations(
    data: Dict[str, pd.DataFrame],
    pricing_date: str,
    field: str = 'RV'
) -> Dict[str, pd.Series]:
    """
    Calculate deviations from rolling means for a field.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    pricing_date : str
        Pricing date
    field : str
        Field to calculate deviations for ('RV', 'Y', 'Z')
        
    Returns:
    --------
    deviations : dict
        Dictionary with keys 'Dev1M', 'Dev2M', 'Dev3M' containing Series
    """
    df = data[field]
    date_dt = pd.to_datetime(pricing_date)
    
    deviations = {}
    
    for window_name, window_days in DEVIATION_WINDOWS.items():
        # Calculate rolling mean
        rolling_mean = df.rolling(window=window_days, min_periods=window_days//2).mean()
        
        # Deviation = current - mean
        if date_dt in df.index:
            dev = df.loc[date_dt] - rolling_mean.loc[date_dt]
            deviations[f'Dev{window_name}'] = dev
        else:
            deviations[f'Dev{window_name}'] = pd.Series(dtype=float)
    
    return deviations
