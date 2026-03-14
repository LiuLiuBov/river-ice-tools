"""
Find temporal overlaps between SAR and Sentinel-2 optical imagery.

Identifies SAR and optical images acquired within 1-2 days of each other,
then checks for spatial overlap using metadata.
"""

from pathlib import Path
from datetime import datetime, timedelta
import re
import json
import zipfile
import argparse
from shapely.geometry import box, shape
from shapely.ops import transform
import pyproj


def parse_args():
    parser = argparse.ArgumentParser(description="Find temporal and spatial overlaps between SAR and Sentinel-2 imagery")
    parser.add_argument("--sar-dir", required=True, help="Directory containing raw Sentinel-1 .zip files")
    parser.add_argument("--optical-dir", required=True, help="Directory containing downloaded Sentinel-2 scenes")
    parser.add_argument("--output", default="temporal_overlaps.txt", help="Output report file (default: temporal_overlaps.txt)")
    parser.add_argument("--max-days", type=int, default=2, help="Maximum days between SAR and optical acquisitions (default: 2)")
    return parser.parse_args()


args = parse_args()
sar_dir = Path(args.sar_dir)
optical_dir = Path(args.optical_dir)
max_time_diff = args.max_days

def extract_sar_date(filename):
    """
    Extract date from SAR filename.
    Format: S1A_IW_GRDH_1SDV_YYYYMMDDTHHMMSS_...
    """
    match = re.search(r'(\d{8})T\d{6}', filename)
    if match:
        date_str = match.group(1)
        return datetime.strptime(date_str, '%Y%m%d')
    return None

def extract_optical_date(folder_name):
    """
    Extract date from Sentinel-2 folder name.
    Format: S2X_MSIL2A_YYYYMMDDTHHMMSS_...
    """
    match = re.search(r'(\d{8})T\d{6}', folder_name)
    if match:
        date_str = match.group(1)
        return datetime.strptime(date_str, '%Y%m%d')
    return None

def get_sar_bbox(zip_path):
    """
    Extract bounding box from SAR zip file.
    Reads manifest.safe to get footprint coordinates.
    """
    try:
        if not zipfile.is_zipfile(zip_path):
            return None
            
        with zipfile.ZipFile(zip_path, 'r') as z:
            manifest_files = [f for f in z.namelist() if f.endswith('manifest.safe')]
            if not manifest_files:
                return None
            
            manifest_content = z.read(manifest_files[0]).decode('utf-8')
            
            coord_match = re.search(r'<gml:coordinates>(.*?)</gml:coordinates>', manifest_content, re.DOTALL)
            if coord_match:
                coords_str = coord_match.group(1).strip()
                coords = []
                for pair in coords_str.split():
                    if ',' in pair:
                        lat, lon = map(float, pair.split(','))
                        coords.append((lon, lat))
                
                if coords:
                    from shapely.geometry import Polygon
                    poly = Polygon(coords)
                    return poly
    except Exception as e:
        pass
    return None

def get_optical_bbox(rgb_path):
    """
    Extract bounding box from Sentinel-2 metadata.json file.
    Much faster and more reliable than reading from raster file.
    """
    try:
        metadata_file = rgb_path.parent / "metadata.json"
        
        if metadata_file.exists():
            with open(metadata_file, 'r') as f:
                metadata = json.load(f)
                
            if 'bbox' in metadata:
                bbox_coords = metadata['bbox']
                return box(*bbox_coords)
            
            if 'geometry' in metadata and metadata['geometry']['type'] == 'Polygon':
                coords = metadata['geometry']['coordinates'][0]
                lons = [c[0] for c in coords]
                lats = [c[1] for c in coords]
                return box(min(lons), min(lats), max(lons), max(lats))
    except Exception as e:
        pass
    return None

print("Scanning SAR files...")
sar_files = []
for sar_file in sar_dir.rglob("*.zip"):
    if sar_file.name.startswith('S1'): 
        date = extract_sar_date(sar_file.name)
        if date:
            bbox = get_sar_bbox(sar_file)
            sar_files.append({
                'path': sar_file,
                'name': sar_file.name,
                'date': date,
                'bbox': bbox
            })

print(f"Found {len(sar_files)} SAR files")
sar_with_bbox = sum(1 for s in sar_files if s['bbox'] is not None)
print(f"  {sar_with_bbox} with valid spatial metadata")

print("\nScanning Sentinel-2 RGB files...")
optical_files = []
for rgb_file in optical_dir.rglob("rgb.tif"):
    scene_folder = rgb_file.parent.name
    date = extract_optical_date(scene_folder)
    if date:
        bbox = get_optical_bbox(rgb_file)
        optical_files.append({
            'path': rgb_file,
            'scene': scene_folder,
            'date': date,
            'bbox': bbox
        })

print(f"Found {len(optical_files)} Sentinel-2 RGB files")
optical_with_bbox = sum(1 for o in optical_files if o['bbox'] is not None)
print(f"  {optical_with_bbox} with valid spatial metadata")

print(f"\n{'='*80}")
print(f"Temporal Overlaps (within {max_time_diff} days)")
print(f"{'='*80}\n")

overlaps = []

for sar in sar_files:
    for optical in optical_files:
        time_diff = abs((sar['date'] - optical['date']).days)
        
        if time_diff <= max_time_diff:
            spatial_overlap = False
            overlap_area = None
            
            if sar['bbox'] is not None and optical['bbox'] is not None:
                try:
                    if sar['bbox'].intersects(optical['bbox']):
                        spatial_overlap = True
                        intersection = sar['bbox'].intersection(optical['bbox'])
                        overlap_area = intersection.area
                except Exception as e:
                    print(f"Warning: Could not check spatial overlap: {e}")
            
            overlaps.append({
                'sar_file': sar['name'],
                'sar_path': sar['path'],
                'sar_date': sar['date'],
                'optical_scene': optical['scene'],
                'optical_path': optical['path'],
                'optical_date': optical['date'],
                'time_diff_days': time_diff,
                'spatial_overlap': spatial_overlap,
                'overlap_area': overlap_area
            })

overlaps.sort(key=lambda x: (
    not x['spatial_overlap'],
    -(x['overlap_area'] if x['overlap_area'] else 0),
    x['time_diff_days'],
    x['sar_date']
))

if len(overlaps) == 0:
    print("No temporal overlaps found.")
else:
    print(f"Found {len(overlaps)} temporal overlaps:\n")
    
    for i, overlap in enumerate(overlaps, 1):
        spatial_status = "✓ YES" if overlap['spatial_overlap'] else "✗ NO"
        print(f"{i}. Time difference: {overlap['time_diff_days']} day(s) | Spatial overlap: {spatial_status}")
        print(f"   SAR:     {overlap['sar_file']}")
        print(f"            Date: {overlap['sar_date'].strftime('%Y-%m-%d')}")
        print(f"   Optical: {overlap['optical_scene']}")
        print(f"            Date: {overlap['optical_date'].strftime('%Y-%m-%d')}")
        if overlap['spatial_overlap'] and overlap['overlap_area']:
            print(f"            Overlap area: {overlap['overlap_area']:.6f} deg²")
        print()

print(f"{'='*80}")
print("Summary:")
print(f"{'='*80}")
print(f"Total SAR files:        {len(sar_files)}")
print(f"Total Optical files:    {len(optical_files)}")
print(f"Temporal overlaps:      {len(overlaps)}")

spatial_overlaps = sum(1 for o in overlaps if o['spatial_overlap'])
print(f"Spatial overlaps:       {spatial_overlaps}")

same_day = sum(1 for o in overlaps if o['time_diff_days'] == 0)
one_day = sum(1 for o in overlaps if o['time_diff_days'] == 1)
two_days = sum(1 for o in overlaps if o['time_diff_days'] == 2)

print(f"\nBy time difference:")
print(f"  Same day (0 days):    {same_day}")
print(f"  1 day apart:          {one_day}")
print(f"  2 days apart:         {two_days}")

spatial_and_temporal = sum(1 for o in overlaps if o['spatial_overlap'])
print(f"\nBoth temporal AND spatial overlap: {spatial_and_temporal}")

output_file = Path(args.output)
output_file.parent.mkdir(parents=True, exist_ok=True)

with open(output_file, 'w') as f:
    f.write(f"Temporal Overlaps (within {max_time_diff} days)\n")
    f.write(f"{'='*80}\n\n")
    
    for i, overlap in enumerate(overlaps, 1):
        spatial_status = "YES" if overlap['spatial_overlap'] else "NO"
        f.write(f"{i}. Time difference: {overlap['time_diff_days']} day(s) | Spatial overlap: {spatial_status}\n")
        f.write(f"   SAR:     {overlap['sar_file']}\n")
        f.write(f"            Path: {overlap['sar_path']}\n")
        f.write(f"            Date: {overlap['sar_date'].strftime('%Y-%m-%d')}\n")
        f.write(f"   Optical: {overlap['optical_scene']}\n")
        f.write(f"            Path: {overlap['optical_path']}\n")
        f.write(f"            Date: {overlap['optical_date'].strftime('%Y-%m-%d')}\n")
        if overlap['spatial_overlap'] and overlap['overlap_area']:
            f.write(f"            Overlap area: {overlap['overlap_area']:.6f} deg²\n")
        f.write("\n")
    
    f.write(f"\n{'='*80}\n")
    f.write("Summary:\n")
    f.write(f"{'='*80}\n")
    f.write(f"Total SAR files:        {len(sar_files)}\n")
    f.write(f"Total Optical files:    {len(optical_files)}\n")
    f.write(f"Temporal overlaps:      {len(overlaps)}\n")
    spatial_overlaps = sum(1 for o in overlaps if o['spatial_overlap'])
    f.write(f"Spatial overlaps:       {spatial_overlaps}\n")
    f.write(f"\nBy time difference:\n")
    f.write(f"  Same day (0 days):    {same_day}\n")
    f.write(f"  1 day apart:          {one_day}\n")
    f.write(f"  2 days apart:         {two_days}\n")
    spatial_and_temporal = sum(1 for o in overlaps if o['spatial_overlap'])
    f.write(f"\nBoth temporal AND spatial overlap: {spatial_and_temporal}\n")

print(f"\nResults saved to: {output_file}")
