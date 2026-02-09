# RV Monitoring Dashboard - Project Summary

## Overview

A complete Streamlit application for monitoring relative value (RV) in bond markets with intelligent spread and butterfly analysis.

## Key Features

✅ **Multi-issuer monitoring** across sovereign bond curves
✅ **Flexible weight calculations** (naive, TTM, carry, combined)
✅ **Automated structure generation** with smart constraints
✅ **Historical deviation tracking** (1M, 2M, 3M rolling)
✅ **Key bonds filtering** for focused analysis
✅ **Custom bond filters** for targeted views
✅ **Global + per-issuer settings** for maximum flexibility
✅ **Color-coded tables** for quick RV identification
✅ **CSV exports** for further analysis

## Architecture

### Module Breakdown

1. **app.py** (288 lines)
   - Main Streamlit interface
   - Tab-based navigation per issuer
   - Global and per-issuer controls
   - Data caching and refresh logic

2. **constants.py** (20 lines)
   - Issuer codes configuration
   - Deviation windows
   - Structure constraints
   - Display settings

3. **weights.py** (196 lines)
   - Weight calculation methods
   - Spread weights (2 bonds)
   - Butterfly weights (3 bonds)
   - Gamma calculation for structures

4. **bond_filters.py** (78 lines)
   - Extensible filter framework
   - Pre-built filters (liquidity, maturity, coupon)
   - Easy to add custom filters

5. **data_prep.py** (367 lines)
   - Data loading and caching
   - Carry data initialization
   - Carry data incremental updates
   - Structure generation (spreads, flies)
   - Deviation calculations

6. **structures.py** (235 lines)
   - Structure value calculations
   - Structure metrics aggregation
   - Table building for bonds/spreads/flies
   - Historical analysis

7. **update_carry_script.py** (76 lines)
   - CLI tool for carry data management
   - Full initialization mode
   - Incremental update mode
   - Designed for automation

8. **rv_utils.py** (125 lines - MOCK)
   - Template implementation
   - Shows expected data structure
   - Replace with your actual data interface

## Data Flow

```
Parquet Files (updated every 2 min)
    ↓
rv_utils.get_bonds_data(issuer)
    ↓
data_prep.load_issuer_data() + carry data
    ↓
structures.calculate_structure_metrics()
    ↓
app.py displays in Streamlit
```

## Weight Methods Explained

### Naive
- Spreads: 1/-1 (equal DV01)
- Flies: -0.5/1/-0.5 (equal wings)

### TTM Normalized
- Adjusts weights by time to maturity
- Skews toward longer bonds
- Better for term structure plays

### Carry Normalized
- Scales to make structure carry = 1
- Useful when carry is primary driver
- Removes carry bias from comparison

### TTM + Carry
- First normalize by TTM
- Then normalize by carry
- Most sophisticated approach

## Gamma Calculation

For structures in risk space (DV01-weighted):

```
Structure Gamma = Σ(wi × Gi / Di)
```

Where:
- wi = risk weight for bond i
- Gi = gamma of bond i (for notional 1)
- Di = duration of bond i

This correctly accounts for gamma when weights are in DV01 space.

## Structure Generation Logic

### Spreads
- Only pairs with <5 years maturity gap (configurable)
- Optional: limit to key bonds as one leg
- Typical: 20-50 spreads per issuer

### Butterflies
- Wings within 3 years of belly (configurable)
- Optional: limit to key bonds as belly
- Structure: short wing1, long belly, short wing2
- Typical: 50-200 flies per issuer

## Deviation Metrics

For each structure, track deviation from rolling mean:

- **Dev1M**: Current - 20-day rolling mean
- **Dev2M**: Current - 40-day rolling mean  
- **Dev3M**: Current - 60-day rolling mean

Applied to: Yield (Y), Z-spread (Z), and RV

## Performance Optimizations

1. **Carry data pre-calculated** offline (not in app)
2. **Streamlit caching** for data loads
3. **Lazy structure generation** (only when viewing tab)
4. **Parquet file reading** (fast columnar storage)
5. **Vectorized calculations** using numpy/pandas

## Customization Points

### Easy Customizations
- Add issuer codes in `constants.py`
- Add filters in `bond_filters.py`
- Adjust constraints in `constants.py`
- Modify display names in `data_prep.py`

### Medium Customizations
- New weight methods in `weights.py`
- Additional structure types in `structures.py`
- Custom deviation windows in `constants.py`

### Advanced Customizations
- Integrate with other data sources
- Add portfolio optimization
- Include transaction cost analysis
- Add backtesting framework

## Deployment Options

### Option 1: Local Development
```bash
streamlit run app.py
```

### Option 2: Streamlit Cloud
- Push to GitHub
- Connect to Streamlit Cloud
- Auto-deploys on push

### Option 3: Internal Server
```bash
streamlit run app.py --server.port 8501 --server.address 0.0.0.0
```

### Option 4: Docker
Create Dockerfile:
```dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["streamlit", "run", "app.py"]
```

## Maintenance

### Daily
- Monitor carry data updates (cron job)
- Check for parquet file updates

### Weekly
- Review and tune filters
- Validate key bonds list
- Export data for offline analysis

### Monthly
- Review structure constraints
- Optimize slow queries
- Update documentation

## Testing Strategy

1. **Unit tests** for weight calculations
2. **Integration tests** for data loading
3. **UI tests** with mock data
4. **Performance tests** with full dataset

## Common Issues & Solutions

| Issue | Solution |
|-------|----------|
| No carry data | Run `python update_carry_script.py --init` |
| Slow loading | Enable key bonds filter, apply maturity filters |
| Stale data | Click "Refresh Data" or update carry |
| Missing structures | Check constraint settings, verify data availability |
| Wrong weights | Verify weight method selection |

## Future Enhancements

### Short Term
- [ ] Add charting for structure time series
- [ ] Export to Excel with formatting
- [ ] Email alerts for extreme RV levels
- [ ] Batch export functionality

### Medium Term
- [ ] Portfolio construction optimizer
- [ ] Transaction cost integration
- [ ] Historical backtest framework
- [ ] Multi-user annotations

### Long Term
- [ ] Machine learning for RV prediction
- [ ] Real-time streaming data
- [ ] Mobile app interface
- [ ] API for programmatic access

## File Inventory

| File | Lines | Purpose |
|------|-------|---------|
| app.py | 288 | Main Streamlit application |
| constants.py | 20 | Configuration |
| weights.py | 196 | Weight calculations |
| bond_filters.py | 78 | Filtering logic |
| data_prep.py | 367 | Data management |
| structures.py | 235 | Structure analysis |
| update_carry_script.py | 76 | Carry data updater |
| rv_utils.py | 125 | Data interface (mock) |
| requirements.txt | 5 | Dependencies |
| README.md | 300+ | Full documentation |
| QUICKSTART.md | 200+ | Quick start guide |
| **TOTAL** | **~2,000** | Complete application |

## Credits

Built with:
- **Streamlit**: Web framework
- **Pandas**: Data manipulation
- **NumPy**: Numerical computing
- **Matplotlib**: Colormaps

## License

[Specify your license]

## Getting Help

1. Read QUICKSTART.md for basic setup
2. Read README.md for detailed documentation
3. Examine inline code comments
4. Review mock rv_utils.py for data structure

## Next Steps

1. ✅ Review this summary
2. ✅ Read QUICKSTART.md
3. ✅ Replace rv_utils.py with real implementation
4. ✅ Initialize carry data
5. ✅ Launch application
6. ✅ Customize for your needs

---

**Ready to deploy!** All files are in `/mnt/user-data/outputs/`
