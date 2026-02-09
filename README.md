# RV Monitoring Dashboard

A Streamlit application for monitoring relative value (RV) in bond markets with spreads and butterfly analysis.

## Features

- **Multi-issuer monitoring**: Track bonds across multiple sovereign issuers
- **Flexible weighting**: Multiple weight calculation methods (naive, TTM-normalized, carry-normalized, combined)
- **Structure analysis**: Automated generation of spreads and butterflies with constraints
- **Historical deviations**: Track deviations from 1M, 2M, 3M rolling means
- **Key bonds focus**: Filter view to only show structures involving benchmark/CTD bonds
- **Custom filters**: Apply bond filters (maturity ranges, coupon filters, liquidity filters)
- **Global and per-issuer settings**: Control all issuers at once or override per issuer

## Project Structure

```
.
├── app.py                      # Main Streamlit application
├── constants.py                # Configuration and constants
├── data_prep.py                # Data loading and carry calculation
├── structures.py               # Structure metrics calculation
├── weights.py                  # Weight calculation methods
├── bond_filters.py             # Bond filtering functions
├── update_carry_script.py      # Script for carry data updates
├── carry_data/                 # Carry data storage (created automatically)
└── README.md                   # This file
```

## Setup

### 1. Install Dependencies

```bash
pip install streamlit pandas numpy matplotlib
```

### 2. Initialize Carry Data

**First time only** - calculate full historical carry data:

```bash
# Initialize for all issuers (may take 30-60 minutes)
python update_carry_script.py --init

# Or initialize for a specific issuer
python update_carry_script.py --init --issuer FR
```

### 3. Run the Application

```bash
streamlit run app.py
```

The dashboard will open in your browser at `http://localhost:8501`

## Updating Carry Data

The carry data should be updated periodically (recommended: every 10 minutes) to stay current with the latest bond pricing.

```bash
# Update for today
python update_carry_script.py --update

# Update for a specific date
python update_carry_script.py --update --date 2024-02-09

# Update specific issuer only
python update_carry_script.py --update --issuer FR
```

**Automation**: Set up a cron job or scheduled task to run the update script:

```bash
# Example cron job (every 10 minutes)
*/10 * * * * /path/to/python /path/to/update_carry_script.py --update
```

## Usage Guide

### Global Settings (Sidebar)

1. **Pricing Date**: Select the date for analysis
2. **Refresh Data**: Reload all data from disk
3. **Key Bonds Only**: Filter all issuers to show only structures involving key bonds
4. **Bond Filter**: Apply a bond filter across all issuers

### Per-Issuer Settings (In Each Tab)

Each issuer tab has override options:

- **Override: Key Bonds Only**: Override global key bonds setting for this issuer
- **Override: Bond Filter**: Override global bond filter for this issuer
- **Spread Weights**: Choose weighting method for spreads
- **Fly Weights**: Choose weighting method for butterflies
- **Carry Tenor**: Select which carry tenor to use for normalization

### Weight Methods

- **naive**: Simple 1/-1 for spreads, -0.5/1/-0.5 for flies
- **ttm**: Normalize by time to maturity (skews weights toward longer bonds)
- **carry**: Normalize to make structure carry = 1
- **ttm_carry**: First normalize by TTM, then by carry

### Understanding the Tables

**Bonds Table:**
- Shows all individual bonds with their characteristics
- Columns: ISIN, Name, Coupon, Maturity, Length, TTM, price, Y, Z, RV, D, G, carry (3m/6m/1Y), deviations

**Spreads Table:**
- Shows 2-bond spreads (bond1 - bond2)
- Only includes pairs with <5 years maturity gap
- Shows structure value, carry, gamma, and deviations from rolling means

**Butterflies Table:**
- Shows 3-bond butterflies (wing1 / belly / wing2)
- Wings must be within 3 years of belly
- Shows structure value, carry, gamma, and deviations

### Color Coding

Numeric columns are color-coded using a red-yellow-green gradient:
- Red: Negative values
- Yellow: Near zero
- Green: Positive values

This helps quickly identify extreme RV levels and deviations.

## Customization

### Adding New Filters

Add custom filter functions to `bond_filters.py`:

```python
def my_custom_filter(isins: List[str], data: Dict[str, pd.DataFrame], date: str) -> List[str]:
    # Your filtering logic here
    return filtered_isins

# Add to registry
AVAILABLE_FILTERS['My Custom Filter'] = my_custom_filter
```

### Modifying Structure Constraints

Edit `constants.py`:

```python
MAX_SPREAD_MATURITY_GAP = 5  # Maximum years between spread legs
MAX_FLY_WING_GAP = 3  # Maximum years between wings and belly
```

### Adding New Issuers

Edit `constants.py`:

```python
ISSUERCODES = ['FR', 'DE', 'IT', 'ES', 'BE', 'NL', 'AT', 'PT']  # Add more codes
```

Then initialize carry data for the new issuers:

```bash
python update_carry_script.py --init --issuer AT
```

## Data Requirements

The application expects `rv_utils` module to provide:

1. **`get_bonds_data(issuer_code)`**: Returns dict with:
   - `'bonds'`: DataFrame with bond characteristics (index: ISIN, columns: coupon, maturity, name, length)
   - `'price'`, `'Y'`, `'Z'`, `'D'`, `'G'`, `'ttm'`, `'RV'`: DataFrames with dates in index, ISINs in columns
   - Historical data going back to 2014

2. **`carry(isin, pricing_date, tenor)`**: Returns annualized carry in bps
   - `tenor`: '3m', '6m', or '1Y'
   - Carry = forward yield - spot yield

3. **`get_key_bonds(issuer_code, pricing_date)`** (optional): Returns list of key bond ISINs
   - Falls back to on-the-run detection if not available

## Performance Notes

- First load may be slow as data is read from parquet files
- Subsequent loads use Streamlit's caching
- Use the "Refresh Data" button to force reload from disk
- Carry calculations are done offline (not in the app) for better performance

## Troubleshooting

**Error: "No carry data found"**
- Run `python update_carry_script.py --init` first

**App is slow**
- Reduce the number of issuers in `constants.py`
- Use more aggressive bond filters to reduce structure count
- Enable "Key Bonds Only" to reduce structure generation

**Carry data is stale**
- Set up automated updates using cron/scheduler
- Manually run `python update_carry_script.py --update`

**Missing key bonds**
- The app falls back to on-the-run detection
- Implement `rv_utils.get_key_bonds()` for better results

## License

[Your License Here]

## Contact

[Your Contact Info]
