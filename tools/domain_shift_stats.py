#!/usr/bin/env python3
import os
import glob
import argparse
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns

from scipy import stats
from scipy.spatial.distance import jensenshannon

try:
    import rasterio
    from rasterio.enums import Resampling
except ImportError as e:
    raise SystemExit(
        "Missing dependency: rasterio.\n"
        "Install with:  pip install rasterio\n"
        "Then rerun."
    )

def list_tifs(folder):
    pats = ["*.tif", "*.tiff", "*.TIF", "*.TIFF"]
    files = []
    for p in pats:
        files.extend(glob.glob(os.path.join(folder, p)))
    return sorted(files)

def robust_hist(x, bins=256):
    x = x[np.isfinite(x)]
    if x.size == 0:
        return None, None
    lo, hi = np.quantile(x, [0.001, 0.999])
    if not np.isfinite(lo) or not np.isfinite(hi) or lo == hi:
        lo, hi = np.min(x), np.max(x) if np.max(x) != np.min(x) else (np.min(x), np.min(x) + 1.0)
    hist, edges = np.histogram(x, bins=bins, range=(lo, hi), density=True)
    hist = hist / (hist.sum() + 1e-12)
    return hist, edges

def sample_raster(path, target_size=1024, sample_per_band=200_000, convert_to_db=True):
    """
    Reads a downsampled version for speed, then randomly samples values per band.
    Returns: dict band_index -> 1D np.array of samples
    
    Args:
        path: Path to the raster file
        target_size: Size to downsample to
        sample_per_band: Number of samples per band
        convert_to_db: If True, convert linear values to dB scale
    """
    samples = {}
    with rasterio.open(path) as ds:
        count = ds.count
        out_h = min(target_size, ds.height)
        out_w = min(target_size, ds.width)

        arr = ds.read(
            out_shape=(count, out_h, out_w),
            masked=True,
            resampling=Resampling.average
        )

        for b in range(count):
            band = arr[b]
            vals = band.compressed().astype(np.float32) 
            vals = vals[np.isfinite(vals)]
            
            if convert_to_db:
                # Convert to dB: 10 * log10(linear_value)
                # Add small epsilon to avoid log(0)
                vals = vals[vals > 0]  # Remove zeros
                if vals.size > 0:
                    vals = 10 * np.log10(vals + 1e-10)
            
            if vals.size == 0:
                samples[b + 1] = np.array([], dtype=np.float32)
                continue
            if vals.size > sample_per_band:
                idx = np.random.choice(vals.size, size=sample_per_band, replace=False)
                vals = vals[idx]
            samples[b + 1] = vals
    return samples

def band_stats(x):
    x = x[np.isfinite(x)]
    if x.size == 0:
        return dict(n=0)
    q = np.quantile(x, [0.01, 0.05, 0.25, 0.50, 0.75, 0.95, 0.99])
    return dict(
        n=int(x.size),
        mean=float(np.mean(x)),
        std=float(np.std(x)),
        min=float(np.min(x)),
        max=float(np.max(x)),
        p01=float(q[0]),
        p05=float(q[1]),
        p25=float(q[2]),
        p50=float(q[3]),
        p75=float(q[4]),
        p95=float(q[5]),
        p99=float(q[6]),
        skew=float(stats.skew(x, bias=False)) if x.size > 2 else np.nan,
        kurtosis=float(stats.kurtosis(x, bias=False)) if x.size > 3 else np.nan,
        cv=float(np.std(x) / (np.mean(x) + 1e-12)),
    )

def shift_metrics(xA, xB):
    xA = xA[np.isfinite(xA)]
    xB = xB[np.isfinite(xB)]
    if xA.size == 0 or xB.size == 0:
        return dict()

    ks = stats.ks_2samp(xA, xB, alternative="two-sided", mode="auto")

    w = stats.wasserstein_distance(xA, xB)

    e = stats.energy_distance(xA, xB)

    hA, edgesA = robust_hist(xA, bins=256)
    hB, edgesB = robust_hist(xB, bins=256)
    js = np.nan
    if hA is not None and hB is not None:
        lo = min(edgesA[0], edgesB[0])
        hi = max(edgesA[-1], edgesB[-1])
        hA2, _ = np.histogram(xA, bins=256, range=(lo, hi), density=True)
        hB2, _ = np.histogram(xB, bins=256, range=(lo, hi), density=True)
        hA2 = hA2 / (hA2.sum() + 1e-12)
        hB2 = hB2 / (hB2.sum() + 1e-12)
        js = float(jensenshannon(hA2 + 1e-12, hB2 + 1e-12, base=2.0) ** 2)

    return dict(
        ks_stat=float(ks.statistic),
        ks_pvalue=float(ks.pvalue),
        wasserstein=float(w),
        energy=float(e),
        js_divergence=float(js),
        nA=int(xA.size),
        nB=int(xB.size),
    )

def main():
    parser = argparse.ArgumentParser(description="Compute domain shift statistics between two SAR datasets")
    parser.add_argument("--river-dir", required=True, help="Directory with river domain SAR TIFF files")
    parser.add_argument("--nwt-dir", required=True, help="Directory with NWT domain SAR TIFF files")
    parser.add_argument("--output-dir", required=True, help="Output directory for statistics and plots")
    parser.add_argument("--target-size", type=int, default=1024, help="Downsample size for raster reading (default: 1024)")
    parser.add_argument("--sample-per-band", type=int, default=200000, help="Samples per band (default: 200000)")
    parser.add_argument("--seed", type=int, default=7, help="Random seed (default: 7)")
    args = parser.parse_args()

    RIVER_DIR = args.river_dir
    NWT_DIR = args.nwt_dir
    OUT_DIR = args.output_dir
    TARGET_SIZE = args.target_size
    SAMPLE_PER_BAND = args.sample_per_band
    SEED = args.seed
    
    np.random.seed(SEED)
    os.makedirs(OUT_DIR, exist_ok=True)

    river_files = list_tifs(RIVER_DIR)
    nwt_files = list_tifs(NWT_DIR)

    if len(river_files) == 0:
        raise SystemExit(f"No TIFFs found in river_dir: {RIVER_DIR}")
    if len(nwt_files) == 0:
        raise SystemExit(f"No TIFFs found in nwt_dir: {NWT_DIR}")
    
    print(f"Found {len(river_files)} TIFF(s) in: {RIVER_DIR}")
    print(f"Found {len(nwt_files)} TIFF(s) in: {NWT_DIR}")
    print(f"Output directory: {OUT_DIR}")
    print(f"Converting values to dB scale (10 * log10(linear))\n")

    per_image_rows = []
    pooled = {"river": {}, "nwt": {}}

    def process(files, domain_name):
        for fp in files:
            s = sample_raster(fp, target_size=TARGET_SIZE, sample_per_band=SAMPLE_PER_BAND)
            for band, x in s.items():
                st = band_stats(x)
                row = {"domain": domain_name, "file": os.path.basename(fp), "band": band, **st}
                per_image_rows.append(row)

                pooled.setdefault(domain_name, {})
                pooled[domain_name].setdefault(band, [])
                pooled[domain_name][band].append(x)

    process(river_files, "river")
    process(nwt_files, "nwt")

    per_image = pd.DataFrame(per_image_rows)
    per_image.to_csv(os.path.join(OUT_DIR, "per_image_stats.csv"), index=False)

    metrics_rows = []
    dataset_rows = []
    for band in sorted(set(per_image["band"].unique())):
        xR = np.concatenate(pooled["river"].get(band, [np.array([])]))
        xN = np.concatenate(pooled["nwt"].get(band, [np.array([])]))

        cap = 2_000_000
        if xR.size > cap:
            xR = xR[np.random.choice(xR.size, cap, replace=False)]
        if xN.size > cap:
            xN = xN[np.random.choice(xN.size, cap, replace=False)]

        m = shift_metrics(xR, xN)
        metrics_rows.append({"band": band, **m})

        dataset_rows.append({"domain": "river", "band": band, **band_stats(xR)})
        dataset_rows.append({"domain": "nwt", "band": band, **band_stats(xN)})

    metrics = pd.DataFrame(metrics_rows)
    metrics.to_csv(os.path.join(OUT_DIR, "distribution_shift_metrics.csv"), index=False)

    dataset = pd.DataFrame(dataset_rows)
    dataset.to_csv(os.path.join(OUT_DIR, "dataset_level_stats.csv"), index=False)

    # Generate violin plots for each band
    print("\nGenerating violin plots...")
    bands = sorted(set(per_image["band"].unique()))
    
    # Print min/max analysis for each band
    print("\n" + "="*70)
    print("MIN/MAX ANALYSIS BY BAND")
    print("="*70)
    for band in bands:
        xR = np.concatenate(pooled["river"].get(band, [np.array([])]))
        xN = np.concatenate(pooled["nwt"].get(band, [np.array([])]))
        
        if xR.size > 0 and xN.size > 0:
            print(f"\nBand {band}:")
            print(f"  River - Min: {np.min(xR):.2f} dB, Max: {np.max(xR):.2f} dB, Mean: {np.mean(xR):.2f} dB")
            print(f"  NWT   - Min: {np.min(xN):.2f} dB, Max: {np.max(xN):.2f} dB, Mean: {np.mean(xN):.2f} dB")
            print(f"  Difference (River Mean - NWT Mean): {np.mean(xR) - np.mean(xN):.2f} dB")
    print("="*70 + "\n")
    
    # Create individual plots for each band with log scale
    for band in bands:
        xR = np.concatenate(pooled["river"].get(band, [np.array([])]))
        xN = np.concatenate(pooled["nwt"].get(band, [np.array([])]))
        
        if xR.size == 0 or xN.size == 0:
            continue
        
        # Sample for plotting if too large
        max_plot_samples = 50_000
        if xR.size > max_plot_samples:
            xR = xR[np.random.choice(xR.size, max_plot_samples, replace=False)]
        if xN.size > max_plot_samples:
            xN = xN[np.random.choice(xN.size, max_plot_samples, replace=False)]
        
        # Prepare data for seaborn (already in dB)
        plot_data = pd.DataFrame({
            'value': np.concatenate([xR, xN]),
            'domain': ['River'] * len(xR) + ['NWT'] * len(xN)
        })
        
        # Create two subplots: linear and log scale
        fig, ax = plt.subplots(1, 1, figsize=(10, 6))
        
        # dB scale plot
        sns.violinplot(data=plot_data, x='domain', y='value', palette=['skyblue', 'coral'], ax=ax)
        ax.set_title(f'Band {band}: Distribution Comparison (dB Scale)')
        ax.set_ylabel('Backscatter (dB)')
        ax.set_xlabel('Domain')
        
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, f'violin_band_{band}_dB.png'), dpi=150, bbox_inches='tight')
        plt.close()
    
    # Create combined plot with all bands (dB scale)
    if len(bands) > 0:
        n_bands = len(bands)
        fig, axes = plt.subplots(1, n_bands, figsize=(6 * n_bands, 6), squeeze=False)
        axes = axes.flatten()
        
        for idx, band in enumerate(bands):
            xR = np.concatenate(pooled["river"].get(band, [np.array([])]))
            xN = np.concatenate(pooled["nwt"].get(band, [np.array([])]))
            
            if xR.size == 0 or xN.size == 0:
                continue
            
            # Sample for plotting
            max_plot_samples = 50_000
            if xR.size > max_plot_samples:
                xR = xR[np.random.choice(xR.size, max_plot_samples, replace=False)]
            if xN.size > max_plot_samples:
                xN = xN[np.random.choice(xN.size, max_plot_samples, replace=False)]
            
            plot_data = pd.DataFrame({
                'value': np.concatenate([xR, xN]),
                'domain': ['River'] * len(xR) + ['NWT'] * len(xN)
            })
            
            sns.violinplot(data=plot_data, x='domain', y='value', palette=['skyblue', 'coral'], ax=axes[idx])
            axes[idx].set_title(f'Band {band}')
            axes[idx].set_ylabel('Backscatter (dB)')
            axes[idx].set_xlabel('Domain')
        
        plt.tight_layout()
        plt.savefig(os.path.join(OUT_DIR, 'violin_all_bands_dB.png'), dpi=150, bbox_inches='tight')
        plt.close()

    print("\nWrote:")
    print(" - per_image_stats.csv (in dB scale)")
    print(" - dataset_level_stats.csv (in dB scale)")
    print(" - distribution_shift_metrics.csv (in dB scale)")
    print(" - violin_band_*_dB.png (individual plots)")
    print(" - violin_all_bands_dB.png (combined plot)")
    print("\nInterpretation tips:")
    print(" - All values are in dB scale: 10 * log10(linear_backscatter)")
    print(" - Typical SAR backscatter ranges from -30 dB to +10 dB")
    print(" - Higher dB values = stronger radar return (brighter)")
    print(" - Larger Wasserstein / Energy / JS => bigger domain shift.")
    print(" - KS p-value near 0 => distributions are statistically different (often expected with large N).")
    print(" - Focus on effect sizes: Wasserstein, JS, and how quantiles shift (p05/p50/p95).")

if __name__ == "__main__":
    main()