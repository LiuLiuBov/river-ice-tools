#!/usr/bin/env python3
"""
Create a binary land mask from land cover classification
Convert class 18 to 1, everything else to 0
Memory-efficient version that processes raster in blocks
"""

import numpy as np
from osgeo import gdal
from pathlib import Path
import sys

def create_land_mask(input_tif, output_tif, target_value=18, block_size=1024):
    """
    Create a binary mask from a classification raster using block processing
    
    Args:
        input_tif: Path to input classified TIF file
        output_tif: Path to output binary mask TIF file
        target_value: Classification value to convert to 1 (default: 18)
        block_size: Number of rows to process at once (default: 1024)
    """ 
    
    if not Path(input_tif).exists():
        print(f"Error: Input TIF file not found: {input_tif}")
        sys.exit(1)
    
    print(f"Creating land mask from {Path(input_tif).name}...")
    print(f"Converting class {target_value} to 1, all others to 0")
    print(f"Output: {output_tif}")
    
    try:
        
        src_ds = gdal.Open(input_tif, gdal.GA_ReadOnly)
        if src_ds is None:
            print(f"Error: Could not open {input_tif}")
            sys.exit(1)
        
        
        print(f"\nReading raster metadata...")
        band = src_ds.GetRasterBand(1)
        xsize = src_ds.RasterXSize
        ysize = src_ds.RasterYSize
        geotransform = src_ds.GetGeoTransform()
        nodata_value = band.GetNoDataValue()
        
        print(f"  Size: {xsize} x {ysize} pixels")
        print(f"  Total pixels: {xsize * ysize:,}")
        print(f"  NoData value: {nodata_value}")
        print(f"  CRS: {src_ds.GetProjection()[:100]}...")
        
        
        print(f"\nCreating output raster...")
        driver = gdal.GetDriverByName('GTiff')
        out_ds = driver.Create(
            output_tif,
            xsize,
            ysize,
            1,
            gdal.GDT_Byte,
            options=['COMPRESS=LZW', 'TILED=YES']
        )
        
        out_ds.SetGeoTransform(geotransform)
        out_ds.SetProjection(src_ds.GetProjection())
        out_band = out_ds.GetRasterBand(1)
        
        # Set nodata value for output (use 255 for byte data)
        out_nodata = 255
        out_band.SetNoDataValue(out_nodata)
        
        mask_ones_total = 0
        total_pixels = 0
        null_pixels = 0
        
        print(f"\nProcessing raster in {block_size}-row blocks to save memory...")
        
        for y_offset in range(0, ysize, block_size):
            
            rows = min(block_size, ysize - y_offset)
            
            data = band.ReadAsArray(0, y_offset, xsize, rows)
            
            # Create binary mask, preserving null values
            mask = np.zeros(data.shape, dtype=np.uint8)
            
            # Set valid pixels: 1 for target value, 0 for others
            if nodata_value is not None:
                valid_mask = data != nodata_value
                mask[valid_mask] = np.where(data[valid_mask] == target_value, 1, 0)
                # Set null pixels to output nodata value
                mask[~valid_mask] = out_nodata
                null_pixels += np.sum(~valid_mask)
            else:
                mask = np.where(data == target_value, 1, 0).astype(np.uint8)
            
            out_band.WriteArray(mask, 0, y_offset)
            
            mask_ones_total += np.sum(mask == 1)
            total_pixels += mask.size
            
            progress = ((y_offset + rows) / ysize) * 100
            print(f"  Progress: {progress:.1f}% ({y_offset + rows}/{ysize} rows)", end='\r')
        
        print()  # New line after progress
        
        out_band.FlushCache()
        out_band = None
        out_ds = None
        src_ds = None
        
        mask_zeros_total = total_pixels - mask_ones_total - null_pixels
        print(f"\nMask statistics:")
        print(f"  Mask 1s (land): {mask_ones_total:,} pixels ({(mask_ones_total/total_pixels)*100:.2f}%)")
        print(f"  Mask 0s (other): {mask_zeros_total:,} pixels ({(mask_zeros_total/total_pixels)*100:.2f}%)")
        if null_pixels > 0:
            print(f"  Null/NoData: {null_pixels:,} pixels ({(null_pixels/total_pixels)*100:.2f}%)")
        
        print(f"\nSuccess! Land mask created:")
        print(f"  {output_tif}")
        
    except Exception as e:
        print(f"\nError processing raster:")
        print(f"  {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    base_dir = Path(__file__).parent.parent
    data_dir = base_dir / "data" / "useful"
    
    input_tif = data_dir / "landcover-2020-classification-cropped.tif"
    output_tif = data_dir / "land_mask.tif"
    
    create_land_mask(str(input_tif), str(output_tif), target_value=18, block_size=1024)
