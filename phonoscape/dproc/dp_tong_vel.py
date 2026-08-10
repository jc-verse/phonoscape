from typing import Unpack

import numpy as np

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class TongVelDP(DataProcedure):
    name = "Combined tongue velocity"
    arguments = (DProcArgument("trajectory_name", repeatable=True),)

    def __init__(self, *trajectory_names: str) -> None:
        self.trajectory_names = tuple(name.upper() for name in trajectory_names)

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        names = self.trajectory_names or tuple(
            name
            for name, traj in data.trajectories.items()
            if name.startswith("T") and as_columns(traj.data).shape[1] > 1
        )
        if not names:
            raise ValueError("No tongue trajectories found")
        sources = [trajectory(data, name) for name in names]
        dimensions = min(3, *(as_columns(source.data).shape[1] for source in sources))
        sample_count = sources[0].n_samples
        if sample_count < 3:
            raise ValueError("Tongue velocity requires at least three samples")
        if any(source.n_samples != sample_count for source in sources):
            raise ValueError("Tongue trajectories must share a sample count")
        combined = np.concatenate(
            [as_columns(source.data)[:, :dimensions] for source in sources], axis=1
        )
        differences = (combined[2:] - combined[:-2]) / 2
        differences[0] = combined[1] - combined[0]
        differences[-1] = combined[-1] - combined[-2]
        add_scalar(data, sources[0], "TONGVEL", np.linalg.norm(differences, axis=1))
