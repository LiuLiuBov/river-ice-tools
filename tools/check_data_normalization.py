#!/usr/bin/env python3
"""Quick diagnostic to check if data normalization is consistent."""

import rasterio
import numpy as np
import argparse
from pathlib import Path


def check_image(path):
    """Check basic statistics of an image."""
    with rasterio.open(path) as src:
        print(f"\n{Path(path).name}")
        print(f"  Size: {src.width} x {src.height}")
        print(f"  Bands: {src.count}")
        print(f"  Dtype: {src.dtypes[0]}")

        band1 = src.read(1, masked=True)
        valid = band1.compressed()

        if valid.size > 0:
            print(f"  Band 1 - Min: {valid.min():.6f}, Max: {valid.max():.6f}")
            print(f"  Band 1 - Mean: {valid.mean():.6f}, Std: {valid.std():.6f}")
            print(f"  Band 1 - Median: {np.median(valid):.6f}")
            print(f"  Band 1 - 95th percentile: {np.percentile(valid, 95):.6f}")

            if np.any(valid < 0):
                print(f"  ⚠️  Contains NEGATIVE values (likely dB scale)")

            if np.max(valid) > 1.0:
                print(f"  ⚠️  Max > 1.0 (likely unnormalized)")
            else:
                print(f"  ✓  Values in [0,1] range (normalized)")


parser = argparse.ArgumentParser(description="Check normalization consistency of SAR imagery")
parser.add_argument("--river-dir", required=True, help="Directory with river domain SAR TIFF files")
parser.add_argument("--nwt-dir", required=True, help="Directory with NWT domain SAR TIFF files")
args = parser.parse_args()

print("="*70)
print("RIVER DOMAIN")
print("="*70)
river_dir = Path(args.river_dir)
for f in sorted(list(river_dir.glob("*.tif")))[:3]:
    check_image(f)

print("\n" + "="*70)
print("NWT DOMAIN")
print("="*70)
nwt_dir = Path(args.nwt_dir)
for f in sorted(list(nwt_dir.glob("*.tif")))[:3]:
    check_image(f)

print("\n" + "="*70)
print("DIAGNOSIS")
print("="*70)
print("""
If River domain has much larger values than NWT:
  → Data preprocessing is INCONSISTENT
  → One domain may be unnormalized/raw while other is calibrated
  → You need to apply the same preprocessing to both datasets

Recommended actions:
  1. Check preprocessing pipelines for both datasets
  2. Ensure both use same calibration method
  3. Consider normalizing to [0,1] or converting to dB scale
  4. Apply same masking/cleaning procedures to both
""")
