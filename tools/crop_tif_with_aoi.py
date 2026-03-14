#!/usr/bin/env python3
"""
Crop TIF images using GeoJSON AOI polygons.
Takes all TIF files from an input directory and crops them using AOI polygons from GeoJSON files.
"""

import argparse
import json
from pathlib import Path
import geopandas as gpd
import rasterio
from rasterio.mask import mask
from rasterio.warp import transform_geom
import numpy as np


def load_geojson_geometries(geojson_path):
    """
    Load geometries from a GeoJSON file.
    
    Args:
        geojson_path (str or Path): Path to GeoJSON file
        
    Returns:
        list: List of geometry dictionaries and the CRS
    """
    gdf = gpd.read_file(geojson_path)
    return gdf.geometry.tolist(), gdf.crs


def crop_tif_with_geojson(tif_path, geometries, geom_crs, output_path):
    """
    Crop a TIF file using geometries from a GeoJSON.
    
    Args:
        tif_path (str or Path): Path to input TIF file
        geometries (list): List of shapely geometries
        geom_crs: CRS of the geometries
        output_path (str or Path): Path for output cropped TIF
        
    Returns:
        bool: True if successful, False otherwise
    """
    try:
        with rasterio.open(tif_path) as src:
            # Transform geometries to match the raster CRS if needed
            if geom_crs != src.crs:
                # Convert geometries to GeoJSON-like dicts for transformation
                geom_dicts = [gpd.GeoSeries([geom], crs=geom_crs).__geo_interface__['features'][0]['geometry'] 
                             for geom in geometries]
                transformed_geoms = [
                    transform_geom(geom_crs, src.crs, geom) 
                    for geom in geom_dicts
                ]
            else:
                # Convert to GeoJSON-like dicts
                transformed_geoms = [gpd.GeoSeries([geom]).__geo_interface__['features'][0]['geometry'] 
                                    for geom in geometries]
            
            # Crop the raster
            out_image, out_transform = mask(src, transformed_geoms, crop=True, all_touched=True)
            
            # Update metadata
            out_meta = src.meta.copy()
            out_meta.update({
                "driver": "GTiff",
                "height": out_image.shape[1],
                "width": out_image.shape[2],
                "transform": out_transform,
                "compress": "lzw"
            })
            
            # Write the cropped raster
            with rasterio.open(output_path, "w", **out_meta) as dest:
                dest.write(out_image)
            
            print(f"  ✓ Cropped: {Path(tif_path).name} -> {Path(output_path).name}")
            print(f"    Original size: {src.height}x{src.width}, Cropped size: {out_image.shape[1]}x{out_image.shape[2]}")
            return True
            
    except Exception as e:
        print(f"  ✗ Error cropping {Path(tif_path).name}: {str(e)}")
        return False


def process_directory(input_dir, aoi_dir, output_dir):
    """
    Process all TIF files in input directory, cropping them with AOI GeoJSONs.
    
    Args:
        input_dir (str or Path): Directory containing input TIF files
        aoi_dir (str or Path): Directory containing AOI GeoJSON files
        output_dir (str or Path): Directory for output cropped TIF files
    """
    input_path = Path(input_dir)
    aoi_path = Path(aoi_dir)
    output_path = Path(output_dir)
    
    # Create output directory if it doesn't exist
    output_path.mkdir(parents=True, exist_ok=True)
    
    # Find all TIF files
    tif_files = sorted(list(input_path.glob("*.tif")) + list(input_path.glob("*.TIF")))
    
    if not tif_files:
        print(f"No TIF files found in {input_dir}")
        return
    
    # Find all GeoJSON files
    geojson_files = sorted(list(aoi_path.glob("*.geojson")) + list(aoi_path.glob("*.json")))
    
    if not geojson_files:
        print(f"No GeoJSON files found in {aoi_dir}")
        return
    
    print(f"Found {len(tif_files)} TIF file(s)")
    print(f"Found {len(geojson_files)} GeoJSON AOI file(s)")
    print(f"Output directory: {output_path}\n")
    
    # Process each combination of TIF and GeoJSON
    total_processed = 0
    total_successful = 0
    
    for tif_file in tif_files:
        print(f"Processing: {tif_file.name}")
        
        for geojson_file in geojson_files:
            # Load geometries from GeoJSON
            geometries, geom_crs = load_geojson_geometries(geojson_file)
            
            # Create output filename
            aoi_name = geojson_file.stem
            output_filename = f"{tif_file.stem}_{aoi_name}_cropped.tif"
            output_file = output_path / output_filename
            
            # Crop the TIF
            print(f"  Using AOI: {geojson_file.name}")
            success = crop_tif_with_geojson(tif_file, geometries, geom_crs, output_file)
            
            total_processed += 1
            if success:
                total_successful += 1
        
        print()  # Blank line between files
    
    print(f"\n{'='*60}")
    print(f"Processing complete!")
    print(f"Total operations: {total_processed}")
    print(f"Successful: {total_successful}")
    print(f"Failed: {total_processed - total_successful}")
    print(f"{'='*60}")


def main():
    """Main function to parse arguments and run the cropping process."""
    parser = argparse.ArgumentParser(
        description="Crop TIF images using GeoJSON AOI polygons",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Example usage:
  python crop_tif_with_aoi.py \\
    --input /path/to/tif/files \\
    --aoi /path/to/geojson/aois \\
    --output /path/to/output

This will process all TIF files in the input directory, cropping them 
using each GeoJSON AOI found in the AOI directory.
        """
    )
    
    parser.add_argument(
        "--input",
        required=True,
        help="Directory containing input TIF files"
    )
    
    parser.add_argument(
        "--aoi",
        required=True,
        help="Directory containing AOI GeoJSON files"
    )
    
    parser.add_argument(
        "--output",
        required=True,
        help="Directory for output cropped TIF files"
    )
    
    args = parser.parse_args()
    
    # Run the processing
    process_directory(args.input, args.aoi, args.output)


if __name__ == "__main__":
    main()
