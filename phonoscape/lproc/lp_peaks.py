from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.signal import filtfilt

from phonoscape.lproc._common import display_signal, extrema_indices, open_lproc_export
from phonoscape.lproc.protocol import (
    LabelProcedure,
    LabelUpdateResult,
    LProcConfigField,
)
from phonoscape.state import Label

SOURCE_ID = "LP_PEAKS"


@dataclass
class PeaksConfig:
    f_name: str = "<SCREEN>"
    slop: float = 0.15
    filter_window: int = 5


class PeaksLP(LabelProcedure):
    name = "Find extrema"
    configuration_description = (
        "Find all maxima or minima in the selection whose normalized height is "
        "close to the extremum nearest the click. <SCREEN> writes exports to the console."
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
            "slop",
            "Extremum tolerance",
            "number",
            0,
            1,
            description="Keep extrema within this normalized distance of the clicked extremum.",
        ),
        LProcConfigField(
            "filter_window", "Filter length", "integer", 5, 100, suffix=" samples"
        ),
    )

    def __init__(self, state):
        super().__init__(state)
        self.config = PeaksConfig()

    def get_default_label_color(self, context):
        return self.state.colors[context.spec.traj_name]

    def create_label(self, label, context=None):
        # MVIEW's menu-created label bypasses the extrema operation.
        if context is None:
            return super().create_label(label, context)

        signal = display_signal(self.state, context.spec)
        if signal is None:
            return LabelUpdateResult()

        head = max(0, int(np.floor(self.state.head_s * signal.sample_rate_hz)))
        tail = min(
            signal.values.size,
            int(np.floor(self.state.tail_s * signal.sample_rate_hz)) + 1,
        )
        selected = signal.values[head:tail]
        window = min(max(int(self.config.filter_window), 1), selected.size)
        pad_length = 3 * (window - 1)
        if selected.size <= pad_length or not np.all(np.isfinite(selected)):
            return LabelUpdateResult()

        filtered = filtfilt(
            np.ones(window) / window, [1.0], selected, padlen=pad_length
        )
        kind = "max" if "shift" in context.modifiers else "min"
        extrema = extrema_indices(filtered, kind)
        if extrema.size == 0:
            return LabelUpdateResult()

        clicked = min(
            max(
                int(np.floor(label.offset_s * signal.sample_rate_hz)) - head,
                0,
            ),
            selected.size - 1,
        )
        reference_idx = int(extrema[np.argmin(np.abs(extrema - clicked))])
        minimum = float(np.nanmin(selected))
        maximum = float(np.nanmax(selected))
        value_range = maximum - minimum
        if not np.isfinite(value_range) or value_range == 0:
            return LabelUpdateResult()

        target = float((selected[reference_idx] - minimum) / value_range)
        values = selected[extrema]
        percentages = (values - minimum) / value_range
        keep = np.abs(percentages - target) <= min(max(self.config.slop, 0.0), 1.0)

        created = []
        for index, value, percentage in zip(
            extrema[keep], values[keep], percentages[keep]
        ):
            created.append(
                Label(
                    name=signal.name,
                    offset_s=(head + int(index)) / signal.sample_rate_hz,
                    note=label.note,
                    color=label.color,
                    lproc_data={
                        "source": SOURCE_ID,
                        "value": float(value),
                        "percentage": float(percentage),
                        "target": target,
                        "kind": kind,
                    },
                )
            )
        return LabelUpdateResult(created_labels=created)

    def export_labels(self, labels, path: Path | None) -> None:
        with open_lproc_export(
            path, "SOURCE\tTRAJ\tOFFSET\tVALUE\tPERCNT\tTARGET\tTYPE\n"
        ) as file:
            for label in labels:
                data = label.lproc_data
                if isinstance(data, dict) and data.get("source") == SOURCE_ID:
                    file.write(
                        f"{self.state.selected_variable}\t{label.name}\t{label.offset_s * 1000.0:.1f}"
                        f"\t{data['value']:.1f}\t{data['percentage']:.2f}"
                        f"\t{data['target']:.2f}\t{data['kind']}\n"
                    )
                else:
                    file.write(
                        f"{self.state.selected_variable}\t{label.name}\t{label.offset_s * 1000.0:.1f}\tNaN\n"
                    )
