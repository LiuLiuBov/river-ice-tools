#!/usr/bin/env python3
"""
Clean SAR raster data by identifying and masking invalid pixels.

This script processes SAR preprocessed data to identify pixels that have very low
values (below threshold) across all bands but are not marked as nodata. These are
likely invalid measurements and should be set to nodata/null to prevent them from
affecting analysis.

Usage:
    python analyze_pixels.py

Configuration:
    - THRESHOLD: Pixel values below this (1e-4) are considered invalid
    - input_dir: Directory containing input TIFF files
    - output_dir: Directory where cleaned TIFF files will be saved

Inputs:
    - Multi-band SAR TIFF files in the input directory

Outputs:
    - Cleaned TIFF files with '_cleaned' suffix
    - Console output showing count of pixels set to null per file

Author: River Ice Analysis Project
Date: 2026
"""

import rasterio
import numpy as np
import os
import argparse

# Threshold for identifying invalid pixels (values below this are considered invalid)
THRESHOLD = 1e-4

parser = argparse.ArgumentParser(description="Clean SAR raster by masking invalid low-value pixels")
parser.add_argument("--input", required=True, help="Directory containing input SAR TIFF files")
parser.add_argument("--output", required=True, help="Directory for cleaned output TIFF files")
args = parser.parse_args()

input_dir = args.input
output_dir = args.output
os.makedirs(output_dir, exist_ok=True)

for filename in os.listdir(input_dir):
    if not filename.endswith('.tif'):
        continue
    input_path = os.path.join(input_dir, filename)
    output_path = os.path.join(output_dir, filename.replace('.tif', '_cleaned.tif'))

    with rasterio.open(input_path) as src:
        data = src.read() 
        nodata = src.nodata
        profile = src.profile

        below_thresh = np.all(data < THRESHOLD, axis=0)
        not_nodata = np.all(data != nodata, axis=0) if nodata is not None else np.ones(data.shape[1:], dtype=bool)
        invalid_mask = below_thresh & not_nodata

        print(f"{filename}: Invalid pixels to be set to null: {invalid_mask.sum()}")

        for band in range(data.shape[0]):
            data[band][invalid_mask] = nodata

        profile.update(nodata=nodata)
        with rasterio.open(output_path, 'w', **profile) as dst:
            dst.write(data)
        print(f"Cleaned file saved to {output_path}")
