"""Bounded, non-generative image measurements in native pixel coordinates."""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageOps

MAX_PIXELS = 20_000_000

def analyze(source: Path, output: Path) -> dict:
    source = Path(source)
    if source.stat().st_size > 100_000_000:
        raise ValueError("Source exceeds 100 MB")
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    with Image.open(source) as image:
        if image.width * image.height > MAX_PIXELS:
            raise ValueError("Source exceeds 20 million pixels")
        if image.width < 8 or image.height < 8:
            raise ValueError("Source must be at least 8 by 8 pixels")
        if image.format not in ("JPEG", "PNG", "WEBP", "TIFF"):
            raise ValueError("Unsupported source format")
        rgb = ImageOps.exif_transpose(image).convert("RGB")
    w, h = rgb.size
    gray = np.asarray(rgb.convert("L"), dtype=np.float32)
    hist = np.bincount(gray.astype(np.uint8).ravel(), minlength=256)
    p = hist[hist > 0] / gray.size
    entropy = float(-np.sum(p * np.log2(p)))
    gy, gx = np.gradient(gray)
    magnitude = np.hypot(gx, gy)
    scale = float(np.percentile(magnitude, 99))
    edge = Image.fromarray(np.uint8(np.clip(magnitude / max(scale, 1e-9), 0, 1) * 255))
    # Axial gradient coherence (0 isotropic, 1 single orientation).
    jxx, jyy, jxy = [float(np.mean(x)) for x in (gx*gx, gy*gy, gx*gy)]
    energy = jxx + jyy
    coherence = math.hypot(jxx-jyy, 2*jxy)/energy if energy else None
    # Centered FFT on a bounded analysis grid; report native-pixel wavelengths.
    sw, sh = min(w, 1024), min(h, 1024)
    sample = np.asarray(rgb.convert("L").resize((sw, sh), Image.Resampling.LANCZOS), dtype=np.float64)
    windowed = (sample - sample.mean()) * np.outer(np.hanning(sh), np.hanning(sw))
    power = np.abs(np.fft.rfft2(windowed))**2
    fy = np.fft.fftfreq(sh)[:, None] * sh / h
    fx = np.fft.rfftfreq(sw)[None, :] * sw / w
    freq = np.hypot(fy, fx)
    # Exclude DC and very broad gradients (fewer than 3 cycles per longest dimension).
    valid = (freq >= 3/max(w,h)) & (freq > 0)
    spectral = None
    if np.any(valid) and float(power[valid].max()) > 1e-12:
        iy, ix = np.unravel_index(np.argmax(np.where(valid, power, -1)), power.shape)
        spectral = {"cycles_per_source_pixel": float(freq[iy, ix]),
                    "wavelength_source_px": float(1/freq[iy, ix]),
                    "frequency_x": float(fx[0, ix]), "frequency_y": float(fy[iy, 0])}
    flat, mirror = gray.ravel(), gray[:, ::-1].ravel()
    correlation = None
    if float(np.std(flat)) > 0:
        correlation = float(np.corrcoef(flat, mirror)[0, 1])
    out = Path(output) / digest
    out.mkdir(parents=True, exist_ok=True)
    layers = {"original": rgb, "negative": ImageOps.invert(rgb),
              "grayscale": rgb.convert("L"),
              "contrast": ImageOps.autocontrast(rgb.convert("L"), cutoff=1),
              "gradient": edge}
    for name, layer in layers.items():
        layer.save(out / (name + ".png"))
    receipt = {"schema": "possibly.artifact-analysis.v1", "source_sha256": digest,
               "width": w, "height": h, "coordinate_frame": "EXIF-oriented source pixels; top-left origin; x right; y down",
               "entropy_bits": entropy, "gradient_coherence": coherence,
               "mirror_correlation_fixed_midline": correlation, "dominant_spectral_peak": spectral,
               "fft_grid": [sw, sh], "layers": {k: str((out/(k+".png")).resolve()) for k in layers},
               "limitations": ["Photograph statistics, not material or authorship evidence.",
                               "Full-frame metrics include borders, lighting, damage and compression.",
                               "Spectral peak is descriptive, not a significance test.",
                               "Interpolation and filters add no optical detail."]}
    (out/"receipt.json").write_text(json.dumps(receipt, indent=2, allow_nan=False), encoding="utf-8")
    return receipt
