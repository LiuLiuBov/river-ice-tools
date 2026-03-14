#!/usr/bin/env python3
"""
Clean SAR TIF images by setting pixels with all bands equal to 0 to null/nodata.
"""
import argparse
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.windows import Window


def clean_sar_image(input_path, output_path=None, patch_size=1024):
    """
    Clean SAR image by setting pixels where all bands are 0 to nodata.
    Processes image in patches to reduce memory usage.
    
    Args:
        input_path: Path to input SAR TIF file
        output_path: Path to output TIF file (if None, overwrites input)
        patch_size: Size of patches to process (default: 1024)
    """
    if output_path is None:
        output_path = input_path.replace('.tif', '_cleaned.tif')
    
    print(f"Reading: {input_path}")
    
    with rasterio.open(input_path) as src:
        profile = src.profile.copy()
        
        print(f"Image shape: ({src.count}, {src.height}, {src.width})")
        print(f"Data type: {src.dtypes[0]}")
        print(f"Number of bands: {src.count}")
        
        # Set nodata value in profile
        if src.dtypes[0] in ['float32', 'float64']:
            nodata_value = np.nan
        else:
            nodata_value = 0
        
        profile['nodata'] = nodata_value
        profile['BIGTIFF'] = 'YES'  # Enable BigTIFF for large files
        
        # Initialize counters
        total_zero_pixels = 0
        total_pixels = src.height * src.width
        
        print(f"Processing in {patch_size}x{patch_size} patches...")
        
        # Create output file
        with rasterio.open(output_path, 'w', **profile) as dst:
            # Process in patches
            for row in range(0, src.height, patch_size):
                for col in range(0, src.width, patch_size):
                    # Calculate window size
                    height = min(patch_size, src.height - row)
                    width = min(patch_size, src.width - col)
                    window = Window(col, row, width, height)
                    
                    # Read patch
                    data = src.read(window=window)
                    
                    # Create mask where all bands are 0
                    all_zero_mask = np.all(data == 0, axis=0)
                    
                    # Count zero pixels in this patch
                    total_zero_pixels += np.sum(all_zero_mask)
                    
                    # Apply mask to all bands
                    for i in range(data.shape[0]):
                        data[i][all_zero_mask] = nodata_value
                    
                    # Write patch
                    dst.write(data, window=window)
                    
                    # Progress indicator
                    current_pixel = (row + height) * src.width
                    progress = (current_pixel / total_pixels) * 100
                    print(f"\rProgress: {progress:.1f}%", end='', flush=True)
        
        print()  # New line after progress
        percentage = (total_zero_pixels / total_pixels) * 100
        print(f"Pixels with all bands = 0: {total_zero_pixels} ({percentage:.2f}%)")
    
    print(f"Writing cleaned image to: {output_path}")
    print("Done!")


def main():
    parser = argparse.ArgumentParser(
        description='Clean SAR TIF images by setting all-zero pixels to nodata'
    )
    parser.add_argument(
        '--input',
        required=True,
        help='Path to input SAR TIF file'
    )
    parser.add_argument(
        '--output',
        help='Path to output TIF file (default: input_cleaned.tif)'
    )
    parser.add_argument(
        '--patch-size',
        type=int,
        default=1024,
        help='Size of patches to process (default: 1024)'
    )
    
    args = parser.parse_args()
    clean_sar_image(args.input, args.output, args.patch_size)


if __name__ == '__main__':
    main()
