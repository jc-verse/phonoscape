from typing import Unpack

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class SubtractJawDP(DataProcedure):
    name = "Subtract jaw"
    arguments = (
        DProcArgument("trajectory_name", default=("JAW", "TT", "LL"), repeatable=True),
    )

    def __init__(self, *trajectory_names: str) -> None:
        self.trajectory_names = tuple(trajectory_names) or ("JAW", "TT", "LL")

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        jaw_name, *target_names = self.trajectory_names
        jaw = trajectory(data, jaw_name)
        jaw_values = as_columns(jaw.data)
        component = 2 if jaw_values.shape[1] >= 3 else 1
        component_name = "Z" if component == 2 else "Y"
        for target_name in target_names:
            target = trajectory(data, target_name)
            target_values = as_columns(target.data)
            if target_values.shape[1] <= component:
                raise ValueError(f"Trajectory {target.name!r} lacks {component_name}")
            add_scalar(
                data,
                target,
                f"{target.name}{component_name}sub{jaw.name}",
                target_values[:, component] - jaw_values[:, component],
            )
