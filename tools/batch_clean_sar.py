#!/usr/bin/env python3
"""
Batch clean SAR TIF images from a directory.
"""
import argparse
import os
from pathlib import Path
from clean_sar import clean_sar_image


def batch_clean_sar(input_dir, output_dir):
    """
    Clean all SAR TIF files in input directory and save to output directory.
    
    Args:
        input_dir: Path to directory containing input SAR TIF files
        output_dir: Path to directory for cleaned output files
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)
    
    # Create output directory if it doesn't exist
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Find all TIF files
    tif_files = list(input_path.glob('*.tif'))
    
    if not tif_files:
        print(f"No TIF files found in {input_dir}")
        return
    
    print(f"Found {len(tif_files)} TIF files to process")
    print(f"Output directory: {output_dir}\n")
    
    # Process each file
    for i, tif_file in enumerate(tif_files, 1):
        print(f"\n[{i}/{len(tif_files)}] Processing: {tif_file.name}")
        print("-" * 60)
        
        # Create output path with same filename
        output_file = output_path / tif_file.name
        
        try:
            clean_sar_image(str(tif_file), str(output_file))
        except Exception as e:
            print(f"ERROR processing {tif_file.name}: {e}")
            continue
    
    print(f"\n{'='*60}")
    print(f"Batch processing complete!")
    print(f"Processed {len(tif_files)} files")


def main():
    parser = argparse.ArgumentParser(
        description='Batch clean SAR TIF images from a directory'
    )
    parser.add_argument(
        '--input-dir',
        required=True,
        help='Path to directory containing input SAR TIF files'
    )
    parser.add_argument(
        '--output-dir',
        required=True,
        help='Path to directory for cleaned output files'
    )
    
    args = parser.parse_args()
    batch_clean_sar(args.input_dir, args.output_dir)


if __name__ == '__main__':
    main()
