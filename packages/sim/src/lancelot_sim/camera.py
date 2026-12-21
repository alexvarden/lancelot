"""What a cheap webcam does to a clean render: a slight blur and sensor noise.

Pure: the caller owns the random generator, so a seeded run gives the same frames.
"""

from __future__ import annotations

import cv2
import numpy as np

BLUR_SIGMA_PX = 0.8
NOISE_SIGMA = 3.0  # on the 0-255 scale


def camera_effects(rgb: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    """Blur a rendered RGB frame slightly and add Gaussian sensor noise, clipped to 0-255."""
    blurred = cv2.GaussianBlur(rgb, (0, 0), BLUR_SIGMA_PX)
    noisy = blurred.astype(np.float32) + rng.normal(0.0, NOISE_SIGMA, rgb.shape)
    return np.clip(np.rint(noisy), 0, 255).astype(np.uint8)
