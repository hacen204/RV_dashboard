# Quick Start Guide

## Getting Started in 5 Minutes

### Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 2: Initialize Carry Data (First Time Only)

This step calculates historical carry data. For testing with mock data, it will be quick:

```bash
python update_carry_script.py --init
```

**Note**: With real data, this may take 30-60 minutes for the first run.

### Step 3: Launch the App

```bash
streamlit run app.py
```

The dashboard will open automatically in your browser at `http://localhost:8501`

## First Time Setup Checklist

- [x] Install Python 3.8+
- [ ] Install dependencies: `pip install -r requirements.txt`
- [ ] Replace `rv_utils.py` with your actual implementation
- [ ] Update `constants.py` with your issuer codes
- [ ] Run carry initialization: `python update_carry_script.py --init`
- [ ] Launch app: `streamlit run app.py`

## Testing with Mock Data

The project includes a mock `rv_utils.py` module that generates sample data. This allows you to:

1. Test the application immediately without real data
2. Understand the expected data structure
3. Verify all features work correctly

To test:

```bash
# Initialize mock carry data (fast)
python update_carry_script.py --init

# Run the app
streamlit run app.py
```

## Replacing with Real Data

Once you're ready to use real data:

1. **Replace `rv_utils.py`** with your actual implementation that:
   - Reads from your parquet files (updated every 2 minutes)
   - Implements `get_bonds_data(issuer_code)` returning the required data structure
   - Implements `carry(isin, pricing_date, tenor)` calculating actual carry
   - Optionally implements `get_key_bonds(issuer_code, pricing_date)`

2. **Update `constants.py`** with your actual issuer codes

3. **Re-initialize carry data** with real data:
   ```bash
   python update_carry_script.py --init --force
   ```

## Regular Operations

### Daily Workflow

1. **Update carry data** (automated via cron/scheduler recommended):
   ```bash
   python update_carry_script.py --update
   ```

2. **Launch dashboard**:
   ```bash
   streamlit run app.py
   ```

3. **Select pricing date** in the sidebar

4. **Click "Refresh Data"** to reload from disk after parquet updates

### Automation

Set up a cron job to update carry data every 10 minutes:

```bash
# Edit crontab
crontab -e

# Add this line
*/10 * * * * cd /path/to/project && /path/to/python update_carry_script.py --update >> carry_updates.log 2>&1
```

## Understanding the Interface

### Global Settings (Sidebar)
- **Pricing Date**: Choose analysis date
- **Refresh Data**: Reload data after parquet file updates
- **Key Bonds Only**: Show only structures with benchmark bonds
- **Bond Filter**: Filter bonds by maturity, coupon, etc.

### Per-Issuer Settings (Each Tab)
- **Override controls**: Customize settings for specific issuers
- **Weight methods**: Choose how to weight structures
- **Carry tenor**: Select normalization tenor

### Three Views per Issuer
1. **Bonds**: Individual bond characteristics and metrics
2. **Spreads**: 2-bond spreads with RV analysis
3. **Butterflies**: 3-bond butterflies with RV analysis

## Common Use Cases

### Scenario 1: Daily RV Monitoring
```
1. Launch app
2. Check "Key Bonds Only" 
3. Review spreads and flies involving benchmarks
4. Look for extreme deviations (red/green highlights)
```

### Scenario 2: Deep Dive on One Issuer
```
1. Navigate to issuer tab
2. Uncheck "Key Bonds Only" override
3. Choose "No Filter" for bonds
4. Review full bond table
5. Export data using download button
```

### Scenario 3: Custom Analysis
```
1. Apply maturity filter (e.g., 10-30Y)
2. Use TTM normalization for spreads
3. Use carry normalization for flies
4. Compare across multiple issuers
```

## Troubleshooting

### App won't start
- Check Python version: `python --version` (need 3.8+)
- Reinstall dependencies: `pip install -r requirements.txt --upgrade`

### No data shown
- Run initialization: `python update_carry_script.py --init`
- Check if `carry_data/` folder exists
- Verify `rv_utils.py` is implemented correctly

### Slow performance
- Use "Key Bonds Only" to reduce structures
- Apply more aggressive bond filters
- Check if parquet files are on fast storage

### Stale carry data
- Run update: `python update_carry_script.py --update`
- Check cron job is running: `crontab -l`

## Next Steps

Once you're comfortable with the basics:

1. **Customize filters** in `bond_filters.py`
2. **Adjust constraints** in `constants.py`
3. **Add more issuers** to track
4. **Export data** for further analysis
5. **Schedule automated updates** via cron

## Support

For questions or issues:
- Review the full README.md
- Check the inline documentation in each module
- Examine the mock `rv_utils.py` for expected data structure

## File Structure Reference

```
project/
├── app.py                      # Main Streamlit app
├── constants.py                # Configuration
├── data_prep.py                # Data loading & carry calc
├── structures.py               # Structure metrics
├── weights.py                  # Weight calculations
├── bond_filters.py             # Filtering functions
├── rv_utils.py                 # YOUR data interface (replace mock)
├── update_carry_script.py      # Carry data updater
├── requirements.txt            # Dependencies
├── README.md                   # Full documentation
├── QUICKSTART.md               # This file
└── carry_data/                 # Carry data storage (auto-created)
    ├── FR_carry.pkl
    ├── DE_carry.pkl
    └── ...
```
