#!/usr/bin/env python3
"""
Crop land cover TIF file to specified region boundary
"""

import subprocess
import sys
from pathlib import Path

def crop_raster(input_tif, boundary_geojson, output_tif):
    """
    Crop a raster file using a GeoJSON boundary
    
    Args:
        input_tif: Path to input TIF file
        boundary_geojson: Path to GeoJSON file with boundary
        output_tif: Path to output cropped TIF file
    """
    
    if not Path(input_tif).exists():
        print(f"Error: Input TIF file not found: {input_tif}")
        sys.exit(1)
    
    if not Path(boundary_geojson).exists():
        print(f"Error: Boundary GeoJSON file not found: {boundary_geojson}")
        sys.exit(1)
    
    print(f"Cropping {Path(input_tif).name} to {Path(boundary_geojson).name}...")
    print(f"Output: {output_tif}")
    
    cmd = [
        'gdalwarp',
        '-overwrite',  
        '-cutline', boundary_geojson,
        '-crop_to_cutline',
        '-of', 'GTiff',
        '-co', 'COMPRESS=LZW',  
        '-co', 'TILED=YES',  
        input_tif,
        output_tif
    ]
    
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True
        )
        
        print("\nSuccess! Cropped file created:")
        print(f"  {output_tif}")
        
        if result.stdout:
            print("\nGDAL output:")
            print(result.stdout)
            
    except subprocess.CalledProcessError as e:
        print(f"\nError running gdalwarp:")
        print(e.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nOperation cancelled by user")
        sys.exit(130)

if __name__ == "__main__":
    base_dir = Path(__file__).parent.parent
    data_dir = base_dir / "data" / "useful"
    
    input_tif = data_dir / "landcover-2020-classification.tif"
    boundary_geojson = data_dir / "ENR_Admin_Regions.geojson"
    output_tif = data_dir / "landcover-2020-classification-cropped.tif"
    
    crop_raster(str(input_tif), str(boundary_geojson), str(output_tif))
