from collections.abc import Sequence
from typing import Protocol, Any, TypedDict, Unpack

import numpy as np
from numpy.typing import NDArray

from ..state import DatasetVariable, Label


class DProcArgs(TypedDict):
    """Context passed to every data procedure as keyword arguments."""

    palate_trace: NDArray[np.float64] | None
    pharynx_trace: NDArray[np.float64] | None
    labels: Sequence[Label]


class DataProcedure(Protocol):
    name: str = "<Unnamed>"

    def __init__(self, *args: Any) -> None:
        """
        Arguments can be passed in the command line:

        `--dproc <procedure_name> <arg1> <arg2> ...`
        """
        ...

    def process(
        self,
        data: DatasetVariable,
        **kwargs: Unpack[DProcArgs],
    ) -> None:
        """Preprocess the selected variable.

        Implementations may mutate ``data.trajectories`` in place. Procedure
        configuration belongs in the constructor; the common MVIEW context is
        always provided as typed keyword arguments.
        """

        return None
