#!/usr/bin/env python3
"""
Script to crop one raster image to match the extent of another raster image
"""

import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.windows import from_bounds
import numpy as np
import argparse
from pathlib import Path


def crop_raster_to_match(source_path, target_path, output_path=None):
    """
    Crop source raster to match the spatial extent of target raster
    
    Args:
        source_path (str): Path to source raster to be cropped
        target_path (str): Path to target raster whose extent to match
        output_path (str): Path for output cropped raster (optional)
    
    Returns:
        str: Path to output file
    """
    
    # Generate output path if not provided
    if output_path is None:
        source_name = Path(source_path).stem
        source_parent = Path(source_path).parent
        output_path = source_parent / f"{source_name}_cropped.tif"
    
    output_path = str(output_path)
    
    print(f"Source raster: {source_path}")
    print(f"Target raster: {target_path}")
    print(f"Output path: {output_path}")
    
    # Open target to get its extent
    with rasterio.open(target_path) as target:
        target_bounds = target.bounds
        target_crs = target.crs
        
        print(f"\nTarget extent:")
        print(f"  CRS: {target_crs}")
        print(f"  Bounds: {target_bounds}")
        print(f"  Width: {target.width}, Height: {target.height}")
        print(f"  Resolution: {target.res}")
    
    # Open source and crop to target extent
    with rasterio.open(source_path) as src:
        src_crs = src.crs
        
        print(f"\nSource extent:")
        print(f"  CRS: {src_crs}")
        print(f"  Bounds: {src.bounds}")
        print(f"  Width: {src.width}, Height: {src.height}")
        print(f"  Resolution: {src.res}")
        
        # Check if CRS match
        if src_crs != target_crs:
            print(f"\nWarning: CRS mismatch!")
            print(f"  Source CRS: {src_crs}")
            print(f"  Target CRS: {target_crs}")
            print(f"  Will reproject target to source CRS, then crop")
        
        # Get window for cropping
        # If CRS doesn't match, reproject target bounds to source CRS first
        if src_crs != target_crs:
            # Reproject target bounds to source CRS
            from rasterio.warp import transform_bounds
            
            print(f"\nReprojecting target bounds to source CRS...")
            target_bounds_in_src_crs = transform_bounds(
                target_crs, src_crs, *target_bounds
            )
            print(f"  Reprojected bounds: {target_bounds_in_src_crs}")
            
            # Use reprojected bounds for cropping
            crop_bounds = target_bounds_in_src_crs
        else:
            crop_bounds = target_bounds
        
        # Calculate window from bounds
        try:
            window = from_bounds(*crop_bounds, transform=src.transform)
            
            # Read the windowed data
            out_data = src.read(window=window)
            
            # Calculate the transform for the windowed data
            out_transform = src.window_transform(window)
            
            # Get the actual window bounds (may differ slightly from target)
            window_bounds = rasterio.windows.bounds(window, src.transform)
            
            print(f"\nCropping window:")
            print(f"  Window: {window}")
            print(f"  Actual bounds: {window_bounds}")
            
            # Write output
            out_meta = src.meta.copy()
            out_meta.update({
                'height': int(window.height),
                'width': int(window.width),
                'transform': out_transform,
                'compress': 'lzw',
                'BIGTIFF': 'YES'
            })
            
            with rasterio.open(output_path, 'w', **out_meta) as dst:
                dst.write(out_data)
            
        except ValueError as e:
            print(f"\nError: Could not crop to target bounds: {e}")
            print("The target extent may not overlap with the source extent.")
            return None
    
    print(f"\n✓ Successfully cropped to: {output_path}")
    
    # Verify output
    with rasterio.open(output_path) as result:
        print(f"\nOutput raster:")
        print(f"  CRS: {result.crs}")
        print(f"  Bounds: {result.bounds}")
        print(f"  Width: {result.width}, Height: {result.height}")
        print(f"  Resolution: {result.res}")
    
    return output_path


def main():
    parser = argparse.ArgumentParser(
        description='Crop one raster to match the spatial extent of another raster'
    )
    parser.add_argument(
        'source',
        help='Path to source raster to be cropped'
    )
    parser.add_argument(
        'target',
        help='Path to target raster whose extent to match'
    )
    parser.add_argument(
        '-o', '--output',
        help='Path for output cropped raster (default: source_cropped.tif)'
    )
    
    args = parser.parse_args()
    
    # Validate inputs
    if not Path(args.source).exists():
        print(f"Error: Source file not found: {args.source}")
        return 1
    
    if not Path(args.target).exists():
        print(f"Error: Target file not found: {args.target}")
        return 1
    
    # Crop
    result = crop_raster_to_match(args.source, args.target, args.output)
    
    if result is None:
        return 1
    
    return 0


if __name__ == '__main__':
    exit(main())
