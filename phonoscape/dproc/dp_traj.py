from typing import Unpack

import numpy as np

from phonoscape.dproc._common import (
    add_scalar,
    as_columns,
    lowpass_missing,
    split_names_and_numbers,
    trajectory,
)
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class TrajDP(DataProcedure):
    name = "Separate trajectory components"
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
        component_names = "XYZ"
        for trajectory_name in self.trajectory_names:
            source = trajectory(data, trajectory_name)
            values = as_columns(source.data)[:, :3]
            if self.filter_hz is not None:
                values = lowpass_missing(values, source.sample_rate_hz, self.filter_hz)
            for index in range(values.shape[1]):
                component = values[:, index].copy()
                if self.scale is not None:
                    component[component > self.scale] = np.nan
                add_scalar(
                    data,
                    source,
                    f"{source.name}F{component_names[index]}",
                    component,
                )
