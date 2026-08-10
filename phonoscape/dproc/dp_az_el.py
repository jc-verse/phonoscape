from typing import Unpack

import numpy as np

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure
from phonoscape.state import DatasetVariable


class AzElDP(DataProcedure):
    name = "Head azimuth and elevation"
    arguments = ()

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        for speaker in (1, 2):
            sources = [
                trajectory(data, f"{prefix}{speaker}")
                for prefix in ("HUI", "HLR", "HRR")
            ]
            values = np.stack(
                [as_columns(source.data)[:, :3] for source in sources], axis=2
            )
            if values.shape[1] < 3:
                raise ValueError("AZEL requires three-dimensional head references")
            values = values - np.nanmean(values, axis=(0, 2), keepdims=True)
            normal = np.cross(
                values[:, :, 0] - values[:, :, 1],
                values[:, :, 0] - values[:, :, 2],
            )
            magnitude = np.linalg.norm(normal, axis=1)
            direction = normal / magnitude[:, None]
            azimuth = np.arctan2(direction[:, 0], direction[:, 1])
            azimuth += -np.pi / 2 if speaker == 1 else np.pi / 2
            elevation = -np.arccos(np.clip(direction[:, 2], -1, 1))
            add_scalar(data, sources[0], f"HAZ{speaker}", np.degrees(azimuth))
            add_scalar(data, sources[1], f"HEL{speaker}", np.degrees(elevation))
