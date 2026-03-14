"""
Download Sentinel-1 SAR data from Alaska Satellite Facility (ASF)

ASF provides free access to Sentinel-1 data. For downloading, you can either:
1. Download without authentication (limited)
2. Use NASA Earthdata credentials (recommended - sign up free at https://urs.earthdata.nasa.gov/)

To use authentication, set environment variable:
    export EARTHDATA_TOKEN="your_token_here"

Usage:
    python download_sar.py --kml aoi1.kml aoi2.kml --output-dir ./data/sar_raw \\
        --start-date 2025-11-01 --end-date 2026-02-28
"""

import asf_search as asf
import geopandas as gpd
from pathlib import Path
from shapely.geometry import mapping
import os
import argparse


def parse_args():
    parser = argparse.ArgumentParser(description="Download Sentinel-1 SAR data from ASF")
    parser.add_argument("--kml", nargs="+", required=True, help="KML file(s) defining areas of interest")
    parser.add_argument("--output-dir", required=True, help="Output directory for downloaded .zip files")
    parser.add_argument("--start-date", default="2025-11-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2026-02-28", help="End date (YYYY-MM-DD)")
    return parser.parse_args()


args = parse_args()

token = os.environ.get("EARTHDATA_TOKEN")

if token:
    session = asf.ASFSession().auth_with_token(token)
    print(f"Authenticated with token")
else:
    session = None
    print("Running without authentication (some downloads may fail)")

kml_files = args.kml

start_date = args.start_date
end_date = args.end_date

base_dir = Path(args.output_dir)

for kml in kml_files:
    print(f"\n{'='*60}")
    print(f"Processing: {Path(kml).name}")
    print(f"{'='*60}")

    gdf = gpd.read_file(kml)

    if len(gdf) > 1:
        geometry = gdf.geometry.unary_union
    else:
        geometry = gdf.geometry.iloc[0]

    wkt = geometry.wkt

    results = asf.search(
        platform=asf.PLATFORM.SENTINEL1,
        processingLevel=asf.PRODUCT_TYPE.GRD_HD,
        start=start_date,
        end=end_date,
        intersectsWith=wkt,
        beamMode='IW',  # Interferometric Wide swath
    )

    print(f"Found {len(results)} products")

    if len(results) == 0:
        print("No products found for this area/time range")
        continue

    print("\nSample products:")
    for i, product in enumerate(results[:5]):
        print(f"  {i+1}. {product.properties['sceneName']}")
        print(f"     Date: {product.properties['startTime']}")
        print(f"     Path: {product.properties['pathNumber']}")

    if len(results) > 5:
        print(f"  ... and {len(results) - 5} more")

    out_dir = base_dir / Path(kml).stem
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nDownloading to: {out_dir}")
    try:
        results.download(
            path=str(out_dir),
            session=session,
            processes=2
        )
        print(f"✓ Successfully downloaded {len(results)} products")
    except Exception as e:
        print(f"✗ Download error: {e}")
        if not session:
            print("\nTip: Consider setting up NASA Earthdata credentials for authenticated downloads")
            print("     Sign up free at: https://urs.earthdata.nasa.gov/")

print(f"\n{'='*60}")
print("Download complete!")
print(f"{'='*60}")
