#!/usr/bin/env python3
"""
Analyze TIFF files in a directory and generate a comprehensive report.

This script examines SAR TIFF files to extract metadata, temporal information,
and basic properties. It generates a text report with statistics about the
dataset including date ranges, temporal distribution, and raster properties.

Usage:
    python analyze_tif.py

Inputs:
    - Directory containing TIFF files with dates in filename
    - Expected filename format: *_*_*_*_*_*_YYYYMMDDTHHMMSS_*.tif

Outputs:
    - Text file with analysis results including:
      * Total file count
      * Date range coverage
      * Images per year/month
      * Sample raster properties (shape, bands, dtype, CRS, nodata)

Author: River Ice Analysis Project
Date: 2026
"""

import os
import argparse
import rasterio
from datetime import datetime
from collections import Counter

def analyze_tif_files(directory, output_file):
    """
    Analyze all TIFF files in a directory and save summary report.
    
    Args:
        directory (str): Path to directory containing TIFF files
        output_file (str): Path where analysis report will be saved
    
    Returns:
        None
    
    The function extracts dates from filenames, reads raster properties from
    a sample of files, and generates temporal statistics (yearly and monthly
    distribution of imagery).
    """
    tif_files = [f for f in os.listdir(directory) if f.endswith('.tif')]
    
    with open(output_file, 'w') as f:
        f.write(f"Total TIFF files: {len(tif_files)}\n")
        
        dates = []
        properties = {}
        
        for i, filename in enumerate(tif_files):
            filepath = os.path.join(directory, filename)
            
            parts = filename.split('_')
            if len(parts) > 6:
                date_str = parts[6]
                try:
                    date = datetime.strptime(date_str, '%Y%m%dT%H%M%S')
                    dates.append(date)
                except ValueError:
                    f.write(f"Could not parse date from {filename}\n")
            
            if i < 3: 
                try:
                    with rasterio.open(filepath) as src:
                        profile = src.profile
                        properties[filename] = {
                            'shape': (profile['height'], profile['width']),
                            'bands': profile['count'],
                            'dtype': str(profile['dtype']),
                            'crs': str(profile['crs']),
                            'nodata': profile['nodata']
                        }
                except Exception as e:
                    f.write(f"Error reading {filename}: {e}\n")
        
        if dates:
            min_date = min(dates)
            max_date = max(dates)
            f.write(f"Date range: {min_date} to {max_date}\n")
            
            years = [d.year for d in dates]
            year_counts = Counter(years)
            f.write("Images per year:\n")
            for year, count in sorted(year_counts.items()):
                f.write(f"  {year}: {count}\n")
            
            months = [d.strftime('%Y-%m') for d in dates]
            month_counts = Counter(months)
            f.write("Images per month (YYYY-MM):\n")
            for month, count in sorted(month_counts.items()):
                f.write(f"  {month}: {count}\n")
        
        if properties:
            f.write("Sample properties (first 3 files):\n")
            for filename, props in properties.items():
                f.write(f"  {filename}: Shape {props['shape']}, Bands {props['bands']}, Dtype {props['dtype']}, CRS {props['crs']}, NoData {props['nodata']}\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Analyze TIFF files and generate a summary report")
    parser.add_argument("--input", required=True, help="Directory containing TIFF files")
    parser.add_argument("--output", required=True, help="Output text report file path")
    args = parser.parse_args()
    analyze_tif_files(args.input, args.output)
    print(f"Analysis results saved to {args.output}")