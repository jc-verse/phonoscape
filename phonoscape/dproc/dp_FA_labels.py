from typing import Unpack

from phonoscape.dproc.protocol import DProcArgs, DataProcedure, DProcArgument
from phonoscape.state import DatasetVariable


class FALabelsDP(DataProcedure):
    name = "Forced-alignment labels"
    arguments = (DProcArgument("tier", default="WORDS"),)

    def __init__(self, tier: str = "WORDS") -> None:
        raise NotImplementedError(
            "FAlabels cannot be represented as a DPROC because datasets and DPROC return values intentionally do not carry labels"
        )

    def process(self, data: DatasetVariable, **kwargs: Unpack[DProcArgs]) -> None:
        raise AssertionError("FALabelsDP cannot be instantiated")
