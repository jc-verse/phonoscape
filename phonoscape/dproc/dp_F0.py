from typing import Unpack

from phonoscape.dproc.protocol import DProcArgs, DataProcedure
from phonoscape.state import DatasetVariable


class F0DP(DataProcedure):
    name = "F0"
    arguments = ()

    def __init__(self) -> None:
        raise NotImplementedError(
            "F0 estimation is not part of the DPROC port; it requires an auxiliary pitch-estimation implementation"
        )

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        raise AssertionError("F0DP cannot be instantiated")
