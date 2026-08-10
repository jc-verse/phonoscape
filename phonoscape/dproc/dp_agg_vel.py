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


class AggVelDP(DataProcedure):
    name = "Aggregate velocity"
    arguments = (
        DProcArgument("trajectory_name", repeatable=True, minimum=1),
        DProcArgument("filter_hz", kind="number", omittable=True),
    )

    def __init__(self, *args: str | int | float) -> None:
        self.trajectory_names, numbers = split_names_and_numbers(args)
        if not self.trajectory_names:
            raise ValueError("At least one trajectory name is required")
        if len(numbers) > 1:
            raise ValueError("Expected at most one low-pass cutoff")
        self.filter_hz = numbers[0] if numbers else None

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        sources = [trajectory(data, name) for name in self.trajectory_names]
        dimensions = min(3, *(as_columns(source.data).shape[1] for source in sources))
        sample_rate_hz = sources[0].sample_rate_hz
        sample_count = sources[0].n_samples
        if any(source.sample_rate_hz != sample_rate_hz for source in sources):
            raise ValueError("Aggregate velocity trajectories must share a sample rate")
        if any(source.n_samples != sample_count for source in sources):
            raise ValueError(
                "Aggregate velocity trajectories must share a sample count"
            )
        values = []
        for source in sources:
            source_values = as_columns(source.data)[:, :dimensions]
            if self.filter_hz is not None:
                source_values = lowpass_missing(
                    source_values, source.sample_rate_hz, self.filter_hz
                )
            values.append(source_values)
        combined = np.concatenate(values, axis=1)
        velocity = central_velocity(combined, sample_rate_hz)
        add_scalar(data, sources[0], "AGGVEL", np.linalg.norm(velocity, axis=1))
