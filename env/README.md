# Environment Setup

This directory contains environment configuration files for different tasks in the project.

## Available Environments

### 1. TIFF Processing (`tiff_processing`)

For working with geospatial raster data, TIFF files, and GeoJSON.

**When to use:** Processing existing raster data, creating masks, cropping, analyzing pixels

**Using Conda:**
```bash
# Create the environment
conda env create -f env/tiff_processing.yml

# Activate the environment
conda activate tiff_processing

# Update the environment (if yml file changes)
conda env update -f env/tiff_processing.yml --prune
```

**Using pip (in a virtual environment):**
```bash
# Create a virtual environment
python -m venv venv_tiff

# Activate the environment
source venv_tiff/bin/activate  # Linux/Mac
# or
venv_tiff\Scripts\activate  # Windows

# Install requirements
pip install -r env/tiff_processing_requirements.txt
```

**Packages included:**
- `numpy` - Array operations
- `gdal` - Geospatial data processing
- `rasterio` - Raster I/O
- `geopandas` - Vector data processing
- `fiona`, `shapely`, `pyproj` - Geospatial utilities
- `matplotlib` - Visualization
- `pillow`, `scikit-image`, `opencv-python` - Image processing

---

### 2. SAR Download (`sar_download`)

For downloading Sentinel-1 SAR imagery from Copernicus Hub.

**When to use:** Downloading SAR data, querying Copernicus API, managing satellite imagery downloads

**Using Conda:**
```bash
# Create the environment
conda env create -f env/sar_download.yml

# Activate the environment
conda activate sar_download

# Update the environment (if yml file changes)
conda env update -f env/sar_download.yml --prune
```
**For TIFF processing:**
```bash
conda activate tiff_processing
python tools/crop_landcover.py
python tools/create_land_mask.py
```

**For downloading SAR data:**
```bash
conda activate sar_download
python tools/download_saroad

# Activate the environment
source venv_sar_download/bin/activate  # Linux/Mac

# Install requirements
pip install -r env/sar_download_requirements.txt
```

**Packages included:**
- `sentinelsat` - Download Sentinel satellite data
- `geopandas` - Vector data handling for AOI
- `gdal`, `fiona`, `shapely`, `pyproj` - Geospatial utilities
- `requests`, `tqdm` - HTTP requests and progress bars

## Managing Environments

**List all conda environments:**
```bash
conda env list
```

**Remove an environment:**
```bash
conda env remove -n tiff_processing
```

**Export current environment:**
```bash
conda env export > env/my_environment.yml
```

## Quick Start

After activating the environment, you can run the scripts:
```bash
conda activate tiff_processing
python tools/crop_landcover.py
python tools/create_land_mask.py
```
