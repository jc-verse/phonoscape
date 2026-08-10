from typing import Unpack

import numpy as np

from phonoscape.dproc._common import (
    add_scalar,
    as_columns,
    central_velocity,
    lowpass_missing,
    split_names_and_numbers,
    trajectory,
)
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class VelDP(DataProcedure):
    name = "Trajectory velocity"
    arguments = (
        DProcArgument("trajectory_name", repeatable=True, minimum=1),
        DProcArgument("scale", kind="number", omittable=True),
        DProcArgument("filter_hz", kind="number", omittable=True),
    )

    def __init__(self, *args: str | int | float) -> None:
        self.trajectory_names, numbers = split_names_and_numbers(args)
        if not self.trajectory_names:
            raise ValueError("At least one trajectory name is required")
        if len(numbers) > 2:
            raise ValueError("Expected at most scale and low-pass cutoff")
        self.scale = numbers[0] if numbers else None
        self.filter_hz = numbers[1] if len(numbers) == 2 else None

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        for trajectory_name in self.trajectory_names:
            source = trajectory(data, trajectory_name)
            values = as_columns(source.data)[:, :3]
            if self.filter_hz is not None:
                values = lowpass_missing(values, source.sample_rate_hz, self.filter_hz)
            velocity = central_velocity(values, source.sample_rate_hz)
            result = (
                np.linalg.norm(velocity, axis=1)
                if velocity.shape[1] > 1
                else velocity[:, 0]
            )
            if self.scale is not None:
                result[result > self.scale] = np.nan
            add_scalar(data, source, f"{source.name}_VEL", result)
