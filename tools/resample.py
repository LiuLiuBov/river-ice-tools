#!/usr/bin/env python3
"""
Script to resample a TIFF image to 10m resolution
"""

import rasterio
from rasterio.enums import Resampling
from rasterio.warp import calculate_default_transform, reproject
import numpy as np
import os

def resample_tiff_to_10m(input_path, output_path=None):
    """
    Resample a TIFF image to 10m resolution
    
    Args:
        input_path (str): Path to input TIFF file
        output_path (str): Path for output TIFF file (optional)
    """
    
    if output_path is None:
        base_name = os.path.splitext(input_path)[0]
        output_path = f"{base_name}_10m.tiff"
    
    with rasterio.open(input_path) as src:
        src_crs = src.crs
        src_transform = src.transform
        
        new_transform = rasterio.Affine(
            10.0, src_transform.b, src_transform.c,
            src_transform.d, -10.0, src_transform.f
        )
        
        new_width = int((src.bounds.right - src.bounds.left) / 10.0)
        new_height = int((src.bounds.top - src.bounds.bottom) / 10.0)
        
        print(f"Original resolution: {abs(src_transform.a):.2f}m x {abs(src_transform.e):.2f}m")
        print(f"Original dimensions: {src.width} x {src.height}")
        print(f"New resolution: 10.0m x 10.0m")
        print(f"New dimensions: {new_width} x {new_height}")
        
        with rasterio.open(
            output_path,
            'w',
            driver='GTiff',
            height=new_height,
            width=new_width,
            count=src.count,
            dtype=src.dtypes[0], 
            crs=src_crs,
            transform=new_transform,
            nodata=src.nodata, 
            compress='lzw'
        ) as dst:
            
            for i in range(1, src.count + 1):
                reproject(
                    source=rasterio.band(src, i),
                    destination=rasterio.band(dst, i),
                    src_transform=src_transform,
                    src_crs=src_crs,
                    dst_transform=new_transform,
                    dst_crs=src_crs,
                    resampling=Resampling.nearest,
                    src_nodata=src.nodata, 
                    dst_nodata=src.nodata 
                )
    
    print(f"Resampled image saved to: {output_path}")
    return output_path

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Resample a TIFF image to 10m resolution")
    parser.add_argument("--input", required=True, help="Path to input TIFF file")
    parser.add_argument("--output", help="Path for output TIFF file (default: <input>_10m.tiff)")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Error: Input file not found: {args.input}")
        exit(1)

    try:
        output_file = resample_tiff_to_10m(args.input, args.output)
        print("Resampling completed successfully!")
    except Exception as e:
        print(f"Error during resampling: {e}")