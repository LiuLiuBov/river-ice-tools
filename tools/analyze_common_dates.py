#!/usr/bin/env python3
"""
Analyze and find common dates between optical and SAR imagery datasets.

This script identifies optical imagery dates that have corresponding SAR imagery
acquired within ±1 day. Useful for finding paired observations for multi-sensor
analysis or validation studies.

Usage:
    python analyze_common_dates.py

Inputs:
    - optical_dates.json: JSON file with optical image dates (YYYY-MM-DD format)
    - sar_dates.json: JSON file with SAR image dates (YYYYMMDDTHHMMSS format)

Outputs:
    - common_dates.json: JSON file with matching optical dates
    - Console output with statistics and matching dates list

Author: River Ice Analysis Project
Date: 2026
"""

import json
import os
import argparse
from datetime import datetime, timedelta

def analyze_common_dates(optical_json, sar_json, output_json=None):
    """
    Find optical dates that have SAR imagery within ±1 day.
    
    Args:
        optical_json (str): Path to JSON file containing optical image dates.
                           Expected format: {"filename": "YYYY-MM-DD", ...}
        sar_json (str): Path to JSON file containing SAR image dates.
                       Expected format: {"filename": "YYYYMMDDTHHMMSS", ...}
        output_json (str, optional): Path to save matching dates JSON. If None,
                                    results are only printed to console.
    
    Returns:
        None
    
    The function compares each optical date against all SAR dates and identifies
    optical dates that have at least one SAR acquisition within 24 hours.
    """
    with open(optical_json, 'r') as f:
        optical_dates = json.load(f)
    
    with open(sar_json, 'r') as f:
        sar_dates = json.load(f)
    
    optical_date_list = []
    for date_str in optical_dates.values():
        try:
            date = datetime.strptime(date_str, '%Y-%m-%d').date()
            optical_date_list.append(date)
        except ValueError:
            pass
    
    sar_date_list = []
    for date_str in sar_dates.values():
        date_part = date_str.split('T')[0]
        formatted_date = f"{date_part[:4]}-{date_part[4:6]}-{date_part[6:8]}"
        try:
            date = datetime.strptime(formatted_date, '%Y-%m-%d').date()
            sar_date_list.append(date)
        except ValueError:
            pass
    
    common_dates = []
    for opt_date in optical_date_list:
        for sar_date in sar_date_list:
            if abs((opt_date - sar_date).days) <= 1:
                common_dates.append(opt_date)
                break
    
    common_dates = list(set(common_dates))
    common_dates_sorted = sorted(common_dates)
    common_dates_str = [date.strftime('%Y-%m-%d') for date in common_dates_sorted]
    
    print(f"Total optical dates: {len(optical_date_list)}")
    print(f"Total SAR dates: {len(sar_date_list)}")
    print(f"Optical dates with SAR within ±1 day: {len(common_dates)}")
    print("Matching optical dates (YYYY-MM-DD):")
    for date in common_dates_str:
        print(f"  {date}")
    
    if output_json:
        with open(output_json, 'w') as f:
            json.dump({"matching_optical_dates": common_dates_str}, f, indent=4)
        print(f"Matching dates saved to {output_json}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Find optical dates with SAR acquisitions within ±1 day")
    parser.add_argument("--optical-json", required=True, help="JSON file with optical image dates")
    parser.add_argument("--sar-json", required=True, help="JSON file with SAR image dates")
    parser.add_argument("--output", required=True, help="Output JSON file for matching dates")
    args = parser.parse_args()
    analyze_common_dates(args.optical_json, args.sar_json, args.output)