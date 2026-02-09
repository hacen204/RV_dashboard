"""
Script to initialize or update carry data for all issuers.
Run this script periodically (e.g., every 10 minutes) to keep carry data up to date.

Usage:
    # Initialize carry data for all issuers (first time only)
    python update_carry_script.py --init
    
    # Update carry data for today's date
    python update_carry_script.py --update
    
    # Update for a specific date
    python update_carry_script.py --update --date 2024-02-09
"""

import argparse
from datetime import datetime
from constants import ISSUERCODES
from data_prep import initiate_carry_data, update_carry_data


def main():
    parser = argparse.ArgumentParser(description='Initialize or update carry data')
    parser.add_argument('--init', action='store_true', help='Initialize carry data (full historical calculation)')
    parser.add_argument('--update', action='store_true', help='Update carry data for current/specific date')
    parser.add_argument('--date', type=str, help='Specific date to update (YYYY-MM-DD format)', default=None)
    parser.add_argument('--issuer', type=str, help='Specific issuer to process (default: all)', default=None)
    parser.add_argument('--force', action='store_true', help='Force recalculation even if data exists')
    
    args = parser.parse_args()
    
    # Determine which issuers to process
    if args.issuer:
        issuers = [args.issuer]
    else:
        issuers = ISSUERCODES
    
    # Determine date
    if args.date:
        pricing_date = args.date
    else:
        pricing_date = datetime.now().strftime('%Y-%m-%d')
    
    # Initialize or update
    if args.init:
        print("="*60)
        print("INITIALIZING CARRY DATA (FULL HISTORICAL CALCULATION)")
        print("="*60)
        print(f"Issuers: {', '.join(issuers)}")
        print(f"This may take a while for the first run...")
        print("="*60)
        
        for issuer in issuers:
            print(f"\n{'='*60}")
            print(f"Processing: {issuer}")
            print(f"{'='*60}")
            try:
                initiate_carry_data(issuer, force_recalc=args.force)
                print(f"✓ {issuer} completed successfully")
            except Exception as e:
                print(f"✗ Error processing {issuer}: {str(e)}")
                import traceback
                traceback.print_exc()
    
    elif args.update:
        print("="*60)
        print(f"UPDATING CARRY DATA FOR {pricing_date}")
        print("="*60)
        print(f"Issuers: {', '.join(issuers)}")
        print("="*60)
        
        for issuer in issuers:
            print(f"\nUpdating {issuer}...", end=' ')
            try:
                update_carry_data(issuer, pricing_date)
                print("✓")
            except Exception as e:
                print(f"✗ Error: {str(e)}")
    
    else:
        parser.print_help()
        print("\n⚠️  Please specify either --init or --update")


if __name__ == "__main__":
    main()
