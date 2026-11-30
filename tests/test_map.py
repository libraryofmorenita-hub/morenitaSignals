import numpy as np

from src.model.map import layout


def test_layout_fits_the_unit_square_and_keeps_neighbors_close():
    rng = np.random.default_rng(1)
    a = rng.normal(0, 0.05, size=(40, 16)) + 1   # two tight groups far apart
    b = rng.normal(0, 0.05, size=(40, 16)) - 1
    xy = layout(np.vstack([a, b]))
    assert xy.shape == (80, 2)
    assert xy.min() >= 0 and xy.max() <= 1
    within = np.linalg.norm(xy[:40].mean(0) - xy[:40], axis=1).mean()
    between = np.linalg.norm(xy[:40].mean(0) - xy[40:].mean(0))
    assert between > 3 * within


def test_layout_handles_tiny_inputs():
    assert layout(np.ones((2, 4))).shape == (2, 2)
