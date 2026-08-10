from phonoscape.lproc.protocol import LabelProcedure


class ExtentsLP(LabelProcedure):
    name = "Measure extents"

    def __init__(self, state) -> None:
        raise NotImplementedError(
            "lp_extents requires labeling-procedure mouse-down, drag, and mouse-up callbacks, which PhonoScape does not expose"
        )
