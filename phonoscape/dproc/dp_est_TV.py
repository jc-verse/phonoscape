from typing import Unpack

from phonoscape.dproc.protocol import DProcArgs, DataProcedure
from phonoscape.state import DatasetVariable


class EstTVDP(DataProcedure):
    name = "Estimated tract variables"
    arguments = ()

    def __init__(self) -> None:
        raise NotImplementedError(
            "EstTV requires the pretrained XRMB estimator and model weights, which are not included in PhonoScape"
        )

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        raise AssertionError("EstTVDP cannot be instantiated")
