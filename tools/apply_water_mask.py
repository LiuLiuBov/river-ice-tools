#!/usr/bin/env python3
"""
Apply water mask to an image.
- Where mask = 1 (water): keep pixel values
- Where mask = 0 (land): set all bands to null
- Where mask = null: set all bands to null
"""

import argparse
import numpy as np
import rasterio
from rasterio.warp import reproject, Resampling, calculate_default_transform
from rasterio.windows import Window
from pathlib import Path


def align_mask_to_image(mask_path, image_path):
    """
    Align mask to match the image's CRS, transform, and shape.
    
    Args:
        mask_path: Path to the mask TIF file
        image_path: Path to the image TIF file
        
    Returns:
        Aligned mask as numpy array
    """
    with rasterio.open(image_path) as img_src:
        img_crs = img_src.crs
        img_transform = img_src.transform
        img_shape = (img_src.height, img_src.width)
        
        with rasterio.open(mask_path) as mask_src:
            if (mask_src.crs == img_crs and 
                mask_src.transform == img_transform and 
                mask_src.shape == img_shape):
                return mask_src.read(1)
            
            mask_aligned = np.empty(img_shape, dtype=mask_src.dtypes[0])
            
            reproject(
                source=rasterio.band(mask_src, 1),
                destination=mask_aligned,
                src_transform=mask_src.transform,
                src_crs=mask_src.crs,
                dst_transform=img_transform,
                dst_crs=img_crs,
                resampling=Resampling.nearest,
                src_nodata=mask_src.nodata,
                dst_nodata=mask_src.nodata
            )
            
            return mask_aligned


def apply_water_mask(image_path, mask_path, output_path, patch_size=1024):
    """
    Apply water mask to image. Processes in patches to reduce memory usage.
    
    Args:
        image_path: Path to the input image TIF file
        mask_path: Path to the mask TIF file
        output_path: Path for the output masked image
        patch_size: Size of patches to process (default: 1024)
    """
    print(f"Reading image: {image_path}")
    print(f"Reading mask: {mask_path}")
    
    print("Aligning mask to image...")
    mask = align_mask_to_image(mask_path, image_path)

    with rasterio.open(image_path) as src:
        
        print(f"Image shape: ({src.count}, {src.height}, {src.width})")
        print(f"Mask shape: {mask.shape}")
        print(f"Image CRS: {src.crs}")
        print(f"Image dtype: {src.dtypes[0]}")
        
        nodata = src.nodata
        if nodata is None:
            if np.issubdtype(src.dtypes[0], np.integer):
                nodata = 0
            else:
                nodata = np.nan
        
        print(f"Using nodata value: {nodata}")
        
        output_meta = src.meta.copy()
        output_meta['nodata'] = nodata
        output_meta['BIGTIFF'] = 'YES'  # Enable BigTIFF for large files
        
        # Initialize counters
        total_water_pixels = 0
        total_land_pixels = 0
        total_pixels = src.height * src.width
        
        print(f"Processing in {patch_size}x{patch_size} patches...")
        
        # Create output file
        with rasterio.open(output_path, 'w', **output_meta) as dst:
            # Process in patches
            for row in range(0, src.height, patch_size):
                for col in range(0, src.width, patch_size):
                    # Calculate window size
                    height = min(patch_size, src.height - row)
                    width = min(patch_size, src.width - col)
                    window = Window(col, row, width, height)
                    
                    # Read image patch
                    image_data = src.read(window=window)
                    
                    # Get corresponding mask patch
                    mask_patch = mask[row:row+height, col:col+width]
                    
                    # Apply masking logic:
                    # - mask == 1 (water): keep pixels (already read)
                    # - mask == 0 (land): set to nodata
                    # - mask == null: set to nodata
                    
                    mask_is_water = (mask_patch == 1)
                    pixels_to_mask = ~mask_is_water
                    
                    # Count pixels
                    total_water_pixels += np.sum(mask_is_water)
                    total_land_pixels += np.sum(pixels_to_mask)
                    
                    # Apply mask to all bands
                    for band_idx in range(image_data.shape[0]):
                        image_data[band_idx][pixels_to_mask] = nodata
                    
                    # Write patch
                    dst.write(image_data, window=window)
                    
                    # Progress indicator
                    current_pixel = (row + height) * src.width
                    progress = (current_pixel / total_pixels) * 100
                    print(f"\rProgress: {progress:.1f}%", end='', flush=True)
        
        print()  # New line after progress
        water_percentage = (total_water_pixels / total_pixels) * 100
        land_percentage = (total_land_pixels / total_pixels) * 100
        print(f"Water pixels (mask=1): {total_water_pixels} ({water_percentage:.2f}%)")
        print(f"Masked pixels (mask=0 or null): {total_land_pixels} ({land_percentage:.2f}%)")
    
    print(f"Writing output to: {output_path}")
    print("Done!")


def main():
    parser = argparse.ArgumentParser(
        description="Apply water mask to an image. "
                    "Keeps pixels where mask=1 (water), sets others to nodata."
    )
    parser.add_argument(
        '--mask',
        type=str,
        required=True,
        help='Path to the mask TIF file (1=water, 0=land, null=nothing)'
    )
    parser.add_argument(
        '--image',
        type=str,
        required=True,
        help='Path to the input image TIF file'
    )
    parser.add_argument(
        '--output',
        type=str,
        required=True,
        help='Path for the output masked image'
    )
    parser.add_argument(
        '--patch-size',
        type=int,
        default=1024,
        help='Size of patches to process (default: 1024)'
    )
    
    args = parser.parse_args()
    
    mask_path = Path(args.mask)
    image_path = Path(args.image)
    output_path = Path(args.output)
    
    if not mask_path.exists():
        print(f"Error: Mask file not found: {mask_path}")
        return 1
    
    if not image_path.exists():
        print(f"Error: Image file not found: {image_path}")
        return 1
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    apply_water_mask(image_path, mask_path, output_path, args.patch_size)
    
    return 0


if __name__ == '__main__':
    exit(main())

# python tools/apply_water_mask.py \
#   --mask /path/to/water_mask.tif \
#   --image /path/to/input_sar.tif \
#   --output /path/to/output_masked.tif