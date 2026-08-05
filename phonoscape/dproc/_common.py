from collections.abc import Sequence
from dataclasses import replace

import numpy as np
from numpy.typing import NDArray
from scipy.interpolate import PchipInterpolator
from scipy.signal import butter, filtfilt

from ..state import DatasetVariable, Trajectory


def trajectory(data: DatasetVariable, name: str) -> Trajectory:
    normalized = name.upper()
    try:
        return data.trajectories[normalized]
    except KeyError:
        raise ValueError(
            f"Trajectory {normalized!r} not found in variable {data.name!r}"
        ) from None


def as_columns(values: NDArray[np.float64]) -> NDArray[np.float64]:
    return values[:, None] if values.ndim == 1 else values


def spread(values: NDArray[np.float64]) -> tuple[float, float]:
    finite = values[np.isfinite(values)]
    if not finite.size:
        return (float("nan"), float("nan"))
    minimum = float(finite.min())
    maximum = float(finite.max())
    padding = (maximum - minimum) * 0.1
    return minimum - padding, maximum + padding


def add_scalar(
    data: DatasetVariable,
    source: Trajectory,
    name: str,
    values: NDArray[np.float64],
    *,
    sample_rate_hz: float | None = None,
) -> Trajectory:
    values = np.asarray(values, dtype=np.float64).reshape(-1)
    metadata = dict(source.metadata)
    metadata["SPREAD"] = spread(values)
    result = replace(
        source,
        name=name.upper(),
        kind="scalar",
        sample_rate_hz=(
            source.sample_rate_hz if sample_rate_hz is None else sample_rate_hz
        ),
        n_samples=len(values),
        data=values,
        angles=None,
        metadata=metadata,
    )
    data.trajectories[result.name] = result
    return result


def split_names_and_numbers(
    args: Sequence[str | int | float],
) -> tuple[list[str], list[float]]:
    names: list[str] = []
    numbers: list[float] = []
    seen_number = False
    for arg in args:
        if isinstance(arg, str):
            if seen_number:
                raise TypeError("Trajectory names must precede numeric arguments")
            names.append(arg.upper())
        elif isinstance(arg, (int, float)) and not isinstance(arg, bool):
            seen_number = True
            numbers.append(float(arg))
        else:
            raise TypeError(f"Unsupported DPROC constructor argument: {arg!r}")
    return names, numbers


def lowpass_missing(
    values: NDArray[np.float64], sample_rate_hz: float, cutoff_hz: float
) -> NDArray[np.float64]:
    if cutoff_hz <= 0 or cutoff_hz >= sample_rate_hz / 2:
        raise ValueError(
            f"Low-pass cutoff must be between 0 and Nyquist ({sample_rate_hz / 2:g} Hz)"
        )
    columns = as_columns(np.asarray(values, dtype=np.float64))
    good = np.all(np.isfinite(columns), axis=1)
    if not np.any(good):
        raise ValueError("Cannot filter a trajectory with no finite frames")
    good_indices = np.flatnonzero(good)
    first, last = int(good_indices[0]), int(good_indices[-1])
    x = np.arange(first, last + 1)
    if len(good_indices) == 1:
        interpolated = np.repeat(columns[good_indices], len(x), axis=0)
    else:
        interpolated = PchipInterpolator(good_indices, columns[good_indices], axis=0)(x)
    b, a = butter(3, cutoff_hz * 2 / sample_rate_hz, btype="low")
    filtered = np.full_like(columns, np.nan)
    filtered[first : last + 1] = filtfilt(b, a, interpolated, axis=0)
    filtered[~np.isfinite(columns)] = np.nan
    return filtered[:, 0] if values.ndim == 1 else filtered


def central_velocity(
    values: NDArray[np.float64], sample_rate_hz: float
) -> NDArray[np.float64]:
    columns = as_columns(np.asarray(values, dtype=np.float64))
    if len(columns) < 3:
        raise ValueError("Velocity procedures require at least three samples")
    delta = np.empty_like(columns)
    delta[0] = columns[2] - columns[0]
    delta[1:-1] = columns[2:] - columns[:-2]
    delta[-1] = columns[-1] - columns[-3]
    result = sample_rate_hz * delta / 20.0
    return result[:, 0] if values.ndim == 1 else result


def resample_polyline(points: NDArray[np.float64], count: int) -> NDArray[np.float64]:
    points = np.asarray(points, dtype=np.float64)
    if points.ndim != 2 or len(points) < 2:
        raise ValueError("A contour must contain at least two points")
    distance = np.concatenate(
        ([0.0], np.cumsum(np.linalg.norm(np.diff(points, axis=0), axis=1)))
    )
    unique_distance, unique_indices = np.unique(distance, return_index=True)
    if len(unique_distance) < 2 or unique_distance[-1] == 0:
        raise ValueError("Cannot resample a zero-length contour")
    return np.column_stack(
        [
            np.interp(
                np.linspace(0, unique_distance[-1], count),
                unique_distance,
                points[unique_indices, dimension],
            )
            for dimension in range(points.shape[1])
        ]
    )


def interpolate_nonfinite(values: NDArray[np.float64]) -> NDArray[np.float64]:
    result = np.asarray(values, dtype=np.float64).copy()
    finite = np.isfinite(result)
    if not np.any(finite):
        raise ValueError("Cannot interpolate a signal with no finite samples")
    indices = np.arange(len(result))
    result[~finite] = np.interp(indices[~finite], indices[finite], result[finite])
    return result
