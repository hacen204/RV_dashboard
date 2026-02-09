"""
Constants and configuration for the RV monitoring application.
"""

# List of issuer codes to monitor
ISSUERCODES = ['FR', 'DE', 'IT', 'ES', 'BE', 'NL']

# Carry tenors to calculate
CARRY_TENORS = ['3m', '6m', '1Y']

# Deviation windows in business days (approximating 1m, 2m, 3m)
DEVIATION_WINDOWS = {
    '1M': 20,
    '2M': 40,
    '3M': 60
}

# Structure constraints
MAX_SPREAD_MATURITY_GAP = 5  # years
MAX_FLY_WING_GAP = 3  # years

# Color mapping for tables
COLORMAP = 'RdYlGn'  # Red-Yellow-Green diverging colormap
