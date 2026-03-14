#!/usr/bin/env python3
"""
Preprocess all Sentinel-1 SAR imagery from NWT using SNAP GPT

Processes raw SAR .zip files through the SNAP processing graph:
- Subset to AOI
- Apply orbit file
- Thermal noise removal
- Calibration
- Terrain correction

Skips files that have already been processed.
"""

import subprocess
from pathlib import Path
import sys

# ─── Configure these paths before running ────────────────────────────────────
GPT_PATH = "/path/to/esa-snap/bin/gpt"
GRAPH_PATH = "/path/to/data/useful/proc-s1-grd.xml"
INPUT_DIR = Path("/path/to/data/nwt_sar_imagery_raw")
OUTPUT_DIR = Path("/path/to/data/nwt_sar_processed")
# ─────────────────────────────────────────────────────────────────────────────

def get_output_filename(input_path):
    """Generate output filename from input .zip file"""
    stem = input_path.stem
    return f"{stem}_TC.tif"

def find_sar_files(input_dir):
    """Find all Sentinel-1 .zip files in the input directory"""
    zip_files = list(input_dir.rglob("S1*.zip"))
    return sorted(zip_files)

def is_already_processed(output_path):
    """Check if output file already exists"""
    return output_path.exists()

def preprocess_sar(input_file, output_file, graph_path, gpt_path):
    """
    Run SNAP GPT preprocessing on a single SAR file
    
    Args:
        input_file: Path to input .zip file
        output_file: Path to output .tif file
        graph_path: Path to SNAP processing graph XML
        gpt_path: Path to GPT executable
    """
    print(f"\nProcessing: {input_file.name}")
    print(f"Output: {output_file.name}")
    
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
        
        if result.stdout:
            lines = result.stdout.strip().split('\n')
            for line in lines[-5:]:
                if line.strip():
                    print(f"  {line}")
        
        print(f"✓ Successfully processed: {output_file.name}")
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"✗ Error processing {input_file.name}:")
        if e.stderr:
            error_lines = e.stderr.strip().split('\n')
            for line in error_lines[-10:]:
                if line.strip():
                    print(f"  {line}")
        return False
    except KeyboardInterrupt:
        print("\n\nProcessing interrupted by user")
        raise

def main():
    if not Path(GPT_PATH).exists():
        print(f"Error: GPT executable not found at {GPT_PATH}")
        sys.exit(1)
    
    if not Path(GRAPH_PATH).exists():
        print(f"Error: Processing graph not found at {GRAPH_PATH}")
        sys.exit(1)
    
    if not INPUT_DIR.exists():
        print(f"Error: Input directory not found at {INPUT_DIR}")
        sys.exit(1)
    
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    print(f"Searching for SAR files in: {INPUT_DIR}")
    sar_files = find_sar_files(INPUT_DIR)
    
    if not sar_files:
        print("No Sentinel-1 .zip files found in input directory")
        sys.exit(0)
    
    print(f"Found {len(sar_files)} SAR file(s)")
    
    processed = 0
    skipped = 0
    failed = 0
    
    print(f"\n{'='*70}")
    print(f"Starting preprocessing...")
    print(f"{'='*70}")
    
    for i, input_file in enumerate(sar_files, 1):
        print(f"\n[{i}/{len(sar_files)}] {input_file.name}")
        
        output_filename = get_output_filename(input_file)
        output_file = OUTPUT_DIR / output_filename
        
        if is_already_processed(output_file):
            print(f"⊘ Skipping - already processed: {output_filename}")
            skipped += 1
            continue
        
        success = preprocess_sar(input_file, output_file, GRAPH_PATH, GPT_PATH)
        
        if success:
            processed += 1
        else:
            failed += 1
    
    print(f"\n{'='*70}")
    print(f"Preprocessing complete!")
    print(f"{'='*70}")
    print(f"Successfully processed: {processed}")
    print(f"Skipped (already done): {skipped}")
    print(f"Failed: {failed}")
    print(f"Output directory: {OUTPUT_DIR}")
    print(f"{'='*70}")

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nScript terminated by user")
        sys.exit(130)
