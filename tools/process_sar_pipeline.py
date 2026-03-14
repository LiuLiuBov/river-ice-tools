#!/usr/bin/env python3
"""
Complete SAR processing pipeline: preprocess, clean, and mask all SAR files.

Takes a directory containing SAR .zip files (searches recursively), then:
1. Preprocesses with SNAP GPT (subset, orbit, denoise, calibrate, terrain correct)
2. Cleans the images (removes artifacts, normalizes)
3. Applies water mask
4. Saves final output to specified directory

Skips files that have already been processed at each stage.
"""

import subprocess
import argparse
import sys
from pathlib import Path
from clean_sar import clean_sar_image
from apply_water_mask import apply_water_mask


# ─── Configure these paths before running ────────────────────────────────────
GPT_PATH = "/path/to/esa-snap/bin/gpt"
GRAPH_PATH = "/path/to/data/useful/proc-s1-grd.xml"
DEFAULT_MASK_PATH = "/path/to/data/useful/land_mask.tif"
# ─────────────────────────────────────────────────────────────────────────────


def get_output_filename(input_path, suffix):
    """Generate output filename from input file with suffix"""
    stem = input_path.stem
    if stem.endswith('.zip'):
        stem = stem[:-4]
    return f"{stem}_{suffix}.tif"


def find_sar_files(input_dir, date_patterns=None):
    """
    Find all Sentinel-1 .zip files in the directory (recursive).
    Optionally filter by date patterns in filename.
    """
    zip_files = list(input_dir.rglob("S1*.zip"))
    
    if date_patterns:
        filtered = []
        for f in zip_files:
            if any(pattern in f.name for pattern in date_patterns):
                filtered.append(f)
        return sorted(filtered)
    
    return sorted(zip_files)


def preprocess_sar(input_file, output_file, graph_path, gpt_path):
    """Run SNAP GPT preprocessing on a single SAR file"""
    print(f"  → Preprocessing with SNAP GPT...")
    
    cmd = [
        gpt_path,
        graph_path,
        f"-Psource={input_file}",
        f"-Poutput={output_file}"
    ]
    
    try:
        result = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True
        )
        print(f"  ✓ Preprocessed: {output_file.name}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"  ✗ Preprocessing failed:")
        if e.stderr:
            error_lines = e.stderr.strip().split('\n')
            for line in error_lines[-5:]:
                if line.strip():
                    print(f"    {line}")
        return False


def clean_sar(input_file, output_file, patch_size=1024):
    """Clean SAR image"""
    print(f"  → Cleaning image...")
    try:
        clean_sar_image(str(input_file), str(output_file), patch_size=patch_size)
        print(f"  ✓ Cleaned: {output_file.name}")
        return True
    except Exception as e:
        print(f"  ✗ Cleaning failed: {e}")
        return False


def mask_sar(input_file, output_file, mask_path, patch_size=1024):
    """Apply water mask to SAR image"""
    print(f"  → Applying water mask...")
    try:
        apply_water_mask(str(input_file), str(mask_path), str(output_file), patch_size)
        print(f"  ✓ Masked: {output_file.name}")
        return True
    except Exception as e:
        print(f"  ✗ Masking failed: {e}")
        return False


def process_single_file(input_file, temp_dir, output_dir, mask_path, gpt_path, graph_path, patch_size):
    """
    Process a single SAR file through the complete pipeline.
    
    Returns:
        tuple: (success: bool, stage: str) - stage indicates where processing stopped
    """
    base_name = input_file.stem
    if base_name.endswith('.zip'):
        base_name = base_name[:-4]
    
    preprocessed_file = temp_dir / "preprocessed" / f"{base_name}_TC.tif"
    cleaned_file = temp_dir / "cleaned" / f"{base_name}_TC_cleaned.tif"
    final_file = output_dir / f"{base_name}_TC_masked.tif"
    
    preprocessed_file.parent.mkdir(parents=True, exist_ok=True)
    cleaned_file.parent.mkdir(parents=True, exist_ok=True)
    
    if final_file.exists():
        return True, "already_complete"
    
    if not preprocessed_file.exists():
        if not preprocess_sar(input_file, preprocessed_file, graph_path, gpt_path):
            return False, "preprocess"
    else:
        print(f"  ⊘ Using existing preprocessed file")
    
    if not cleaned_file.exists():
        if not clean_sar(preprocessed_file, cleaned_file, patch_size):
            return False, "clean"
    else:
        print(f"  ⊘ Using existing cleaned file")
    
    # Step 3: Mask
    if not mask_sar(cleaned_file, final_file, mask_path, patch_size):
        return False, "mask"
    
    return True, "complete"


def main():
    # ─── Configure these paths and filters before running ─────────────────────
    BASE_DIR = Path("/path/to/data/sar_imagery_raw")

    # Subfolders within BASE_DIR to search (one per AOI / KML)
    PARENT_FOLDERS = [
        "aoi_folder_1",
        "aoi_folder_2",
    ]

    # Optional: filter SAR files by date substring in filename (e.g. "202601")
    FOLDER_PATTERNS = ["202601", "202602"]

    OUTPUT_DIR = Path("/path/to/data/sar_masked")
    TEMP_DIR = Path("/path/to/data/sar_temp")
    # ──────────────────────────────────────────────────────────────────────────
    MASK_PATH = Path(DEFAULT_MASK_PATH)
    PATCH_SIZE = 1024
    
    gpt_path = Path(GPT_PATH)
    graph_path = Path(GRAPH_PATH)
    
    if not BASE_DIR.exists():
        print(f"Error: Base directory not found: {BASE_DIR}")
        sys.exit(1)
    
    if not gpt_path.exists():
        print(f"Error: GPT executable not found: {gpt_path}")
        sys.exit(1)
    
    if not graph_path.exists():
        print(f"Error: Processing graph not found: {graph_path}")
        sys.exit(1)
    
    if not MASK_PATH.exists():
        print(f"Error: Mask file not found: {MASK_PATH}")
        sys.exit(1)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"Searching in parent folders: {', '.join(PARENT_FOLDERS)}")
    print(f"Filtering SAR files by date patterns: {', '.join(FOLDER_PATTERNS)}")
    print(f"Base directory: {BASE_DIR}\n")
    
    all_sar_files = []
    
    for parent_name in PARENT_FOLDERS:
        parent_path = BASE_DIR / parent_name
        if not parent_path.exists():
            print(f"⚠ Warning: Parent folder not found: {parent_name}")
            continue
        
        print(f"Searching in: {parent_name}")
        files = find_sar_files(parent_path, date_patterns=FOLDER_PATTERNS)
        if files:
            print(f"  ✓ Found {len(files)} file(s) matching date patterns")
            for f in files:
                print(f"    - {f.name}")
            all_sar_files.extend(files)
        else:
            print(f"  No SAR files found matching date patterns")
        print()
    
    if not all_sar_files:
        print(f"\nNo Sentinel-1 .zip files found matching patterns: {FOLDER_PATTERNS}")
        sys.exit(0)
    
    print(f"\nTotal: {len(all_sar_files)} SAR file(s) to process")
    print(f"\nConfiguration:")
    print(f"  Base directory:   {BASE_DIR}")
    print(f"  Output directory: {OUTPUT_DIR}")
    print(f"  Temp directory:   {TEMP_DIR}")
    print(f"  Water mask:       {MASK_PATH}")
    print(f"  Patch size:       {PATCH_SIZE}")
    
    print(f"\n{'='*70}")
    print(f"Starting pipeline processing...")
    print(f"{'='*70}\n")
    
    stats = {
        'completed': 0,
        'already_done': 0,
        'failed_preprocess': 0,
        'failed_clean': 0,
        'failed_mask': 0
    }
    
    for i, input_file in enumerate(all_sar_files, 1):
        print(f"[{i}/{len(all_sar_files)}] {input_file.name}")
        print("-" * 70)
        
        try:
            success, stage = process_single_file(
                input_file, 
                TEMP_DIR, 
                OUTPUT_DIR, 
                MASK_PATH, 
                gpt_path, 
                graph_path,
                PATCH_SIZE
            )
            
            if stage == "already_complete":
                print(f"  ⊘ Already processed - skipping")
                stats['already_done'] += 1
            elif success:
                print(f"  ✓ Pipeline complete!")
                stats['completed'] += 1
            else:
                stats[f'failed_{stage}'] += 1
                
        except KeyboardInterrupt:
            print("\n\nProcessing interrupted by user")
            raise
        except Exception as e:
            print(f"  ✗ Unexpected error: {e}")
            stats['failed_preprocess'] += 1
        
        print()
    
    print(f"{'='*70}")
    print(f"Pipeline processing complete!")
    print(f"{'='*70}")
    print(f"Successfully processed:     {stats['completed']}")
    print(f"Already done (skipped):     {stats['already_done']}")
    print(f"Failed at preprocessing:    {stats['failed_preprocess']}")
    print(f"Failed at cleaning:         {stats['failed_clean']}")
    print(f"Failed at masking:          {stats['failed_mask']}")
    print(f"\nFinal output directory: {OUTPUT_DIR}")
    print(f"Intermediate files: {TEMP_DIR}")
    print(f"{'='*70}")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nScript terminated by user")
        sys.exit(130)
