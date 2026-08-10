from collections.abc import Sequence
from typing import Unpack

import numpy as np

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class JawAngleDP(DataProcedure):
    name = "Jaw angle"
    arguments = (
        DProcArgument("tmj", kind="number", repeatable=True, minimum=2, maximum=3),
        DProcArgument("jaw_name", default="JAW"),
        DProcArgument("output_name", default="JA"),
    )

    def __init__(
        self,
        tmj: Sequence[float] | float,
        *args: str | int | float,
    ) -> None:
        if not np.isscalar(tmj) and not isinstance(tmj, str):
            coordinates = [float(value) for value in tmj]
            remaining = list(args)
        else:
            coordinates = [float(tmj)]
            remaining = list(args)
            while remaining and not isinstance(remaining[0], str):
                coordinates.append(float(remaining.pop(0)))
        if len(coordinates) not in (2, 3):
            raise ValueError("TMJ must contain two or three coordinates")
        if any(not isinstance(value, str) for value in remaining):
            raise TypeError("Jaw and output names must be strings")
        if len(remaining) > 2:
            raise ValueError("Expected at most jaw and output trajectory names")
        self.tmj = np.asarray(coordinates, dtype=np.float64)
        self.jaw_name = remaining[0] if remaining else "JAW"
        self.output_name = remaining[1] if len(remaining) == 2 else "JA"

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        if self.output_name.upper() in data.trajectories:
            raise ValueError(f"Trajectory {self.output_name!r} already exists")
        jaw = trajectory(data, self.jaw_name)
        values = as_columns(jaw.data)
        if values.shape[1] not in (2, 3):
            raise ValueError(
                "Jaw angle requires a two- or three-dimensional trajectory"
            )
        tmj = self.tmj
        if len(tmj) != values.shape[1]:
            if len(tmj) == 3 and values.shape[1] == 2:
                tmj = tmj[[0, 2]]
            else:
                raise ValueError("TMJ and jaw trajectory dimensions do not match")
        centered = values - tmj
        angle = np.degrees(np.arctan2(centered[:, -1], centered[:, 0]))
        add_scalar(data, jaw, self.output_name, angle)
