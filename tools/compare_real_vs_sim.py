#!/usr/bin/env python3
"""Quantitative comparison of real vs simulated flotation froth images."""

import os
import sys
import glob
import traceback

import cv2
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as sp_stats
from skimage.feature import local_binary_pattern

# ── paths ──────────────────────────────────────────────────────────────────
REAL_DIR = "/media/isalgado/DataLinux/code/froth-simulation/example_real_froth"
SIM_DIR  = "/media/isalgado/DataLinux/code/froth-simulation/dataset/images_png"
OUT_DIR  = "/media/isalgado/DataLinux/code/froth-simulation/dataset/analysis"
os.makedirs(OUT_DIR, exist_ok=True)

# ── load helpers ───────────────────────────────────────────────────────────
def load_grayscale(path):
    img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None
    if img.ndim == 3:
        if img.shape[2] == 4:
            img = img[:, :, :3]  # drop alpha
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    return img

def load_images(directory, pattern="*.png", limit=None):
    paths = sorted(glob.glob(os.path.join(directory, pattern)))
    if limit:
        paths = paths[:limit]
    grays = []
    for p in paths:
        g = load_grayscale(p)
        if g is not None:
            grays.append(g)
    return grays

print("Loading images...")
real_imgs = load_images(REAL_DIR)
sim_imgs  = load_images(SIM_DIR, limit=10)
print(f"  Real: {len(real_imgs)} images, example shape {real_imgs[0].shape}")
print(f"  Sim:  {len(sim_imgs)} images, example shape {sim_imgs[0].shape}")

# color scheme
C_REAL = "#1f77b4"  # blue
C_SIM  = "#ff7f0e"  # orange

summary = {}  # metric_name -> (real_value, sim_value)

# ═══════════════════════════════════════════════════════════════════════════
# 1. Grayscale histogram comparison
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 1. Grayscale Histogram Comparison ===")
try:
    bins = np.arange(257)
    centers = (bins[:-1] + bins[1:]) / 2.0

    def hist_stats(images):
        hists = []
        means, medians, stds, skews = [], [], [], []
        for g in images:
            h, _ = np.histogram(g, bins=bins, density=True)
            hists.append(h)
            flat = g.ravel().astype(np.float64)
            means.append(np.mean(flat))
            medians.append(np.median(flat))
            stds.append(np.std(flat))
            skews.append(sp_stats.skew(flat))
        hists = np.array(hists)
        return hists, np.array(means), np.array(medians), np.array(stds), np.array(skews)

    rh, rm, rmed, rs, rsk = hist_stats(real_imgs)
    sh, sm, smed, ss, ssk = hist_stats(sim_imgs)

    fig, ax = plt.subplots(figsize=(10, 6))
    rh_mean, rh_std = rh.mean(0), rh.std(0)
    sh_mean, sh_std = sh.mean(0), sh.std(0)
    ax.plot(centers, rh_mean, color=C_REAL, label="Real (mean)")
    ax.fill_between(centers, rh_mean - rh_std, rh_mean + rh_std, color=C_REAL, alpha=0.2, label="Real ±1σ")
    ax.plot(centers, sh_mean, color=C_SIM, label="Sim (mean)")
    ax.fill_between(centers, sh_mean - sh_std, sh_mean + sh_std, color=C_SIM, alpha=0.2, label="Sim ±1σ")
    ax.set_xlabel("Pixel intensity")
    ax.set_ylabel("Normalized density")
    ax.set_title("Grayscale Histogram: Real vs Simulated")
    ax.legend()
    ax.set_xlim(0, 255)

    # annotation box
    txt = (f"Real  — μ={rm.mean():.1f}  med={rmed.mean():.1f}  σ={rs.mean():.1f}  skew={rsk.mean():.2f}\n"
           f"Sim   — μ={sm.mean():.1f}  med={smed.mean():.1f}  σ={ss.mean():.1f}  skew={ssk.mean():.2f}")
    ax.text(0.98, 0.95, txt, transform=ax.transAxes, fontsize=9, va="top", ha="right",
            bbox=dict(boxstyle="round", fc="white", alpha=0.8), family="monospace")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "histogram_comparison.png"), dpi=150)
    plt.close(fig)

    print(f"  Real — mean={rm.mean():.2f}±{rm.std():.2f}  median={rmed.mean():.2f}  std={rs.mean():.2f}  skew={rsk.mean():.3f}")
    print(f"  Sim  — mean={sm.mean():.2f}±{sm.std():.2f}  median={smed.mean():.2f}  std={ss.mean():.2f}  skew={ssk.mean():.3f}")
    summary["Intensity mean"] = (f"{rm.mean():.2f}±{rm.std():.2f}", f"{sm.mean():.2f}±{sm.std():.2f}")
    summary["Intensity median"] = (f"{rmed.mean():.2f}", f"{smed.mean():.2f}")
    summary["Intensity std"] = (f"{rs.mean():.2f}", f"{ss.mean():.2f}")
    summary["Intensity skewness"] = (f"{rsk.mean():.3f}", f"{ssk.mean():.3f}")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 2. Canny edge analysis
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 2. Canny Edge Analysis ===")
try:
    CANNY_LO, CANNY_HI = 50, 150

    def edge_density(img):
        edges = cv2.Canny(img, CANNY_LO, CANNY_HI)
        return edges, np.count_nonzero(edges) / edges.size * 100.0

    real_densities, sim_densities = [], []
    real_edge_sample, sim_edge_sample = None, None
    real_gray_sample, sim_gray_sample = None, None

    for i, g in enumerate(real_imgs):
        e, d = edge_density(g)
        real_densities.append(d)
        if i == 0:
            real_edge_sample = e
            real_gray_sample = g
    for i, g in enumerate(sim_imgs):
        e, d = edge_density(g)
        sim_densities.append(d)
        if i == 0:
            sim_edge_sample = e
            sim_gray_sample = g

    real_densities = np.array(real_densities)
    sim_densities = np.array(sim_densities)

    fig, axes = plt.subplots(2, 2, figsize=(12, 10))

    # top-left: real sample
    axes[0, 0].imshow(real_gray_sample, cmap="gray")
    axes[0, 0].set_title("Real — Grayscale sample")
    axes[0, 0].axis("off")
    # top-right: real edges
    axes[0, 1].imshow(real_edge_sample, cmap="gray")
    axes[0, 1].set_title(f"Real — Canny ({CANNY_LO}/{CANNY_HI})")
    axes[0, 1].axis("off")

    # bottom-left: sim sample
    axes[1, 0].imshow(sim_gray_sample, cmap="gray")
    axes[1, 0].set_title("Sim — Grayscale sample")
    axes[1, 0].axis("off")
    # bottom-right: density distributions
    ax = axes[1, 1]
    ax.hist(real_densities, bins=20, alpha=0.6, color=C_REAL, label=f"Real (μ={real_densities.mean():.2f}%)", density=True)
    ax.hist(sim_densities, bins=10, alpha=0.6, color=C_SIM, label=f"Sim (μ={sim_densities.mean():.2f}%)", density=True)
    ax.set_xlabel("Edge density (%)")
    ax.set_ylabel("Density")
    ax.set_title("Edge Density Distribution")
    ax.legend()

    fig.suptitle("Canny Edge Comparison", fontsize=14, y=1.01)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "canny_comparison.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)

    print(f"  Real — edge density: {real_densities.mean():.2f}% ± {real_densities.std():.2f}%")
    print(f"  Sim  — edge density: {sim_densities.mean():.2f}% ± {sim_densities.std():.2f}%")
    summary["Edge density (%)"] = (f"{real_densities.mean():.2f}±{real_densities.std():.2f}",
                                    f"{sim_densities.mean():.2f}±{sim_densities.std():.2f}")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 3. Texture analysis — LBP
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 3. LBP Texture Analysis ===")
try:
    LBP_P, LBP_R = 8, 1  # 8 neighbors, radius 1
    N_BINS_LBP = LBP_P + 2  # uniform LBP has P+2 bins

    def lbp_histogram(img):
        # resize to common size for fair comparison
        resized = cv2.resize(img, (320, 240))
        lbp = local_binary_pattern(resized, LBP_P, LBP_R, method="uniform")
        h, _ = np.histogram(lbp.ravel(), bins=np.arange(N_BINS_LBP + 1), density=True)
        return h

    real_lbp = np.array([lbp_histogram(g) for g in real_imgs])
    sim_lbp  = np.array([lbp_histogram(g) for g in sim_imgs])

    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(N_BINS_LBP)
    width = 0.35
    rl_mean, rl_std = real_lbp.mean(0), real_lbp.std(0)
    sl_mean, sl_std = sim_lbp.mean(0), sim_lbp.std(0)
    ax.bar(x - width/2, rl_mean, width, yerr=rl_std, color=C_REAL, alpha=0.7, label="Real", capsize=3)
    ax.bar(x + width/2, sl_mean, width, yerr=sl_std, color=C_SIM, alpha=0.7, label="Sim", capsize=3)
    ax.set_xlabel("LBP uniform bin")
    ax.set_ylabel("Normalized frequency")
    ax.set_title(f"Local Binary Pattern (P={LBP_P}, R={LBP_R}) — Texture Comparison")
    ax.legend()
    ax.set_xticks(x)

    # chi-squared distance between mean histograms
    chi2 = 0.5 * np.sum((rl_mean - sl_mean)**2 / (rl_mean + sl_mean + 1e-10))
    ax.text(0.98, 0.95, f"χ² distance = {chi2:.4f}", transform=ax.transAxes, fontsize=10,
            va="top", ha="right", bbox=dict(boxstyle="round", fc="white", alpha=0.8))

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "lbp_comparison.png"), dpi=150)
    plt.close(fig)

    print(f"  LBP χ² distance (real vs sim): {chi2:.4f}")
    print(f"  Real LBP mean: {rl_mean}")
    print(f"  Sim  LBP mean: {sl_mean}")
    summary["LBP χ² distance"] = (f"{chi2:.4f}", "—")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 4. FFT / frequency domain
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 4. FFT Frequency Domain Analysis ===")
try:
    def radial_profile(img, target_size=256):
        """Compute radially-averaged power spectrum."""
        resized = cv2.resize(img, (target_size, target_size))
        f = np.fft.fft2(resized.astype(np.float64))
        f_shift = np.fft.fftshift(f)
        psd = np.abs(f_shift) ** 2

        cy, cx = target_size // 2, target_size // 2
        Y, X = np.ogrid[:target_size, :target_size]
        r = np.sqrt((X - cx)**2 + (Y - cy)**2).astype(int)
        max_r = min(cx, cy)
        radial_mean = np.zeros(max_r)
        for ri in range(max_r):
            mask = r == ri
            if mask.any():
                radial_mean[ri] = psd[mask].mean()
        return radial_mean

    real_psd = np.array([radial_profile(g) for g in real_imgs])
    sim_psd  = np.array([radial_profile(g) for g in sim_imgs])

    freqs = np.arange(real_psd.shape[1])

    fig, ax = plt.subplots(figsize=(10, 6))
    rp_mean, rp_std = real_psd.mean(0), real_psd.std(0)
    sp_mean, sp_std = sim_psd.mean(0), sim_psd.std(0)
    # plot on log scale (skip DC component at index 0)
    ax.semilogy(freqs[1:], rp_mean[1:], color=C_REAL, label="Real (mean)")
    ax.fill_between(freqs[1:], np.maximum(rp_mean[1:] - rp_std[1:], 1),
                     rp_mean[1:] + rp_std[1:], color=C_REAL, alpha=0.2)
    ax.semilogy(freqs[1:], sp_mean[1:], color=C_SIM, label="Sim (mean)")
    ax.fill_between(freqs[1:], np.maximum(sp_mean[1:] - sp_std[1:], 1),
                     sp_mean[1:] + sp_std[1:], color=C_SIM, alpha=0.2)
    ax.set_xlabel("Spatial frequency (cycles / image)")
    ax.set_ylabel("Power spectral density (log)")
    ax.set_title("Radially-Averaged Power Spectrum: Real vs Simulated")
    ax.legend()
    ax.set_xlim(1, freqs[-1])

    # compute ratio of low-freq to high-freq energy
    mid = len(freqs) // 4
    for label, psd_arr in [("Real", real_psd), ("Sim", sim_psd)]:
        low = psd_arr[:, 1:mid].sum(1)
        high = psd_arr[:, mid:].sum(1)
        ratio = (low / (high + 1e-10))
        print(f"  {label} — low/high freq ratio: {ratio.mean():.1f} ± {ratio.std():.1f}")

    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "fft_comparison.png"), dpi=150)
    plt.close(fig)

    real_ratio = (real_psd[:, 1:mid].sum(1) / (real_psd[:, mid:].sum(1) + 1e-10))
    sim_ratio  = (sim_psd[:, 1:mid].sum(1) / (sim_psd[:, mid:].sum(1) + 1e-10))
    summary["FFT low/high ratio"] = (f"{real_ratio.mean():.1f}±{real_ratio.std():.1f}",
                                      f"{sim_ratio.mean():.1f}±{sim_ratio.std():.1f}")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 5. Bubble size distribution (contour analysis)
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 5. Bubble Size Distribution (Contour Analysis) ===")
try:
    def detect_bubble_sizes(img):
        """Return list of equivalent diameters (in pixels) of detected bubbles."""
        # adaptive threshold to segment bright bubble domes from dark borders
        blur = cv2.GaussianBlur(img, (5, 5), 0)
        thresh = cv2.adaptiveThreshold(blur, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
                                        cv2.THRESH_BINARY, 31, -5)
        # morphological cleanup
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, kernel, iterations=1)
        thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel, iterations=1)

        contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        diameters = []
        min_area = 20  # minimum contour area (pixels)
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > min_area:
                eq_diam = np.sqrt(4 * area / np.pi)
                diameters.append(eq_diam)
        return diameters

    # Normalize sizes: compute as fraction of image width for fair comparison
    real_sizes_norm, sim_sizes_norm = [], []
    real_counts, sim_counts = [], []

    for g in real_imgs:
        sizes = detect_bubble_sizes(g)
        w = g.shape[1]
        real_sizes_norm.extend([s / w for s in sizes])
        real_counts.append(len(sizes))

    for g in sim_imgs:
        sizes = detect_bubble_sizes(g)
        w = g.shape[1]
        sim_sizes_norm.extend([s / w for s in sizes])
        sim_counts.append(len(sizes))

    real_sizes_norm = np.array(real_sizes_norm)
    sim_sizes_norm = np.array(sim_sizes_norm)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # size distribution
    ax = axes[0]
    max_val = max(np.percentile(real_sizes_norm, 99) if len(real_sizes_norm) else 0.5,
                  np.percentile(sim_sizes_norm, 99) if len(sim_sizes_norm) else 0.5)
    hist_bins = np.linspace(0, max_val, 50)
    ax.hist(real_sizes_norm, bins=hist_bins, alpha=0.6, color=C_REAL, density=True,
            label=f"Real (n={len(real_sizes_norm)}, μ={real_sizes_norm.mean():.4f})")
    ax.hist(sim_sizes_norm, bins=hist_bins, alpha=0.6, color=C_SIM, density=True,
            label=f"Sim (n={len(sim_sizes_norm)}, μ={sim_sizes_norm.mean():.4f})")
    ax.set_xlabel("Bubble equiv. diameter (fraction of image width)")
    ax.set_ylabel("Density")
    ax.set_title("Bubble Size Distribution")
    ax.legend()

    # count per image
    ax = axes[1]
    ax.bar(["Real", "Sim"],
           [np.mean(real_counts), np.mean(sim_counts)],
           yerr=[np.std(real_counts), np.std(sim_counts)],
           color=[C_REAL, C_SIM], alpha=0.7, capsize=5)
    ax.set_ylabel("Bubbles detected per image")
    ax.set_title("Bubble Count per Image")

    fig.suptitle("Bubble Size Analysis (Contour-Based)", fontsize=14)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "bubble_size_comparison.png"), dpi=150)
    plt.close(fig)

    print(f"  Real — bubbles/image: {np.mean(real_counts):.1f}±{np.std(real_counts):.1f}, "
          f"mean size (norm): {real_sizes_norm.mean():.4f}±{real_sizes_norm.std():.4f}")
    print(f"  Sim  — bubbles/image: {np.mean(sim_counts):.1f}±{np.std(sim_counts):.1f}, "
          f"mean size (norm): {sim_sizes_norm.mean():.4f}±{sim_sizes_norm.std():.4f}")
    summary["Bubbles per image"] = (f"{np.mean(real_counts):.1f}±{np.std(real_counts):.1f}",
                                     f"{np.mean(sim_counts):.1f}±{np.std(sim_counts):.1f}")
    summary["Bubble size (norm)"] = (f"{real_sizes_norm.mean():.4f}±{real_sizes_norm.std():.4f}",
                                      f"{sim_sizes_norm.mean():.4f}±{sim_sizes_norm.std():.4f}")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 6. Contrast and dynamic range
# ═══════════════════════════════════════════════════════════════════════════
print("\n=== 6. Contrast and Dynamic Range ===")
try:
    def contrast_metrics(img, window=32):
        """Compute local contrast (sliding window std) and Michelson contrast."""
        # local contrast: std in sliding windows
        h, w = img.shape
        float_img = img.astype(np.float64)

        # use integral images for fast local std
        mean_filter = cv2.blur(float_img, (window, window))
        sqmean_filter = cv2.blur(float_img**2, (window, window))
        local_std = np.sqrt(np.maximum(sqmean_filter - mean_filter**2, 0))

        # Michelson contrast per window
        local_max = cv2.dilate(img, np.ones((window, window), np.uint8))
        local_min = cv2.erode(img, np.ones((window, window), np.uint8))
        denom = local_max.astype(np.float64) + local_min.astype(np.float64) + 1e-10
        michelson = (local_max.astype(np.float64) - local_min.astype(np.float64)) / denom

        return local_std.mean(), michelson.mean(), float(img.max()) - float(img.min())

    real_lc, real_mc, real_dr = [], [], []
    sim_lc, sim_mc, sim_dr   = [], [], []
    for g in real_imgs:
        lc, mc, dr = contrast_metrics(g)
        real_lc.append(lc); real_mc.append(mc); real_dr.append(dr)
    for g in sim_imgs:
        lc, mc, dr = contrast_metrics(g)
        sim_lc.append(lc); sim_mc.append(mc); sim_dr.append(dr)

    real_lc, real_mc, real_dr = np.array(real_lc), np.array(real_mc), np.array(real_dr)
    sim_lc, sim_mc, sim_dr   = np.array(sim_lc), np.array(sim_mc), np.array(sim_dr)

    fig, axes = plt.subplots(1, 3, figsize=(16, 5))

    # local contrast
    ax = axes[0]
    ax.hist(real_lc, bins=20, alpha=0.6, color=C_REAL, density=True, label="Real")
    ax.hist(sim_lc, bins=10, alpha=0.6, color=C_SIM, density=True, label="Sim")
    ax.set_xlabel("Mean local std (32×32 window)")
    ax.set_title("Local Contrast")
    ax.legend()

    # Michelson contrast
    ax = axes[1]
    ax.hist(real_mc, bins=20, alpha=0.6, color=C_REAL, density=True, label="Real")
    ax.hist(sim_mc, bins=10, alpha=0.6, color=C_SIM, density=True, label="Sim")
    ax.set_xlabel("Mean Michelson contrast")
    ax.set_title("Michelson Contrast")
    ax.legend()

    # dynamic range
    ax = axes[2]
    ax.bar(["Real", "Sim"],
           [real_dr.mean(), sim_dr.mean()],
           yerr=[real_dr.std(), sim_dr.std()],
           color=[C_REAL, C_SIM], alpha=0.7, capsize=5)
    ax.set_ylabel("Max - Min intensity")
    ax.set_title("Dynamic Range")

    fig.suptitle("Contrast & Dynamic Range Comparison", fontsize=14)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT_DIR, "contrast_comparison.png"), dpi=150)
    plt.close(fig)

    print(f"  Real — local contrast: {real_lc.mean():.2f}±{real_lc.std():.2f}, "
          f"Michelson: {real_mc.mean():.3f}±{real_mc.std():.3f}, "
          f"dynamic range: {real_dr.mean():.1f}±{real_dr.std():.1f}")
    print(f"  Sim  — local contrast: {sim_lc.mean():.2f}±{sim_lc.std():.2f}, "
          f"Michelson: {sim_mc.mean():.3f}±{sim_mc.std():.3f}, "
          f"dynamic range: {sim_dr.mean():.1f}±{sim_dr.std():.1f}")
    summary["Local contrast"] = (f"{real_lc.mean():.2f}±{real_lc.std():.2f}",
                                  f"{sim_lc.mean():.2f}±{sim_lc.std():.2f}")
    summary["Michelson contrast"] = (f"{real_mc.mean():.3f}±{real_mc.std():.3f}",
                                      f"{sim_mc.mean():.3f}±{sim_mc.std():.3f}")
    summary["Dynamic range"] = (f"{real_dr.mean():.1f}±{real_dr.std():.1f}",
                                 f"{sim_dr.mean():.1f}±{sim_dr.std():.1f}")
except Exception:
    traceback.print_exc()

# ═══════════════════════════════════════════════════════════════════════════
# 7. Summary table
# ═══════════════════════════════════════════════════════════════════════════
print("\n" + "=" * 70)
print("SUMMARY TABLE: Real vs Simulated")
print("=" * 70)
header = f"{'Metric':<28} {'Real':>22} {'Simulated':>22}"
print(header)
print("-" * 70)
for metric, (rv, sv) in summary.items():
    print(f"{metric:<28} {rv:>22} {sv:>22}")
print("=" * 70)

print(f"\nAll plots saved to: {OUT_DIR}/")
print("Done.")
