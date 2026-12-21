"""The webcam effects: same shape, changed pixels, reproducible, no colour cast."""

from __future__ import annotations

import numpy as np
from lancelot_sim.camera import camera_effects


def _grey() -> np.ndarray:
    return np.full((36, 64, 3), 128, dtype=np.uint8)


def test_effects_keep_shape_and_dtype_and_change_the_image() -> None:
    frame = _grey()
    out = camera_effects(frame, np.random.default_rng(1))
    assert out.shape == frame.shape
    assert out.dtype == np.uint8
    assert not np.array_equal(out, frame)


def test_the_same_seed_gives_the_same_frame() -> None:
    a = camera_effects(_grey(), np.random.default_rng(7))
    b = camera_effects(_grey(), np.random.default_rng(7))
    c = camera_effects(_grey(), np.random.default_rng(8))
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)


def test_a_flat_grey_frame_stays_close_to_grey_on_average() -> None:
    out = camera_effects(_grey(), np.random.default_rng(3))
    assert abs(float(out.mean()) - 128) < 0.5
    assert 1.0 < float(out.std()) < 6.0  # noise is there, and about sigma 3
