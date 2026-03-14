# River Ice SAR Processing Pipeline

Tools for building a paired SAR + optical dataset for river ice analysis. The pipeline covers: **downloading → preprocessing → masking → matching with optical imagery**.

---

## Quick Start

```
Step 1: Download S1 SAR & S2 optical imagery
Step 2: Preprocess SAR (SNAP GPT: calibration, terrain correction)
Step 3: Clean & mask SAR (remove artifacts, apply water mask)
Step 4: Match SAR with optical imagery (temporal + spatial overlap)
```

---

## Requirements

```bash
# SAR download
pip install -r ../env/sar_download_requirements.txt
# or
conda env create -f ../env/sar_download.yml

# Raster processing (preprocessing, masking, overlap checking)
pip install -r ../env/tiff_processing_requirements.txt
# or
conda env create -f ../env/tiff_processing.yml
```

**External dependency:** ESA SNAP with `gpt` binary (required for SAR preprocessing). Download from https://step.esa.int/main/download/snap-download/.

**NASA Earthdata token** (required for SAR download): sign up free at https://urs.earthdata.nasa.gov/, then:
```bash
export EARTHDATA_TOKEN="your_token_here"
```

---

## Pipeline

### Step 1 — Download

#### `download_sar.py` — Download Sentinel-1 SAR from ASF

Downloads Sentinel-1 GRD products from the [Alaska Satellite Facility](https://asf.alaska.edu/). Takes one or more KML files defining areas of interest.

```bash
python download_sar.py \
  --kml aoi1.kml aoi2.kml \
  --output-dir ./data/sar_raw \
  --start-date 2025-11-01 \
  --end-date 2026-02-28
```

Downloads IW (Interferometric Wide swath) GRD_HD products, organized per KML into subdirectories.

---

#### `download_sar_stlawrence.py` — Download S1 SAR for St. Lawrence River

Same as above but configured for the St. Lawrence region. Accepts a bounding box instead of KML files.

```bash
python download_sar_stlawrence.py \
  --output-dir ./data/stlawrence_sar_raw \
  --start-date 2026-01-01 \
  --end-date 2026-03-31 \
  --bbox -74.8 44.8 -73.4 45.7
```

Prompts for confirmation before downloading.

---

#### `download_sentinel2.py` — Download Sentinel-2 optical from Microsoft Planetary Computer

Downloads Sentinel-2 L2A optical imagery. No authentication needed — uses the [Microsoft Planetary Computer](https://planetarycomputer.microsoft.com/) STAC API.

```bash
python download_sentinel2.py \
  --kml aoi1.kml aoi2.kml \
  --output-dir ./data/s2_raw \
  --start-date 2025-11-01 \
  --end-date 2026-02-28 \
  --max-cloud-cover 50
```

**Output per scene** (in `<output-dir>/<kml_stem>/<scene_id>/`):
- `rgb.tif` — 8-bit RGB composite (bands B04/B03/B02 at 10 m, clipped at 6000 reflectance for snow/ice contrast)
- `scl.tif` — Scene Classification Layer at 20 m
- `metadata.json` — full STAC item metadata (used for spatial overlap checking in Step 4)

---

### Step 2 — Preprocess SAR

#### `preprocess_nwt_sar.py` — SNAP GPT terrain correction

Runs ESA SNAP GPT on raw Sentinel-1 `.zip` files. Applies:
1. Subset to AOI
2. Orbit file correction
3. Thermal noise removal
4. Radiometric calibration
5. Range Doppler terrain correction

```bash
# Edit paths at top of script, then run:
python preprocess_nwt_sar.py
```

Configure at the top of the script:
| Variable | Description |
|----------|-------------|
| `GPT_PATH` | Path to SNAP `gpt` binary |
| `GRAPH_PATH` | Path to `proc-s1-grd.xml` processing graph |
| `INPUT_DIR` | Directory with raw `.zip` files |
| `OUTPUT_DIR` | Output directory for `*_TC.tif` files |

Skips files that already have a corresponding output.

---

#### `process_sar_pipeline.py` — Full pipeline in one script

Chains preprocessing → cleaning → water masking in a single run. Handles skip logic for already-processed stages.

```bash
# Edit paths and folder config at top of main(), then run:
python process_sar_pipeline.py
```

Configure at the top of `main()`:
| Variable | Description |
|----------|-------------|
| `GPT_PATH` | Path to SNAP `gpt` binary |
| `GRAPH_PATH` | Path to SNAP processing graph |
| `DEFAULT_MASK_PATH` | Path to binary water mask |
| `BASE_DIR` | Root directory of raw SAR `.zip` files |
| `PARENT_FOLDERS` | Subfolders to search within `BASE_DIR` |
| `FOLDER_PATTERNS` | Optional date substrings to filter files (e.g. `["202601"]`) |
| `OUTPUT_DIR` | Final masked output directory |
| `TEMP_DIR` | Intermediate files directory |

---

### Step 3 — Clean & Mask

#### `clean_sar.py` — Remove zero-value artifacts

Sets pixels where all bands equal zero to `nodata`. Processes in patches (default 1024×1024) for memory efficiency.

```bash
python clean_sar.py --input input.tif --output output_cleaned.tif [--patch-size 1024]
```

#### `batch_clean_sar.py` — Batch version of `clean_sar.py`

```bash
python batch_clean_sar.py --input-dir ./sar_processed --output-dir ./sar_cleaned
```

---

#### `create_land_mask.py` — Create binary water mask from land cover

Converts a land cover classification raster to a binary mask: target class (default: 18 = land) → `1`, everything else → `0`. Uses block processing for large files.

```bash
python create_land_mask.py \
  --input  landcover-2020-classification-cropped.tif \
  --output water_mask.tif \
  --land-class 18
```

---

#### `crop_landcover.py` — Crop land cover raster to study region

Crops a land cover TIF using a GeoJSON boundary cutline via `gdalwarp`.

```bash
python crop_landcover.py \
  --input    landcover.tif \
  --boundary boundary.geojson \
  --output   landcover_cropped.tif
```

---

#### `apply_water_mask.py` — Apply water mask to SAR imagery

Keeps water pixels (`mask = 1`), sets land and nodata pixels to `nodata`. Auto-reprojects mask to match image CRS/resolution.

```bash
python apply_water_mask.py \
  --image  input_sar.tif \
  --mask   water_mask.tif \
  --output output_masked.tif \
  [--patch-size 1024]
```

#### `batch_mask_sar.py` — Batch version of `apply_water_mask.py`

```bash
python batch_mask_sar.py \
  --input-dir  ./sar_cleaned \
  --output-dir ./sar_masked \
  --mask       water_mask.tif
```

---

#### `crop_tif_with_aoi.py` — Crop rasters to AOI polygons

Crops TIF files to one or more GeoJSON AOI polygons. Auto-reprojects geometries to match raster CRS.

```bash
python crop_tif_with_aoi.py \
  --input  ./sar_masked \
  --aoi    ./aoi_geojsons \
  --output ./sar_cropped
```

Output: `<stem>_<aoi_name>_cropped.tif` for each TIF × AOI combination.

---

#### `crop_to_match.py` — Crop raster to match another raster's extent

```bash
python crop_to_match.py source.tif reference.tif [-o output.tif]
```

---

#### `resample.py` — Resample raster to 10 m resolution

```bash
python resample.py --input mask.tif [--output mask_10m.tif]
```

---

### Step 4 — Match SAR with Optical Imagery

#### `extract_dates.py` — Extract acquisition dates from filenames

Parses imagery filenames to extract acquisition dates and saves them to JSON.

Supported formats:
- Optical: `YYYY-MM-DD-*.tif`
- SAR: `*_*_*_*_YYYYMMDDTHHMMSS_*.tif`

```bash
python extract_dates.py --input ./data/optical_img --output optical_dates.json
python extract_dates.py --input ./data/sar_preprocessed --output sar_dates.json
```

---

#### `analyze_common_dates.py` — Find optical dates with SAR within ±1 day

```bash
python analyze_common_dates.py \
  --optical-json optical_dates.json \
  --sar-json     sar_dates.json \
  --output       common_dates.json
```

Output: `common_dates.json` listing optical acquisition dates that have at least one SAR image within 24 hours.

---

#### `match_temporal_overlap.py` — Full SAR–optical overlap check (temporal + spatial)

The main overlap tool. Scans SAR `.zip` files and Sentinel-2 scenes, finds pairs within a configurable time window, and checks spatial intersection using SAR `manifest.safe` footprint and Sentinel-2 `metadata.json` bbox. Ranks results: spatial+temporal overlap first.

```bash
python match_temporal_overlap.py \
  --sar-dir     ./data/sar_raw \
  --optical-dir ./data/s2_raw \
  --output      temporal_overlaps.txt \
  --max-days    2
```

**Console summary:**
```
Total SAR files:        N
Total Optical files:    N
Temporal overlaps:      N
Spatial overlaps:       N

By time difference:
  Same day (0 days):    N
  1 day apart:          N
  2 days apart:         N

Both temporal AND spatial overlap: N
```

---

## Analysis Utilities

| Script | Description |
|--------|-------------|
| `analyze_tif.py` | Report on TIF dataset: file count, date range, temporal distribution, raster properties |
| `analyze_pixels.py` | Mask invalid low-value pixels (`< 1e-4` across all bands) in SAR data |
| `check_data_normalization.py` | Diagnose normalization consistency between two SAR domains |
| `domain_shift_stats.py` | Compute distribution shift metrics (KS, Wasserstein, Jensen-Shannon) between two SAR datasets with violin plots |

```bash
python analyze_tif.py --input ./sar_processed --output analysis_results.txt

python analyze_pixels.py --input ./sar_processed --output ./sar_cleaned

python check_data_normalization.py --river-dir ./river_images --nwt-dir ./nwt_images

python domain_shift_stats.py \
  --river-dir  ./river_images \
  --nwt-dir    ./nwt_images \
  --output-dir ./domain_shift_results
```

---

## Complete Workflow

```
1. DOWNLOAD
   download_sar.py              → raw S1 .zip files
   download_sentinel2.py        → S2 rgb.tif + metadata.json

2. PREPROCESS SAR
   preprocess_nwt_sar.py        → terrain-corrected *_TC.tif (via SNAP GPT)

3. CLEAN & MASK
   clean_sar.py                 → remove zero-value artifacts → *_TC_cleaned.tif
   crop_landcover.py            → crop land cover to study region
   create_land_mask.py          → build binary water mask
   apply_water_mask.py          → mask out land pixels → *_TC_masked.tif
   crop_tif_with_aoi.py         → (optional) crop to study area polygon

4. MATCH WITH OPTICAL
   extract_dates.py             → optical_dates.json, sar_dates.json
   analyze_common_dates.py      → common_dates.json (dates with SAR within ±1 day)
   match_temporal_overlap.py    → temporal_overlaps.txt (ranked spatial+temporal pairs)
```
