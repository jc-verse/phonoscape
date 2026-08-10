from typing import Unpack
import warnings

import numpy as np
from scipy.signal import butter, filtfilt

from phonoscape.dproc._common import (
    add_scalar,
    as_columns,
    interpolate_nonfinite,
    resample_polyline,
    trajectory,
)
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class PalDistDP(DataProcedure):
    name = "Palate distance"
    arguments = (DProcArgument("trajectory_name", repeatable=True),)

    def __init__(self, *trajectory_names: str) -> None:
        self.trajectory_names = tuple(name.upper() for name in trajectory_names)

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        palate = kwargs["palate_trace"]
        if palate is None:
            warnings.warn("Palate distance requires a palate trace", stacklevel=2)
            return
        palate = resample_polyline(palate, 200)
        names = self.trajectory_names or tuple(
            name
            for name, traj in data.trajectories.items()
            if name.startswith("T") and as_columns(traj.data).shape[1] > 1
        )
        if not names:
            raise ValueError("No tongue trajectories found")
        b, a = butter(3, 0.2)
        for name in names:
            source = trajectory(data, name)
            values = as_columns(source.data)
            dimensions = min(values.shape[1], palate.shape[1])
            if dimensions < 2:
                raise ValueError(f"Trajectory {source.name!r} is not spatial")
            delta = palate[None, :, :dimensions] - values[:, None, :dimensions]
            distances = np.linalg.norm(delta, axis=2)
            valid = np.any(np.isfinite(distances), axis=1)
            safe_distances = np.where(np.isfinite(distances), distances, np.inf)
            nearest = np.argmin(safe_distances, axis=1)
            signed_distance = -safe_distances[np.arange(len(values)), nearest]
            signed_distance[~valid] = np.nan
            signed_distance = interpolate_nonfinite(signed_distance)
            nearest_delta = delta[np.arange(len(values)), nearest]
            vertical_index = 2 if dimensions >= 3 else 1
            angle = np.arctan2(nearest_delta[:, vertical_index], nearest_delta[:, 0])
            signed_distance[angle < 0] *= -1
            signed_distance = filtfilt(b, a, signed_distance)
            add_scalar(data, source, f"{source.name}_DIST", signed_distance)
