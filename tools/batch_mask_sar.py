#!/usr/bin/env python3
"""
Batch apply water mask to all SAR images in a directory.
"""
import argparse
from pathlib import Path
from apply_water_mask import apply_water_mask


def batch_mask_images(input_dir, output_dir, mask_path, patch_size=1024):
    """
    Apply water mask to all TIF files in input directory.
    
    Args:
        input_dir: Path to directory containing input images
        output_dir: Path to directory for output masked images
        mask_path: Path to the water mask file
        patch_size: Size of patches to process (default: 1024)
    """
    input_dir = Path(input_dir)
    output_dir = Path(output_dir)
    mask_path = Path(mask_path)
    
    if not input_dir.exists():
        print(f"Error: Input directory not found: {input_dir}")
        return 1
    
    if not mask_path.exists():
        print(f"Error: Mask file not found: {mask_path}")
        return 1
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    tif_files = sorted(input_dir.glob('*.tif'))
    
    if not tif_files:
        print(f"No TIF files found in {input_dir}")
        return 1
    
    print(f"Found {len(tif_files)} TIF files to process")
    print(f"Input directory: {input_dir}")
    print(f"Output directory: {output_dir}")
    print(f"Mask file: {mask_path}")
    print()
    
    for idx, image_path in enumerate(tif_files, 1):
        print(f"[{idx}/{len(tif_files)}] Processing: {image_path.name}")
        
        output_path = output_dir / image_path.name.replace('_cleaned.tif', '_masked.tif')
        if not output_path.name.endswith('_masked.tif'):
            output_path = output_dir / image_path.name.replace('.tif', '_masked.tif')
        
        try:
            apply_water_mask(str(image_path), str(mask_path), str(output_path), patch_size)
        except Exception as e:
            print(f"Error processing {image_path.name}: {e}")
            continue
        
        print()
    
    print(f"Batch processing complete!")
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Batch apply water mask to all SAR images in a directory'
    )
    parser.add_argument(
        '--input-dir',
        type=str,
        required=True,
        help='Directory containing input SAR images'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        required=True,
        help='Directory for output masked images'
    )
    parser.add_argument(
        '--mask',
        type=str,
        required=True,
        help='Path to the water mask file'
    )
    parser.add_argument(
        '--patch-size',
        type=int,
        default=1024,
        help='Size of patches to process (default: 1024)'
    )
    
    args = parser.parse_args()
    
    return batch_mask_images(args.input_dir, args.output_dir, args.mask, args.patch_size)


if __name__ == '__main__':
    exit(main())
