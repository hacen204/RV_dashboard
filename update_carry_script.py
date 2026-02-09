"""
Script to initialize or update carry data for all issuers.

Usage:
    # Initialize carry data for all issuers (first time only)
    python update_carry_script.py --init

    # Update carry data for today's date
    python update_carry_script.py --update

    # Update for a specific date
    python update_carry_script.py --update --date 2026-02-09
"""

import argparse
from datetime import datetime
from constants import ISSUERCODES
from data_prep import initiate_carry_data, update_carry_data


def main():
    parser = argparse.ArgumentParser(description='Initialize or update carry data')
    parser.add_argument('--init', action='store_true', help='Initialize carry data (vectorised full calculation)')
    parser.add_argument('--update', action='store_true', help='Update carry data for current/specific date')
    parser.add_argument('--date', type=str, help='Specific date (YYYY-MM-DD)', default=None)
    parser.add_argument('--issuer', type=str, help='Specific issuer (default: all)', default=None)
    parser.add_argument('--force', action='store_true', help='Force recalculation')

    args = parser.parse_args()

    issuers = [args.issuer] if args.issuer else ISSUERCODES
    pricing_date = args.date or datetime.now().strftime('%Y-%m-%d')

    if args.init:
        print("=" * 60)
        print("INITIALIZING CARRY DATA (VECTORISED)")
        print("=" * 60)
        for issuer in issuers:
            print(f"\nProcessing: {issuer}...")
            try:
                initiate_carry_data(issuer, force_recalc=args.force)
                print(f"  {issuer} done.")
            except Exception as e:
                print(f"  ERROR {issuer}: {e}")

    elif args.update:
        print(f"UPDATING CARRY DATA FOR {pricing_date}")
        for issuer in issuers:
            print(f"  {issuer}...", end=' ')
            try:
                update_carry_data(issuer, pricing_date)
                print("done.")
            except Exception as e:
                print(f"ERROR: {e}")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
