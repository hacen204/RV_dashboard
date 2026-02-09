"""
Weight calculation methods for structures (spreads and butterflies).
All weights are in risk space (DV01-weighted).
"""

import numpy as np
import pandas as pd
from typing import Literal, Dict, List, Tuple


WeightMethod = Literal['naive', 'ttm', 'carry', 'ttm_carry']


def structure_weights(
    bond_data: Dict[str, pd.DataFrame],
    isins: List[str],
    structure_type: Literal['spread', 'fly'],
    method: WeightMethod,
    carry_tenor: str = '3m',
    pricing_date: str = None
) -> np.ndarray:
    """
    Calculate weights for a structure (spread or butterfly).
    
    Parameters:
    -----------
    bond_data : dict
        Output from rv_utils.get_bonds_data() containing 'ttm', 'bonds', and carry data
    isins : list
        List of ISINs in the structure (2 for spread, 3 for fly)
    structure_type : str
        'spread' or 'fly'
    method : str
        'naive', 'ttm', 'carry', or 'ttm_carry'
    carry_tenor : str
        Which carry tenor to use for normalization ('3m', '6m', '1Y')
    pricing_date : str
        Date for getting TTM and carry values (last date if None)
        
    Returns:
    --------
    weights : np.ndarray
        Array of weights for the structure
    """
    if pricing_date is None:
        pricing_date = bond_data['ttm'].index[-1]
    
    if structure_type == 'spread':
        return _spread_weights(bond_data, isins, method, carry_tenor, pricing_date)
    elif structure_type == 'fly':
        return _fly_weights(bond_data, isins, method, carry_tenor, pricing_date)
    else:
        raise ValueError(f"Unknown structure_type: {structure_type}")


def _spread_weights(
    bond_data: Dict[str, pd.DataFrame],
    isins: List[str],
    method: WeightMethod,
    carry_tenor: str,
    pricing_date: str
) -> np.ndarray:
    """Calculate weights for a 2-bond spread."""
    assert len(isins) == 2, "Spread requires exactly 2 ISINs"
    
    if method == 'naive':
        return np.array([1.0, -1.0])
    
    elif method == 'ttm':
        ttms = bond_data['ttm'].loc[pricing_date, isins].values
        # Normalize: w1/ttm1 + w2/ttm2 = 0, with w1 - w2 = 1 (unit risk)
        # This gives w1 = ttm2/(ttm1+ttm2), w2 = -ttm1/(ttm1+ttm2)
        ttm1, ttm2 = ttms
        w1 = ttm2 / (ttm1 + ttm2)
        w2 = -ttm1 / (ttm1 + ttm2)
        return np.array([w1, w2])
    
    elif method == 'carry':
        carry_key = f'carry_{carry_tenor}'
        carries = bond_data[carry_key].loc[pricing_date, isins].values
        # Normalize by carry: total structure carry = 1
        # w1*c1 + w2*c2 = 1, with w1 = -w2 (spread)
        # So w1 = 1/(c1-c2), w2 = -1/(c1-c2)
        c1, c2 = carries
        carry_diff = c1 - c2
        if abs(carry_diff) < 1e-6:  # Avoid division by zero
            return np.array([1.0, -1.0])
        w1 = 1.0 / carry_diff
        w2 = -1.0 / carry_diff
        return np.array([w1, w2])
    
    elif method == 'ttm_carry':
        # First normalize by TTM, then by carry
        ttms = bond_data['ttm'].loc[pricing_date, isins].values
        ttm1, ttm2 = ttms
        w1_ttm = ttm2 / (ttm1 + ttm2)
        w2_ttm = -ttm1 / (ttm1 + ttm2)
        
        carry_key = f'carry_{carry_tenor}'
        carries = bond_data[carry_key].loc[pricing_date, isins].values
        c1, c2 = carries
        
        # Structure carry with TTM weights
        struct_carry = w1_ttm * c1 + w2_ttm * c2
        if abs(struct_carry) < 1e-6:
            return np.array([w1_ttm, w2_ttm])
        
        # Rescale to make carry = 1
        scale = 1.0 / struct_carry
        return np.array([w1_ttm * scale, w2_ttm * scale])
    
    else:
        raise ValueError(f"Unknown method: {method}")


def _fly_weights(
    bond_data: Dict[str, pd.DataFrame],
    isins: List[str],
    method: WeightMethod,
    carry_tenor: str,
    pricing_date: str
) -> np.ndarray:
    """Calculate weights for a 3-bond butterfly."""
    assert len(isins) == 3, "Butterfly requires exactly 3 ISINs"
    
    if method == 'naive':
        return np.array([-0.5, 1.0, -0.5])
    
    elif method == 'ttm':
        # View as two spreads: wing1/belly and belly/wing2
        # For wing1/belly: weights proportional to 1/ttm
        # For belly/wing2: weights proportional to 1/ttm
        ttms = bond_data['ttm'].loc[pricing_date, isins].values
        t1, t2, t3 = ttms
        
        # Spread 1 (wing1-belly): normalized weights
        w1_s1 = t2 / (t1 + t2)
        w2_s1 = -t1 / (t1 + t2)
        
        # Spread 2 (belly-wing2): normalized weights
        w2_s2 = t3 / (t2 + t3)
        w3_s2 = -t2 / (t2 + t3)
        
        # Combine: wing1 gets w1_s1, belly gets w2_s1 + w2_s2, wing2 gets w3_s2
        return np.array([w1_s1, w2_s1 + w2_s2, w3_s2])
    
    elif method == 'carry':
        carry_key = f'carry_{carry_tenor}'
        carries = bond_data[carry_key].loc[pricing_date, isins].values
        c1, c2, c3 = carries
        
        # Fly carry with naive weights
        fly_carry = -0.5 * c1 + 1.0 * c2 - 0.5 * c3
        
        if abs(fly_carry) < 1e-6:
            return np.array([-0.5, 1.0, -0.5])
        
        # Scale to make structure carry = 1
        scale = 1.0 / fly_carry
        return np.array([-0.5 * scale, 1.0 * scale, -0.5 * scale])
    
    elif method == 'ttm_carry':
        # First TTM normalization
        ttms = bond_data['ttm'].loc[pricing_date, isins].values
        t1, t2, t3 = ttms
        
        w1_s1 = t2 / (t1 + t2)
        w2_s1 = -t1 / (t1 + t2)
        w2_s2 = t3 / (t2 + t3)
        w3_s2 = -t2 / (t2 + t3)
        
        w1_ttm = w1_s1
        w2_ttm = w2_s1 + w2_s2
        w3_ttm = w3_s2
        
        # Then carry normalization
        carry_key = f'carry_{carry_tenor}'
        carries = bond_data[carry_key].loc[pricing_date, isins].values
        c1, c2, c3 = carries
        
        struct_carry = w1_ttm * c1 + w2_ttm * c2 + w3_ttm * c3
        
        if abs(struct_carry) < 1e-6:
            return np.array([w1_ttm, w2_ttm, w3_ttm])
        
        scale = 1.0 / struct_carry
        return np.array([w1_ttm * scale, w2_ttm * scale, w3_ttm * scale])
    
    else:
        raise ValueError(f"Unknown method: {method}")


def calculate_structure_gamma(
    weights: np.ndarray,
    gammas: np.ndarray,
    durations: np.ndarray
) -> float:
    """
    Calculate gamma for a structure.
    
    Gamma of structure = sum(wi * Gi / Di)
    where weights are in risk space (DV01).
    
    Parameters:
    -----------
    weights : np.ndarray
        Risk weights for each bond
    gammas : np.ndarray
        Gamma values for each bond (for notional 1)
    durations : np.ndarray
        Duration values for each bond
        
    Returns:
    --------
    structure_gamma : float
    """
    return np.sum(weights * gammas / durations)
