"""
Download Sentinel-1 SAR data for the St. Lawrence River region.

Downloads SAR imagery from Alaska Satellite Facility (ASF).
Authentication via NASA Earthdata token (set EARTHDATA_TOKEN env var).

Usage:
    python download_sar_stlawrence.py --output-dir ./data/stlawrence_sar_raw \\
        --start-date 2026-01-01 --end-date 2026-03-31
"""

import asf_search as asf
import os
import argparse
from pathlib import Path
from shapely.geometry import box


def parse_args():
    parser = argparse.ArgumentParser(description="Download Sentinel-1 SAR for St. Lawrence River")
    parser.add_argument("--output-dir", required=True, help="Output directory for downloaded .zip files")
    parser.add_argument("--start-date", default="2026-01-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2026-03-31", help="End date (YYYY-MM-DD)")
    parser.add_argument(
        "--bbox",
        nargs=4,
        type=float,
        metavar=("MIN_LON", "MIN_LAT", "MAX_LON", "MAX_LAT"),
        default=[-74.8, 44.8, -73.4, 45.7],
        help="Bounding box: min_lon min_lat max_lon max_lat (default: St. Lawrence Cornwall-Montreal)"
    )
    return parser.parse_args()


args = parse_args()

token = os.environ.get("EARTHDATA_TOKEN")

if token:
    session = asf.ASFSession().auth_with_token(token)
    print("✓ Authenticated with NASA Earthdata token")
else:
    session = None
    print("⚠ Running without authentication (downloads may fail)")
    print("  Set EARTHDATA_TOKEN env var. Sign up at: https://urs.earthdata.nasa.gov/")

geometry = box(*args.bbox)
wkt = geometry.wkt

start_date = args.start_date
end_date = args.end_date

print(f"\n{'='*70}")
print(f"Searching for Sentinel-1 SAR imagery")
print(f"{'='*70}")
print(f"Region: St. Lawrence River")
print(f"Bounding Box: {args.bbox}")
print(f"Time Range: {start_date} to {end_date}")
print(f"{'='*70}\n")

try:
    results = asf.search(
        platform=asf.PLATFORM.SENTINEL1,
        processingLevel=asf.PRODUCT_TYPE.GRD_HD,
        start=start_date,
        end=end_date,
        intersectsWith=wkt,
        beamMode='IW',  # Interferometric Wide swath mode
    )

    print(f"Found {len(results)} products\n")

    if len(results) == 0:
        print("⚠ No products found for this area/time range")
        print("Tip: Try adjusting the date range or bounding box")
        exit(0)

    print("Sample products found:")
    print("-" * 70)
    for i, product in enumerate(results[:10]):
        scene_name = product.properties['sceneName']
        start_time = product.properties['startTime']
        path_number = product.properties['pathNumber']
        frame_number = product.properties.get('frameNumber', 'N/A')

        print(f"{i+1:2d}. {scene_name}")
        print(f"    Date: {start_time}")
        print(f"    Path/Frame: {path_number}/{frame_number}")

    if len(results) > 10:
        print(f"    ... and {len(results) - 10} more products")

    print("-" * 70)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nOutput directory: {out_dir}")

    response = input(f"\nDownload all {len(results)} products? (y/n): ").strip().lower()

    if response == 'y':
        print(f"\nDownloading {len(results)} products...")
        print("This may take a while depending on file sizes and connection speed.\n")

        results.download(
            path=str(out_dir),
            session=session,
            processes=2
        )

        print(f"\n{'='*70}")
        print(f"✓ Successfully downloaded {len(results)} products")
        print(f"✓ Saved to: {out_dir}")
        print(f"{'='*70}")
    else:
        print("\nDownload cancelled by user")

except Exception as e:
    print(f"\n✗ Error during search/download: {e}")
    if not session:
        print("\nTip: Ensure you have valid NASA Earthdata credentials")
        print("     Sign up free at: https://urs.earthdata.nasa.gov/")
    raise
