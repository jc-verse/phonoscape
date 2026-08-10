from typing import Unpack

import numpy as np

from phonoscape.dproc._common import add_scalar, as_columns, trajectory
from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class LipApertureDP(DataProcedure):
    name = "Lip aperture"
    arguments = (
        DProcArgument("upper_lip", default="UL"),
        DProcArgument("lower_lip", default="LL"),
        DProcArgument("output", default="LA"),
    )

    def __init__(
        self, upper_lip: str = "UL", lower_lip: str = "LL", output: str = "LA"
    ) -> None:
        self.upper_lip = upper_lip
        self.lower_lip = lower_lip
        self.output = output

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        upper = trajectory(data, self.upper_lip)
        lower = trajectory(data, self.lower_lip)
        upper_values = as_columns(upper.data)
        lower_values = as_columns(lower.data)
        dimensions = min(3, upper_values.shape[1], lower_values.shape[1])
        if dimensions == 3:
            lower_z = lower_values[:, 2]
            if np.ptp(lower_z) < 1 and np.nanmin(lower_z) > 0:
                dimensions = 2
        values = np.linalg.norm(
            upper_values[:, :dimensions] - lower_values[:, :dimensions], axis=1
        )
        add_scalar(data, upper, self.output, values)
