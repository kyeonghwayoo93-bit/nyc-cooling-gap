"""Experiments that explain the original model's scores. Each returns a small tidy table."""

from __future__ import annotations

import io
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split

from nyc_cooling import config
from nyc_cooling.audit import features as ft

# Public results of the July 2021 temperature campaign. No licence is stated, so the file is
# downloaded when needed and never committed.
MEASURED_URL = "https://osf.io/download/61d5e591b0ea71120cb2a84f/"
NOTEBOOK_SEED = 123
SPLIT_SEEDS = (NOTEBOOK_SEED, 1, 2, 3)
# Large blocks leave few areas to shuffle, so they get more repeats.
BLOCKS = {25: 2, 50: 2, 100: 2, 200: 2, 400: 6, 800: 6, 1500: 6, 3000: 6}
FOLDS = 4


def forest(trees: int, jobs: int = 12, **options) -> RandomForestRegressor:
    return RandomForestRegressor(n_estimators=trees, random_state=42, n_jobs=jobs, **options)


def copy_nearest(train_xy, train_y, test_xy) -> np.ndarray:
    """Benchmark without a model: repeat the closest reading."""
    return np.asarray(train_y)[cKDTree(train_xy).query(test_xy)[1]]


def hottest_hit_rate(truth, predicted, share: float = 0.10) -> float:
    """Of the places flagged as the hottest `share`, how many really belong there?"""
    truth, predicted = np.asarray(truth), np.asarray(predicted)
    k = round(len(truth) * share)
    flagged = np.argsort(-predicted, kind="stable")[:k]
    return float((truth[flagged] >= np.sort(truth)[-k]).mean())


def block_folds(position: np.ndarray, size: float, seed: int, folds: int = FOLDS) -> np.ndarray:
    """Give every square block of `size` metres to one fold, so neighbours stay together."""
    cell = np.floor(position / size).astype(np.int64)
    block = np.unique(cell, axis=0, return_inverse=True)[1].ravel()
    return (np.random.RandomState(seed).permutation(block.max() + 1) % folds)[block]


def random_split_scores() -> pd.DataFrame:
    """The notebook's own test, repeated with different inputs and different random splits."""
    data = ft.training_table()
    table = data["features"].assign(east=data["position"][:, 0], north=data["position"][:, 1])
    inputs = {
        "original 20 features": ft.ORIGINAL,
        "satellite features only": ft.SATELLITE,
        "table row number only": ["row_number"],
        "longitude and latitude only": ["east", "north"],
    }
    out = []
    for seed in SPLIT_SEEDS:
        train, test = train_test_split(np.arange(len(table)), test_size=0.25, random_state=seed)
        y, xy = data["target"], data["position"]
        for name, columns in inputs.items():
            model = forest(200).fit(table.loc[train, columns], y[train])
            out.append((name, seed, model.score(table.loc[test, columns], y[test])))
        out.append(("no model: copy the nearest reading", seed,
                    r2_score(y[test], copy_nearest(xy[train], y[train], xy[test]))))
    return pd.DataFrame(out, columns=["input", "seed", "r2"])


def neighbour_facts() -> pd.DataFrame:
    """How close were the notebook's test points to its training points?"""
    data = ft.training_table()
    y, xy, table = data["target"], data["position"], data["features"][ft.SATELLITE]
    train, test = train_test_split(np.arange(len(y)), test_size=0.25, random_state=NOTEBOOK_SEED)
    distance, nearest = cKDTree(xy[train]).query(xy[test])
    fahrenheit = temperature_scale()
    shuffled = np.random.RandomState(0).permutation(y[test])
    scaled = ((table - table.mean()) / table.std()).to_numpy()
    lookalike = cKDTree(scaled[train]).query(scaled[test])[1]
    lookalike_distance = np.linalg.norm(xy[train][lookalike] - xy[test], axis=1)
    order = pd.Series(data["all_target"])
    facts = {
        "readings used": len(y),
        "median distance to nearest training reading (m)": np.median(distance),
        "share within 25 m": (distance <= 25).mean(),
        "median temperature gap to that reading (F)":
            np.median(abs(y[test] - y[train][nearest])) * fahrenheit,
        "median temperature gap between two random readings (F)":
            np.median(abs(y[test] - shuffled)) * fahrenheit,
        "share whose satellite look-alike is within 50 m": (lookalike_distance <= 50).mean(),
        "correlation with the previous row": order.autocorr(1),
        "correlation with the row 100 before": order.autocorr(100),
    }
    return pd.DataFrame(facts.items(), columns=["fact", "value"])


def _block_score(job) -> dict:
    name, table, trees_options, size, seed = job
    data = ft.training_table()
    y, xy = data["target"], data["position"]
    fold = block_folds(xy, size, seed)
    predicted, distances = np.zeros(len(y)), []
    for k in range(FOLDS):
        test = fold == k
        distances.append(cKDTree(xy[~test]).query(xy[test])[0])
        if table is None:
            predicted[test] = copy_nearest(xy[~test], y[~test], xy[test])
        else:
            model = forest(30, jobs=1, **trees_options).fit(table[~test], y[~test])
            predicted[test] = model.predict(table[test])
    return {"input": name, "block_m": size, "seed": seed, "r2": r2_score(y, predicted),
            "median_distance_m": np.median(np.concatenate(distances)),
            "hit_rate_top10": hottest_hit_rate(y, predicted)}


def distance_curve() -> pd.DataFrame:
    """Move the test areas further and further from the training readings."""
    data = ft.training_table()
    original = data["features"][ft.ORIGINAL].to_numpy("float32")
    satellite = data["features"][ft.SATELLITE].to_numpy("float32")
    repaired = data["repaired"].to_numpy("float32")
    speed = {"max_samples": 0.7}
    smooth = {"min_samples_leaf": 20, "max_features": 0.3}
    jobs = []
    for size, repeats in BLOCKS.items():
        for seed in range(repeats):
            jobs.append(("original 20 features", original, speed, size, seed))
            jobs.append(("no model: copy the nearest reading", None, {}, size, seed))
            if size >= 800:
                jobs.append(("satellite features only", satellite, speed, size, seed))
                jobs.append(("repaired map features", repaired, smooth, size, seed))
    with ThreadPoolExecutor(12) as pool:
        return pd.DataFrame(pool.map(_block_score, jobs))


def measured_temperatures() -> tuple[np.ndarray, np.ndarray]:
    """Positions and temperatures (F) of the public campaign, afternoon traverse."""
    folder = config.RAW / "osf_heat_watch"
    archive = folder / "campaign.zip"
    if not archive.exists():
        folder.mkdir(parents=True, exist_ok=True)
        request = urllib.request.Request(MEASURED_URL, headers={"User-Agent": config.USER_AGENT})
        with urllib.request.urlopen(request, timeout=60) as response:
            archive.write_bytes(response.read())
    layer = io.BytesIO()
    with zipfile.ZipFile(archive) as source, zipfile.ZipFile(layer, "w") as target:
        for name in source.namelist():
            extension = name.rsplit(".", 1)[-1]
            if name.startswith("af_trav") and extension in {"shp", "shx", "dbf", "prj", "cpg"}:
                target.writestr(f"layer.{extension}", source.read(name))
    points = gpd.read_file(io.BytesIO(layer.getvalue())).to_crs(4326)
    return ft.to_metres(points.geometry.x, points.geometry.y), points["temp_f"].to_numpy(float)


def temperature_scale() -> float:
    """Degrees F per unit of the challenge's heat index (index = reading / campaign average)."""
    xy, temperature = measured_temperatures()
    points = ft.read_points(ft.TRAINING_FILE)
    distance, match = cKDTree(xy).query(ft.to_metres(points.Longitude, points.Latitude))
    ratio = temperature[match][distance < 1] / points["UHI Index"].to_numpy()[distance < 1]
    return float(np.median(ratio))


def submission_scores() -> pd.DataFrame:
    """Score the submitted files against the real readings, then undo the fault step by step."""
    train_points = ft.read_points(ft.TRAINING_FILE)
    test_points = ft.read_points(ft.SUBMISSION_FILE)
    xy, temperature = measured_temperatures()
    test_xy = ft.to_metres(test_points.Longitude, test_points.Latitude)
    distance, match = cKDTree(xy).query(test_xy)
    if (distance >= 1).any():
        raise ValueError("Some submission points have no public reading within 1 m.")
    truth = temperature[match] / temperature_scale()

    satellite = ft.Satellite(pd.concat([train_points, test_points]))
    bands = satellite.band_medians(train_points)
    train = ft.original_features(bands)
    test = ft.original_features(satellite.band_medians(test_points))
    keep = np.flatnonzero(~bands.duplicated().to_numpy())
    chosen = keep[train_test_split(np.arange(len(keep)), test_size=0.25,
                                   random_state=NOTEBOOK_SEED)[0]]
    y = train_points["UHI Index"].to_numpy()

    def fit(columns):
        return forest(200).fit(train.loc[chosen, columns], y[chosen])

    with_fault, without_fault = fit(ft.ORIGINAL), fit(ft.SATELLITE)
    # Same model, but give each submission point the row numbers of its closest training reading.
    aligned = test.copy()
    train_xy = ft.to_metres(train_points.Longitude, train_points.Latitude)
    nearest = cKDTree(train_xy).query(test_xy)[1]
    for column in ("dist_to_vegetation_m", "dist_to_green_urban_m"):
        aligned[column] = train[column].to_numpy()[nearest]
    aligned["IGUC"] = ft.inverse_green_contrast(aligned)

    predictions = {
        "submitted final file": ft.read_points(ft.SUBMITTED_FINAL)["UHI Index"],
        "submitted earlier, simpler file": ft.read_points(ft.SUBMITTED_EARLIER)["UHI Index"],
        "rebuild with the row-order fault": with_fault.predict(test[ft.ORIGINAL]),
        "rebuild, row-order features removed": without_fault.predict(test[ft.SATELLITE]),
        "rebuild, row numbers realigned": with_fault.predict(aligned[ft.ORIGINAL]),
        "no model: copy the nearest reading": copy_nearest(train_xy, y, test_xy),
    }
    out = pd.DataFrame([
        {"prediction": name, "r2": r2_score(truth, p), "correlation": np.corrcoef(truth, p)[0, 1],
         "hit_rate_top10": hottest_hit_rate(truth, p)}
        for name, p in predictions.items()
    ])
    importance = pd.Series(with_fault.feature_importances_, ft.ORIGINAL)
    out.attrs["facts"] = {
        "largest row 'distance' in training": train.loc[chosen, "dist_to_green_urban_m"].max(),
        "largest row 'distance' in submission": test["dist_to_green_urban_m"].max(),
        "importance of the three row-order features": importance[ft.ROW_ORDER].sum(),
    }
    return out
