from typing import Unpack

import numpy as np

from phonoscape.dproc._common import (
    add_scalar,
    as_columns,
    resample_polyline,
    trajectory,
)
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class TongAreaDP(DataProcedure):
    name = "Tongue area"
    arguments = (
        DProcArgument("trajectory_name", default=("TR", "TB", "TT"), repeatable=True),
    )

    def __init__(self, *trajectory_names: str) -> None:
        self.trajectory_names = tuple(trajectory_names) or ("TR", "TB", "TT")

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        palate = kwargs["palate_trace"]
        if palate is None:
            raise ValueError("Tongue area requires a palate trace")
        sagittal = palate[:, [0, 2]] if palate.shape[1] >= 3 else palate[:, :2]
        sagittal = resample_polyline(sagittal, 50)[::-1]
        sources = [trajectory(data, name) for name in self.trajectory_names]
        sample_count = sources[0].n_samples
        if any(source.n_samples != sample_count for source in sources):
            raise ValueError("Tongue trajectories must share a sample count")
        sensor_points = []
        for source in sources:
            values = as_columns(source.data)
            if values.shape[1] < 2:
                raise ValueError(f"Trajectory {source.name!r} is not spatial")
            sensor_points.append(
                values[:, [0, 2]] if values.shape[1] >= 3 else values[:, :2]
            )
        sensors = np.stack(sensor_points, axis=1)
        palate_points = np.broadcast_to(
            sagittal, (sample_count, len(sagittal), sagittal.shape[1])
        )
        polygon = np.concatenate((sensors, palate_points), axis=1)
        x = polygon[:, :, 0]
        y = polygon[:, :, 1]
        area = 0.5 * np.abs(
            np.sum(x * np.roll(y, -1, axis=1) - y * np.roll(x, -1, axis=1), axis=1)
        )
        add_scalar(data, sources[-1], "AREA", area)
