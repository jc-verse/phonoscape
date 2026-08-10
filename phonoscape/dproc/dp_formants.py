from typing import Unpack

from phonoscape.dproc.protocol import DProcArgs, DataProcedure
from phonoscape.state import DatasetVariable


class FormantsDP(DataProcedure):
    name = "Formants"
    arguments = ()

    def __init__(self) -> None:
        raise NotImplementedError(
            "Formant estimation is not part of the DPROC port; it requires an auxiliary formant-tracking implementation"
        )

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        raise AssertionError("FormantsDP cannot be instantiated")
