from functools import wraps
from typing import Protocol, Any, Self

# TODO: this kind of borrowing is ugly
from ..dproc.protocol import DProcArgument


class PlottingProcedure(Protocol):
    name: str = "<Unnamed>"
    arguments: tuple[DProcArgument, ...] = ()
    constructor_arguments: tuple[Any, ...]

    def __init_subclass__(cls, **kwargs: Any) -> None:
        super().__init_subclass__(**kwargs)

        # Every PPROC must describe its constructor fields so the configuration
        # dialog can build a typed form instead of accepting one free-form string.
        if "arguments" not in cls.__dict__:
            raise TypeError(
                f"{cls.__name__} must declare its PPROC constructor arguments"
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

        cls.__init__ = record_arguments

    def __init__(self, *args: Any) -> None:
        """
        Arguments can be passed in the command line:

        `--pproc <procedure_name> <arg1> <arg2> ...`
        """
        ...
