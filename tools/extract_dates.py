#!/usr/bin/env python3
"""
Extract acquisition dates from imagery filenames and save to JSON.

This script processes optical and SAR image directories to extract acquisition
dates from filenames. It handles different filename formats for optical
(YYYY-MM-DD prefix) and SAR (YYYYMMDDTHHMMSS in specific position) imagery.

Usage:
    python extract_dates.py

Inputs:
    - Directories containing optical and/or SAR imagery files
    - Optical format: YYYY-MM-DD-*.tif
    - SAR format: *_*_*_*_*_*_YYYYMMDDTHHMMSS_*.tif

Outputs:
    - JSON file mapping filenames to their acquisition dates
    - Format: {"filename.tif": "YYYY-MM-DD" or "YYYYMMDDTHHMMSS", ...}

Author: River Ice Analysis Project
Date: 2026
"""

import os
import json
import argparse
from datetime import datetime

def extract_dates_to_json(directories, output_json):
    """
    Extract dates from image filenames and save to JSON.
    
    Args:
        directories (list): List of directory paths to process
        output_json (str): Path where the date mapping JSON will be saved
    
    Returns:
        None
    
    The function intelligently parses different filename formats based on the
    directory type (optical_img vs sar_preprocessed_data) and validates dates
    before saving them to the output JSON file.
    """
    dates_dict = {}
    
    for directory in directories:
        tif_files = [f for f in os.listdir(directory) if f.endswith(('.tif', '.tiff'))]
        
        for filename in tif_files:
            date_str = None
            if 'sar_preprocessed_data' in directory:
                # SAR format: parts[6] is YYYYMMDDTHHMMSS
                parts = filename.split('_')
                if len(parts) > 6:
                    date_str = parts[6]
            elif 'optical_img' in directory:
                # Optical format: starts with YYYY-MM-DD
                parts = filename.split('-')
                if len(parts) >= 3:
                    date_str = f"{parts[0]}-{parts[1]}-{parts[2]}"  # YYYY-MM-DD
            
            if date_str:
                try:
                    # Validate by parsing
                    if 'T' in date_str:
                        datetime.strptime(date_str, '%Y%m%dT%H%M%S')
                    else:
                        datetime.strptime(date_str, '%Y-%m-%d')
                    dates_dict[filename] = date_str
                except ValueError:
                    print(f"Could not parse date from {filename}")
    
    # Save to JSON
    with open(output_json, 'w') as f:
        json.dump(dates_dict, f, indent=4)
    
    print(f"Dates extracted and saved to {output_json}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract acquisition dates from imagery filenames")
    parser.add_argument("--input", nargs="+", required=True, help="Directories containing imagery files")
    parser.add_argument("--output", required=True, help="Output JSON file path")
    args = parser.parse_args()
    extract_dates_to_json(args.input, args.output)