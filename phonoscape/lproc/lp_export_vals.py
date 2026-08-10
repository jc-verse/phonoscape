from phonoscape.lproc.protocol import LabelProcedure


class ExportValsLP(LabelProcedure):
    name = "Export values"

    def __init__(self, state) -> None:
        raise NotImplementedError(
            "lp_exportvals requires formant estimates, which are not implemented in PhonoScape"
        )
