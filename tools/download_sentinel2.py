"""
Download Sentinel-2 optical data from Microsoft Planetary Computer

Sentinel-2 provides high-resolution optical imagery (10-60m resolution).
Uses Microsoft Planetary Computer's STAC API — free, no authentication needed.

Usage:
    python download_sentinel2.py --kml aoi1.kml aoi2.kml --output-dir ./data/s2_raw \\
        --start-date 2025-11-01 --end-date 2026-02-28 --max-cloud-cover 50

Requires: pip install pystac-client planetary-computer requests
"""

from pystac_client import Client
import planetary_computer
import geopandas as gpd
from pathlib import Path
import requests
import argparse
from datetime import datetime
from shapely.geometry import shape
import rasterio
import numpy as np


def parse_args():
    parser = argparse.ArgumentParser(description="Download Sentinel-2 optical imagery from Microsoft Planetary Computer")
    parser.add_argument("--kml", nargs="+", required=True, help="KML file(s) defining areas of interest")
    parser.add_argument("--output-dir", required=True, help="Output directory for downloaded scenes")
    parser.add_argument("--start-date", default="2025-11-01", help="Start date (YYYY-MM-DD)")
    parser.add_argument("--end-date", default="2026-02-28", help="End date (YYYY-MM-DD)")
    parser.add_argument("--max-cloud-cover", type=int, default=50, help="Maximum cloud cover percentage (default: 50)")
    return parser.parse_args()


args = parse_args()

kml_files = args.kml
start_date = args.start_date
end_date = args.end_date
max_cloud_cover = args.max_cloud_cover
base_dir = Path(args.output_dir)

catalog = Client.open("https://planetarycomputer.microsoft.com/api/stac/v1")

for kml in kml_files:
    print(f"\n{'='*60}")
    print(f"Processing: {Path(kml).name}")
    print(f"{'='*60}")

    gdf = gpd.read_file(kml)

    if len(gdf) > 1:
        geometry = gdf.geometry.unary_union
    else:
        geometry = gdf.geometry.iloc[0]

    bbox = geometry.bounds  # (minx, miny, maxx, maxy)

    search = catalog.search(
        collections=["sentinel-2-l2a"],
        bbox=bbox,
        datetime=f"{start_date}/{end_date}",
        query={"eo:cloud_cover": {"lt": max_cloud_cover}}
    )

    items = list(search.items())

    print(f"Found {len(items)} products (cloud cover < {max_cloud_cover}%)")

    if len(items) == 0:
        print("No products found for this area/time range")
        continue

    print("\nSample products:")
    for i, item in enumerate(items[:5]):
        date = datetime.fromisoformat(item.properties['datetime'].replace('Z', '+00:00'))
        cloud_cover = item.properties.get('eo:cloud_cover', 'N/A')
        print(f"  {i+1}. {item.id}")
        print(f"     Date: {date.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"     Cloud Cover: {cloud_cover}%")

    if len(items) > 5:
        print(f"  ... and {len(items) - 5} more")

    out_dir = base_dir / Path(kml).stem
    out_dir.mkdir(parents=True, exist_ok=True)

    print(f"\nDownloading to: {out_dir}")
    print("Note: Downloading key bands and creating RGB composites...")

    for i, item in enumerate(items):
        print(f"\n  [{i+1}/{len(items)}] {item.id}")

        signed_item = planetary_computer.sign(item)

        bands_to_download = {
            'B04': 'red.tif',      # Red - 10m
            'B03': 'green.tif',    # Green - 10m
            'B02': 'blue.tif',     # Blue - 10m
            'SCL': 'scl.tif',      # Scene Classification Layer - 20m
        }

        item_dir = out_dir / item.id
        item_dir.mkdir(exist_ok=True)

        for band, filename in bands_to_download.items():
            if band in signed_item.assets:
                asset_url = signed_item.assets[band].href
                output_file = item_dir / filename

                if output_file.exists():
                    print(f"    ✓ {filename} already exists, skipping")
                    continue

                print(f"    Downloading {filename}...", end=" ", flush=True)
                try:
                    response = requests.get(asset_url, stream=True)
                    response.raise_for_status()

                    with open(output_file, 'wb') as f:
                        for chunk in response.iter_content(chunk_size=8192):
                            f.write(chunk)

                    file_size_mb = output_file.stat().st_size / (1024**2)
                    print(f"✓ ({file_size_mb:.1f} MB)")
                except Exception as e:
                    print(f"✗ Error: {e}")

        rgb_files = [item_dir / f for f in ['red.tif', 'green.tif', 'blue.tif']]
        rgb_composite = item_dir / 'rgb.tif'

        if all(f.exists() for f in rgb_files) and not rgb_composite.exists():
            print(f"    Creating RGB composite...", end=" ", flush=True)
            try:
                with rasterio.open(str(rgb_files[0])) as r, \
                     rasterio.open(str(rgb_files[1])) as g, \
                     rasterio.open(str(rgb_files[2])) as b:

                    red   = r.read(1)
                    green = g.read(1)
                    blue  = b.read(1)

                    # Scale from 16-bit (0-10000) to 8-bit (0-255) for visualization
                    # Use higher clip value for snow/ice scenes (winter imagery)
                    # Clip at 6000 for better snow/ice contrast
                    red_scaled   = np.clip(red / 6000.0 * 255, 0, 255).astype(np.uint8)
                    green_scaled = np.clip(green / 6000.0 * 255, 0, 255).astype(np.uint8)
                    blue_scaled  = np.clip(blue / 6000.0 * 255, 0, 255).astype(np.uint8)

                    rgb = np.stack([red_scaled, green_scaled, blue_scaled], axis=0)

                    profile = r.profile
                    profile.update(
                        count=3,
                        dtype='uint8',
                        compress='lzw',
                        tiled=True
                    )

                    with rasterio.open(str(rgb_composite), "w", **profile) as dst:
                        dst.write(rgb)

                composite_size_mb = rgb_composite.stat().st_size / (1024**2)
                print(f"✓ ({composite_size_mb:.1f} MB)")
            except Exception as e:
                print(f"✗ Error creating composite: {e}")

        for f in rgb_files:
            if f.exists():
                f.unlink()
        print(f"    Cleaned up individual RGB band files")

        metadata_file = item_dir / "metadata.json"
        with open(metadata_file, 'w') as f:
            import json
            json.dump(item.to_dict(), f, indent=2)

    print(f"\n✓ Successfully downloaded {len(items)} products")

print(f"\n{'='*60}")
print("Download complete!")
print(f"{'='*60}")
