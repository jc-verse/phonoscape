from dataclasses import dataclass
from pathlib import Path
import re

from phonoscape.lproc._common import display_signal, nearest_extremum, open_lproc_export
from phonoscape.lproc.protocol import (
    LabelProcedure,
    LabelUpdateResult,
    LProcConfigField,
)
from phonoscape.state import Label

SOURCE_ID = "LP_SNAPEX"


@dataclass
class SnapExConfig:
    f_name: str = "<SCREEN>"
    constrain_to_selection: bool = False


class SnapExLP(LabelProcedure):
    name = "Find nearest extremum"
    configuration_description = (
        "Snap labels to the nearest local minimum, or maximum while Shift is held. "
        "<SCREEN> writes exports to the console."
    )
    configuration_fields = (
        LProcConfigField(
            "f_name",
            "Export destination",
            "path",
            path_filter="Label files (*.lab)",
            default_suffix=".lab",
        ),
        LProcConfigField(
            "constrain_to_selection", "Constrain search to selection", "boolean"
        ),
    )

    def __init__(self, state):
        super().__init__(state)
        self.config = SnapExConfig()

    def get_default_label_color(self, context):
        return self.state.colors[context.spec.traj_name]

    def create_label(self, label, context=None):
        if context is None:
            return super().create_label(label, context)

        signal = display_signal(self.state, context.spec)
        if signal is None:
            return LabelUpdateResult()
        kind = "max" if "shift" in context.modifiers else "min"
        bounds = (
            (self.state.head_s, self.state.tail_s)
            if self.config.constrain_to_selection
            else None
        )
        offset_s = nearest_extremum(
            signal.values, label.offset_s, signal.sample_rate_hz, kind, bounds
        )
        if offset_s is None:
            return LabelUpdateResult()

        return LabelUpdateResult(
            created_labels=[
                Label(
                    name=signal.name,
                    offset_s=offset_s,
                    note=label.note,
                    color=label.color,
                    lproc_data={
                        "source": SOURCE_ID,
                        "kind": kind,
                        "spec": context.spec,
                    },
                )
            ]
        )

    def move_label(self, label_idx, offset_s, context):
        label = self.state.labels[label_idx]
        data = label.lproc_data
        if not isinstance(data, dict) or data.get("source") != SOURCE_ID:
            return self.edit_label(label_idx, offset_s=offset_s)
        signal = display_signal(self.state, data.get("spec"))
        if signal is None:
            return self.edit_label(label_idx, offset_s=offset_s)
        bounds = (
            (self.state.head_s, self.state.tail_s)
            if self.config.constrain_to_selection
            else None
        )
        snapped = nearest_extremum(
            signal.values,
            offset_s,
            signal.sample_rate_hz,
            data.get("kind", "min"),
            bounds,
        )
        return self.edit_label(
            label_idx, offset_s=offset_s if snapped is None else snapped
        )

    def export_labels(self, labels, path: Path | None) -> None:
        with open_lproc_export(path, "SOURCE\tTRAJ\tTYPE\tOFFSET\n") as file:
            for label in labels:
                data = label.lproc_data
                kind = (
                    data.get("kind", "*")
                    if isinstance(data, dict) and data.get("source") == SOURCE_ID
                    else "*"
                )
                file.write(
                    f"{self.state.selected_variable}\t{label.name}\t{kind}\t{label.offset_s * 1000.0:.1f}\n"
                )

    def import_labels(self, path: Path) -> LabelUpdateResult:
        with path.open("r", encoding="utf-8", newline=None) as file:
            lines = file.read().splitlines()
        if not lines or re.findall(r"\w+", lines[0])[:2] != ["SOURCE", "TRAJ"]:
            raise ValueError("unrecognized format")

        labels = []
        for line in lines[1:]:
            fields = line.split("\t")
            if len(fields) < 4:
                continue
            labels.append(
                Label(
                    name=fields[1],
                    offset_s=float(fields[3]) / 1000.0,
                    note="",
                    color="red",
                )
            )
        return LabelUpdateResult(created_labels=labels)
