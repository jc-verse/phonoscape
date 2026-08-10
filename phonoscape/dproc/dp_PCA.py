from typing import Unpack

import numpy as np

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class PCADP(DataProcedure):
    name = "First principal component"
    arguments = (DProcArgument("trajectory_name", repeatable=True, minimum=1),)

    def __init__(self, *trajectory_names: str) -> None:
        if not trajectory_names:
            raise ValueError("At least one trajectory name is required")
        self.trajectory_names = trajectory_names

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        for trajectory_name in self.trajectory_names:
            source = trajectory(data, trajectory_name)
            values = as_columns(source.data)
            if values.shape[1] < 3:
                raise ValueError(f"Trajectory {source.name!r} is not three-dimensional")
            values = values[:, :3]
            if not np.all(np.isfinite(values)):
                raise ValueError(f"Trajectory {source.name!r} contains missing data")
            centered = values - values.mean(axis=0)
            _u, singular_values, vh = np.linalg.svd(centered, full_matrices=False)
            scores = centered @ vh[0]
            variance = singular_values**2
            explained = 100 * variance / variance.sum()
            print(
                f"{source.name} PCA:  "
                + " ".join(f"{percentage:.1f}" for percentage in explained[:3])
            )
            add_scalar(data, source, f"{source.name}PC1", scores)
