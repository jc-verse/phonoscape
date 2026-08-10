from dataclasses import dataclass
from contextlib import AbstractContextManager, nullcontext
import math
from pathlib import Path
import sys
from typing import TextIO

import numpy as np
from numpy.typing import NDArray

from phonoscape.state import (
    AudioTrajDisplay,
    ScalarTrajDisplay,
    SpatialTrajDisplay,
    TrajDisplay,
)

from phonoscape.lproc.protocol import LPWindowState


@dataclass(frozen=True)
class DisplaySignal:
    values: NDArray[np.float64]
    sample_rate_hz: float
    name: str


def open_lproc_export(path: Path | None, header: str) -> AbstractContextManager[TextIO]:
    """Open an MVIEW-style append target, writing its header when necessary."""
    if path is None:
        sys.stdout.write(header)
        return nullcontext(sys.stdout)

    is_new = not path.exists() or path.stat().st_size == 0
    file = path.open("a", encoding="utf-8", newline="\n")
    try:
        if is_new:
            file.write(header)
    except Exception:
        file.close()
        raise
    return file


def display_signal(
    state: LPWindowState, spec: TrajDisplay | None
) -> DisplaySignal | None:
    """Return the one-dimensional signal represented by a temporal panel."""
    if spec is None:
        return None
    traj = state.selected_value.trajectories[spec.traj_name]
    data = np.asarray(traj.data, dtype=float)

    if isinstance(spec, AudioTrajDisplay):
        audio = state.selected_value.audio_traj
        if audio is not None and audio.name == spec.traj_name:
            if spec.content in {"SIGNAL", "SPECT"}:
                values = audio.signal
                sample_rate_hz = audio.sample_rate_hz
            elif spec.content == "RMS":
                values = audio.rms
                sample_rate_hz = audio.sample_rate_hz
            elif spec.content == "ZC":
                values = audio.zc
                sample_rate_hz = audio.sample_rate_hz
            elif spec.content == "F0":
                values = audio.f0.raw_hz
                sample_rate_hz = audio.f0.sample_rate_hz
            else:
                return None
        elif spec.content in {"SIGNAL", "SPECT"}:
            values = np.ravel(data)
            sample_rate_hz = traj.sample_rate_hz
        else:
            # Derived audio panels require the privileged, precomputed Audio object.
            return None
        return DisplaySignal(np.asarray(values, dtype=float), sample_rate_hz, str(spec))

    if isinstance(spec, ScalarTrajDisplay):
        values = np.ravel(data)
        if spec.content == "VEL":
            values = np.gradient(values) * traj.sample_rate_hz
        elif spec.content == "ABSVEL":
            values = np.abs(np.gradient(values) * traj.sample_rate_hz)
        return DisplaySignal(values, traj.sample_rate_hz, str(spec))

    if not isinstance(spec, SpatialTrajDisplay):
        return None

    if data.ndim == 1:
        data = data[:, None]
    dim_map = {"x": 0, "y": 1, "z": 2}
    columns = [dim_map[c] for c in spec.components if dim_map[c] < data.shape[1]]
    if not columns:
        return None
    values_2d = data[:, columns]
    if spec.content != "movement":
        values_2d = np.gradient(values_2d, axis=0) * traj.sample_rate_hz
    if spec.content == "acceleration":
        values_2d = np.gradient(values_2d, axis=0) * traj.sample_rate_hz

    # MVIEW collapses a panel containing all spatial components to a magnitude
    # for velocity/acceleration; otherwise its labeling procedures use the first
    # displayed component.
    if spec.content != "movement" and len(columns) == spec.traj_dims:
        values = np.linalg.norm(values_2d, axis=1)
    else:
        values = values_2d[:, 0]
    return DisplaySignal(
        np.asarray(values, dtype=float), traj.sample_rate_hz, str(spec)
    )


def extrema_indices(values: NDArray[np.float64], kind: str) -> NDArray[np.int64]:
    values = np.asarray(values, dtype=float)
    if values.size < 3:
        return np.empty(0, dtype=np.int64)
    rising = (np.diff(values) > 0).astype(np.int8)
    turns = np.diff(np.concatenate(([0], rising)))
    target = -1 if kind == "max" else 1
    return np.flatnonzero(turns == target).astype(np.int64)


def finite_run(values: NDArray[np.float64], index: int) -> tuple[int, int] | None:
    if values.size == 0 or not np.isfinite(values[index]):
        return None
    left = index
    while left > 0 and np.isfinite(values[left - 1]):
        left -= 1
    right = index + 1
    while right < values.size and np.isfinite(values[right]):
        right += 1
    return left, right


def nearest_extremum(
    values: NDArray[np.float64],
    offset_s: float,
    sample_rate_hz: float,
    kind: str,
    bounds_s: tuple[float, float] | None = None,
) -> float | None:
    values = np.asarray(values, dtype=float)
    if values.size < 3 or sample_rate_hz <= 0:
        return None
    index = min(max(int(math.floor(offset_s * sample_rate_hz)), 0), values.size - 1)
    run = finite_run(values, index)
    if run is None:
        return offset_s
    left, right = run
    if bounds_s is not None:
        left = max(left, int(math.floor(bounds_s[0] * sample_rate_hz)))
        right = min(right, int(math.floor(bounds_s[1] * sample_rate_hz)) + 1)
    if right - left < 3:
        return None

    segment = values[left:right].copy()
    if kind == "max":
        segment[0] = segment[-1] = np.nanmin(segment)
    else:
        segment[0] = segment[-1] = np.nanmax(segment) * 2.0
    extrema = extrema_indices(segment, kind) + left
    if extrema.size == 0:
        return None
    nearest = int(extrema[np.argmin(np.abs(extrema - index))])
    return nearest / sample_rate_hz


def sample_at(
    values: NDArray[np.float64], offset_s: float, sample_rate_hz: float
) -> float:
    if values.size == 0 or sample_rate_hz <= 0:
        return math.nan
    index = min(max(int(math.floor(offset_s * sample_rate_hz)), 0), values.size - 1)
    return float(values[index])


def normalized(values: NDArray[np.float64], mode: int = 0) -> NDArray[np.float64]:
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return values.copy()
    if mode == 0:
        midpoint = (np.nanmax(values) + np.nanmin(values)) / 2.0
        centered = values - midpoint
    elif mode == 1:
        centered = np.maximum(values, 0.0)
    else:
        centered = np.minimum(values, 0.0)
    scale = np.nanmax(np.abs(centered))
    return centered if not np.isfinite(scale) or scale == 0 else centered / scale
