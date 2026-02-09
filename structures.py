"""
Calculate structure metrics (spreads and butterflies).
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple
from weights import structure_weights, calculate_structure_gamma
from data_prep import calculate_deviations


def calculate_structure_value(
    data: Dict[str, pd.DataFrame],
    isins: List[str],
    weights: np.ndarray,
    field: str,
    date: str
) -> float:
    """
    Calculate structure value: sum(wi * fi) for a given field.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    isins : list
        ISINs in the structure
    weights : np.ndarray
        Weights for each ISIN
    field : str
        Field name (e.g., 'Y', 'Z', 'RV', 'price')
    date : str
        Date
        
    Returns:
    --------
    value : float
    """
    date_dt = pd.to_datetime(date)
    df = data[field]
    
    if date_dt not in df.index:
        return np.nan
    
    values = df.loc[date_dt, isins].values
    
    if np.any(pd.isna(values)):
        return np.nan
    
    return np.sum(weights * values)


def calculate_structure_carry(
    data: Dict[str, pd.DataFrame],
    isins: List[str],
    weights: np.ndarray,
    carry_tenor: str,
    date: str
) -> float:
    """
    Calculate structure carry.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    isins : list
        ISINs in the structure
    weights : np.ndarray
        Weights for each ISIN
    carry_tenor : str
        Carry tenor ('3m', '6m', '1Y')
    date : str
        Date
        
    Returns:
    --------
    carry : float
    """
    carry_key = f'carry_{carry_tenor}'
    return calculate_structure_value(data, isins, weights, carry_key, date)


def calculate_structure_metrics(
    data: Dict[str, pd.DataFrame],
    isins: List[str],
    structure_type: str,
    weight_method: str,
    carry_tenor: str,
    pricing_date: str
) -> Dict:
    """
    Calculate all metrics for a structure.
    
    Returns:
    --------
    metrics : dict
        Dictionary containing:
        - 'weights': array of weights
        - 'Y': yield value
        - 'Z': z-spread value
        - 'RV': RV value
        - 'carry_3m', 'carry_6m', 'carry_1Y': carry values
        - 'gamma': gamma value
        - 'DevY_1M', 'DevY_2M', 'DevY_3M': yield deviations
        - 'DevZ_1M', 'DevZ_2M', 'DevZ_3M': z-spread deviations
        - 'DevRV_1M', 'DevRV_2M', 'DevRV_3M': RV deviations
    """
    date_dt = pd.to_datetime(pricing_date)
    
    # Calculate weights
    weights = structure_weights(
        data, isins, structure_type, weight_method, carry_tenor, pricing_date
    )
    
    metrics = {'weights': weights}
    
    # Calculate current values
    for field in ['Y', 'Z', 'RV']:
        metrics[field] = calculate_structure_value(data, isins, weights, field, pricing_date)
    
    # Calculate carry for all tenors
    for tenor in ['3m', '6m', '1Y']:
        carry_key = f'carry_{tenor}'
        metrics[carry_key] = calculate_structure_carry(data, isins, weights, tenor, pricing_date)
    
    # Calculate gamma
    if date_dt in data['G'].index and date_dt in data['D'].index:
        gammas = data['G'].loc[date_dt, isins].values
        durations = data['D'].loc[date_dt, isins].values
        
        if not np.any(pd.isna(gammas)) and not np.any(pd.isna(durations)):
            metrics['gamma'] = calculate_structure_gamma(weights, gammas, durations)
        else:
            metrics['gamma'] = np.nan
    else:
        metrics['gamma'] = np.nan
    
    # Calculate deviations for Y, Z, RV
    for field in ['Y', 'Z', 'RV']:
        # Get historical structure values
        df = data[field]
        struct_history = pd.Series(index=df.index, dtype=float)
        
        for hist_date in df.index:
            hist_date_str = hist_date.strftime('%Y-%m-%d') if isinstance(hist_date, pd.Timestamp) else str(hist_date)
            struct_history.loc[hist_date] = calculate_structure_value(
                data, isins, weights, field, hist_date_str
            )
        
        # Calculate rolling means and deviations
        from constants import DEVIATION_WINDOWS
        for window_name, window_days in DEVIATION_WINDOWS.items():
            rolling_mean = struct_history.rolling(window=window_days, min_periods=window_days//2).mean()
            
            if date_dt in struct_history.index:
                dev = struct_history.loc[date_dt] - rolling_mean.loc[date_dt]
                metrics[f'Dev{field}_{window_name}'] = dev
            else:
                metrics[f'Dev{field}_{window_name}'] = np.nan
    
    return metrics


def build_structures_table(
    data: Dict[str, pd.DataFrame],
    structures: List[Tuple],
    structure_type: str,
    weight_method: str,
    carry_tenor: str,
    pricing_date: str
) -> pd.DataFrame:
    """
    Build a table with all structure metrics.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    structures : list
        List of tuples (each tuple is ISINs for one structure)
    structure_type : str
        'spread' or 'fly'
    weight_method : str
        Weight method
    carry_tenor : str
        Carry tenor for normalization
    pricing_date : str
        Pricing date
        
    Returns:
    --------
    df : pd.DataFrame
        Table with structure metrics
    """
    rows = []
    
    for isins in structures:
        metrics = calculate_structure_metrics(
            data, list(isins), structure_type, weight_method, carry_tenor, pricing_date
        )
        
        # Create display name
        display_names = [data['bonds'].loc[isin, 'display_name'] for isin in isins]
        
        if structure_type == 'spread':
            name = f"{display_names[0]} - {display_names[1]}"
        else:  # fly
            name = f"{display_names[0]} / {display_names[1]} / {display_names[2]}"
        
        row = {
            'Structure': name,
            'ISINs': ' | '.join(isins),
            'Weights': ' | '.join([f"{w:.4f}" for w in metrics['weights']]),
        }
        
        # Add all metrics
        for key in ['Y', 'Z', 'RV', 'carry_3m', 'carry_6m', 'carry_1Y', 'gamma']:
            if key in metrics:
                row[key] = metrics[key]
        
        # Add deviations
        for field in ['Y', 'Z', 'RV']:
            for window in ['1M', '2M', '3M']:
                dev_key = f'Dev{field}_{window}'
                if dev_key in metrics:
                    row[dev_key] = metrics[dev_key]
        
        rows.append(row)
    
    if not rows:
        return pd.DataFrame()
    
    df = pd.DataFrame(rows)
    return df


def build_bonds_table(
    data: Dict[str, pd.DataFrame],
    isins: List[str],
    weight_method: str,
    carry_tenor: str,
    pricing_date: str
) -> pd.DataFrame:
    """
    Build a table with bond-level metrics.
    
    Parameters:
    -----------
    data : dict
        Issuer data
    isins : list
        List of ISINs to include
    weight_method : str
        Weight method (affects carry normalization for weight column)
    carry_tenor : str
        Carry tenor
    pricing_date : str
        Pricing date
        
    Returns:
    --------
    df : pd.DataFrame
        Table with bond metrics
    """
    date_dt = pd.to_datetime(pricing_date)
    
    rows = []
    
    for isin in isins:
        bonds = data['bonds']
        
        row = {
            'ISIN': isin,
            'Name': bonds.loc[isin, 'display_name'],
            'Coupon': bonds.loc[isin, 'coupon'],
            'Maturity': bonds.loc[isin, 'maturity'],
            'Length': bonds.loc[isin, 'length'],
            'TTM': data['ttm'].loc[date_dt, isin] if date_dt in data['ttm'].index else np.nan,
        }
        
        # Add current values
        for field in ['price', 'Y', 'Z', 'RV', 'D', 'G']:
            if date_dt in data[field].index:
                row[field] = data[field].loc[date_dt, isin]
            else:
                row[field] = np.nan
        
        # Add carry
        for tenor in ['3m', '6m', '1Y']:
            carry_key = f'carry_{tenor}'
            if date_dt in data[carry_key].index:
                row[carry_key] = data[carry_key].loc[date_dt, isin]
            else:
                row[carry_key] = np.nan
        
        # Add deviations
        for field in ['Y', 'Z', 'RV']:
            devs = calculate_deviations(data, pricing_date, field)
            for dev_key, dev_series in devs.items():
                if isin in dev_series.index:
                    row[f'Dev{field}_{dev_key[3:]}'] = dev_series[isin]
                else:
                    row[f'Dev{field}_{dev_key[3:]}'] = np.nan
        
        # Weight is 1 for bonds unless normalizing by carry
        if weight_method == 'carry':
            carry_key = f'carry_{carry_tenor}'
            if date_dt in data[carry_key].index:
                carry_val = data[carry_key].loc[date_dt, isin]
                row['Weight'] = 1.0 / carry_val if not pd.isna(carry_val) and abs(carry_val) > 1e-6 else 1.0
            else:
                row['Weight'] = 1.0
        else:
            row['Weight'] = 1.0
        
        rows.append(row)
    
    if not rows:
        return pd.DataFrame()
    
    df = pd.DataFrame(rows)
    return df
