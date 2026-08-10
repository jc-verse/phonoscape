from collections.abc import Sequence
from typing import Unpack

from phonoscape.dproc._common import as_columns
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class FlipDP(DataProcedure):
    name = "Flip dimensions"
    arguments = (
        DProcArgument("sensor", repeatable=True),
        DProcArgument(
            "dimension", kind="integer", default=(3,), repeatable=True, minimum=1
        ),
    )

    def __init__(self, *args: str | int | Sequence[str] | Sequence[int]) -> None:
        sensors: list[str] = []
        dimensions: list[int] = []
        for arg in args:
            if isinstance(arg, str):
                sensors.append(arg.upper())
            elif isinstance(arg, int) and not isinstance(arg, bool):
                dimensions.append(arg)
            else:
                for value in arg:
                    if isinstance(value, str):
                        sensors.append(value.upper())
                    elif isinstance(value, int) and not isinstance(value, bool):
                        dimensions.append(value)
                    else:
                        raise TypeError(f"Invalid flip argument {value!r}")
        self.sensors = frozenset(sensors)
        self.dimensions = tuple(dimensions or (3,))
        if any(dimension < 1 for dimension in self.dimensions):
            raise ValueError("Dimensions use MATLAB-style one-based indices")

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        for traj in data.trajectories.values():
            values = as_columns(traj.data)
            if values.shape[1] < 2 or self.sensors and traj.name not in self.sensors:
                continue
            for dimension in self.dimensions:
                if dimension > values.shape[1]:
                    raise ValueError(
                        f"Trajectory {traj.name!r} has no dimension {dimension}"
                    )
                values[:, dimension - 1] *= -1
