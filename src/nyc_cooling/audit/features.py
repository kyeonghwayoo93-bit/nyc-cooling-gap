"""Rebuild the features of the original model, faults included, plus a repaired version."""

from __future__ import annotations

from functools import lru_cache

import numpy as np
import pandas as pd
import rasterio
from rasterio.windows import from_bounds
from scipy.ndimage import distance_transform_edt, uniform_filter

from nyc_cooling import config

SENTINEL_FILE = "NYC_S2_nyc_1kk_2mo_empire.tiff"
TRAINING_FILE = "Training_Data_Hult_NYC.csv"
SUBMISSION_FILE = "Submission_Template_Hult_NYC.csv"
SUBMITTED_FINAL = "A1_Predicted_Data_NYC.csv"
SUBMITTED_EARLIER = "Predicted_Data_Hult_NYC.csv"
REQUIRED = (SENTINEL_FILE, TRAINING_FILE, SUBMISSION_FILE, SUBMITTED_FINAL, SUBMITTED_EARLIER)

BANDS = {"B01": 0, "B02": 1, "B03": 2, "B04": 3, "B05": 4, "B06": 5,
         "B07": 6, "B08": 7, "B8A": 8, "B11": 10, "B12": 11}

# Feature list of the final notebook, in its order. The notebook also used one Landsat thermal
# band that was not archived, so the rebuild has 20 features instead of 21.
ORIGINAL = ["B05", "B07", "B8A", "NDVI", "GNDVI", "RENDVI", "NDBI", "NDWI", "MSI", "BU",
            "NDMI", "BSI", "dist_to_vegetation_m", "dist_to_green_urban_m", "IGUC", "UVCR",
            "MNDWI", "ISI", "NDISI", "EVI"]
ROW_ORDER = ["dist_to_vegetation_m", "dist_to_green_urban_m", "IGUC"]
SATELLITE = [name for name in ORIGINAL if name not in ROW_ORDER]


def inputs_available() -> bool:
    return all((config.CHALLENGE_DIR / name).exists() for name in REQUIRED)


def read_points(name: str) -> pd.DataFrame:
    return pd.read_csv(config.CHALLENGE_DIR / name)


def to_metres(lon, lat) -> np.ndarray:
    """Local flat projection. Good to well under 1% over the 15 km study area."""
    radius = 6_371_000
    east = np.radians(np.asarray(lon)) * radius * np.cos(np.radians(40.81))
    north = np.radians(np.asarray(lat)) * radius
    return np.c_[east, north]


class Satellite:
    """The part of the Sentinel-2 mosaic that surrounds a set of points."""

    def __init__(self, points: pd.DataFrame, pad: float = 0.02):
        with rasterio.open(config.CHALLENGE_DIR / SENTINEL_FILE) as source:
            window = from_bounds(
                points.Longitude.min() - pad, points.Latitude.min() - pad,
                points.Longitude.max() + pad, points.Latitude.max() + pad, source.transform,
            ).round_offsets().round_lengths()
            self.values = source.read(window=window).astype("float32")
            self.transform = source.window_transform(window)

    def cells(self, points: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        t = self.transform
        rows = ((points.Latitude - t.f) / t.e).to_numpy().astype(int)
        cols = ((points.Longitude - t.c) / t.a).to_numpy().astype(int)
        return rows, cols

    def band_medians(self, points: pd.DataFrame) -> pd.DataFrame:
        """Median of each band in a 100 x 100 pixel box (roughly 1 km) around each point."""
        rows, cols = self.cells(points)
        unique, back = np.unique(np.c_[rows, cols], axis=0, return_inverse=True)
        boxes = np.array([
            np.median(self.values[:, r - 50:r + 50, c - 50:c + 50].reshape(12, -1), axis=1)
            for r, c in unique
        ])[back.ravel()].astype(float)
        return pd.DataFrame({name: boxes[:, index] for name, index in BANDS.items()})


def row_distance(mask) -> np.ndarray:
    """The original "distance" step, kept exactly as it was written.

    It was meant to return metres on a map. It was given a column of the table instead of a map,
    so it counts table rows. When no row meets the condition it returns the row number times 10.
    """
    return distance_transform_edt(1 - np.asarray(mask).astype(int)) * 10


def original_features(bands: pd.DataFrame) -> pd.DataFrame:
    """Indices and "distances" as computed in the final notebook."""
    f = bands.copy()

    def ratio(a, b):
        return (a - b) / (a + b)

    f["NDVI"] = ratio(f.B08, f.B04)
    f["GNDVI"] = ratio(f.B08, f.B03)
    f["RENDVI"] = ratio(f.B08, f.B05)
    f["NDBI"] = ratio(f.B11, f.B08)
    f["NDWI"] = ratio(f.B03, f.B11)
    f["MSI"] = f.B11 / f.B08
    f["BU"] = f.NDBI - f.NDVI
    f["NDMI"] = -f.NDBI
    f["BSI"] = ratio(f.B11 + f.B04, f.B08 + f.B02)
    f["dist_to_vegetation_m"] = row_distance(f.NDVI > 0.4)
    f["dist_to_green_urban_m"] = row_distance((f.NDBI > 0) & (f.NDVI > 0.3))
    f["IGUC"] = inverse_green_contrast(f)
    f["UVCR"] = f.B01 / f.B08
    f["MNDWI"] = f.NDWI
    f["ISI"] = (f.B11 + f.B04) / (f.B08 + f.B02)
    f["NDISI"] = (f.B11 - (f.B04 + f.B08)) / (f.B11 + f.B04 + f.B08)
    f["EVI"] = 2.5 * (f.B08 - f.B04) / (f.B08 + 6 * f.B04 - 7.5 * f.B02 + 1)
    return f


def inverse_green_contrast(f: pd.DataFrame) -> pd.Series:
    return (f.B01 + f.B04 + f.B05) / (f.B03 + f.dist_to_green_urban_m)


def repaired_features(points: pd.DataFrame, satellite: Satellite) -> pd.DataFrame:
    """What the features should have been: shares and averages measured on the map itself.

    Reflectance offset removed, water and vegetation taken from pixels rather than table rows,
    and averages taken at five radii from 50 m to 1 km.
    """
    names = ["B01", "B02", "B03", "B04", "B05", "B06", "B07", "B08", "B8A", "B09", "B11", "B12"]
    b = dict(zip(names, ((satellite.values - 1000) / 10000).clip(1e-4, 1.5)))

    def ratio(x, y):
        return (x - y) / (x + y)

    ndvi, water_index = ratio(b["B08"], b["B04"]), ratio(b["B03"], b["B11"])
    water = ((water_index > 0.2) & (ndvi < 0.1)).astype("float32")
    layers = {
        "ndvi": ndvi,
        "ndbi": ratio(b["B11"], b["B08"]),
        "water_index": water_index,
        "albedo": (0.356 * b["B02"] + 0.130 * b["B04"] + 0.373 * b["B08"]
                   + 0.085 * b["B11"] + 0.072 * b["B12"] - 0.0018),
        "green_share": (ndvi > 0.45).astype("float32"),
        "water_share": water,
        "hard_surface_share": ((ndvi < 0.2) & (water == 0)).astype("float32"),
    }
    rows, cols = satellite.cells(points)
    return pd.DataFrame({
        f"{name}_{radius}m": uniform_filter(layer, int(2 * radius / 10) + 1, mode="nearest")[rows, cols]
        for radius in (50, 150, 300, 500, 1000) for name, layer in layers.items()
    })


@lru_cache(maxsize=1)
def training_table() -> dict:
    """Training readings with original and repaired features, cached because it takes seconds."""
    config.ensure_folders()
    cache = config.CACHE / "audit_training.pkl"
    if cache.exists():
        return pd.read_pickle(cache)
    points = read_points(TRAINING_FILE)
    satellite = Satellite(points)
    bands = satellite.band_medians(points)
    original = original_features(bands)
    original["row_number"] = np.arange(len(points))
    repaired = repaired_features(points, satellite)
    # The notebook dropped readings whose band values were all identical to an earlier row.
    keep = ~bands.duplicated().to_numpy()
    table = {
        "features": original[keep].reset_index(drop=True),
        "repaired": repaired[keep].reset_index(drop=True),
        "target": points["UHI Index"].to_numpy()[keep],
        "position": to_metres(points.Longitude, points.Latitude)[keep],
        "all_target": points["UHI Index"].to_numpy(),
    }
    pd.to_pickle(table, cache)
    return table
