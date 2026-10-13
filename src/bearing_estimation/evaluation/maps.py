"""Display/temporal score normalization; never a confidence probability."""

import numpy as np


def normalized_maps(scores):
    return (scores - scores.min(axis=1, keepdims=True)) / (
        np.ptp(scores, axis=1, keepdims=True) + 1e-12
    )
