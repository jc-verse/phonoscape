from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum, auto
from functools import wraps
from typing import Protocol, Any, Literal, TypedDict, Unpack, TypeAlias, Self

import numpy as np
from numpy.typing import NDArray

from ..state import DatasetVariable, Label

ConstructorArgument: TypeAlias = str | int | float


@dataclass(frozen=True)
class DProcArgument:
    """One declared constructor field, optionally accepting repeated values."""

    name: str
    kind: Literal["string", "integer", "number"] = "string"
    default: (
        ConstructorArgument
        | tuple[ConstructorArgument, ...]
        | None
    ) = None
    repeatable: bool = False
    minimum: int = 0
    maximum: int | None = None
    omittable: bool = False

    @property
    def required(self) -> bool:
        return (
            self.default is None and not self.repeatable and not self.omittable
        )

    def default_values(self) -> tuple[ConstructorArgument, ...]:
        if self.default is None:
            return ()
        if self.repeatable:
            if not isinstance(self.default, tuple):
                raise TypeError(
                    f"Repeatable DPROC argument {self.name!r} must declare tuple defaults"
                )
            return self.default
        if isinstance(self.default, tuple):
            raise TypeError(f"DPROC argument {self.name!r} cannot use tuple defaults")
        return (self.default,)


class DProcArgs(TypedDict):
    """Context passed to every data procedure as keyword arguments."""

    palate_trace: NDArray[np.float64] | None
    pharynx_trace: NDArray[np.float64] | None
    labels: Sequence[Label]


class DataProcedure(Protocol):
    name: str = "<Unnamed>"
    arguments: tuple[DProcArgument, ...] = ()
    constructor_arguments: tuple[Any, ...]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)

        # Every DPROC must describe its constructor fields so the configuration
        # dialog can build a typed form instead of accepting one free-form string.
        if "arguments" not in cls.__dict__:
            raise TypeError(
                f"{cls.__name__} must declare its DPROC constructor arguments"
            )
        if not isinstance(cls.arguments, tuple) or not all(
            isinstance(argument, DProcArgument) for argument in cls.arguments
        ):
            raise TypeError(
                f"{cls.__name__}.arguments must be a tuple of DProcArgument values"
            )
        original_init = cls.__init__

        # Keep the original positional arguments on each instance for dialog
        @wraps(original_init)
        def record_arguments(self: Self, *args: Any, **kwargs: Any) -> None:
            original_init(self, *args, **kwargs)
            self.constructor_arguments = tuple(args)

        cls.__init__ = record_arguments  # pyright: ignore[reportAssignmentType]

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
