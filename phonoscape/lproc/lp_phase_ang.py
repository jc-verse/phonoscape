from dataclasses import dataclass
from pathlib import Path
import math

import matplotlib.pyplot as plt
import numpy as np

from phonoscape.lproc._common import (
    display_signal,
    nearest_extremum,
    normalized,
    open_lproc_export,
)
from phonoscape.lproc.protocol import (
    LabelProcedure,
    LabelUpdateResult,
    LProcConfigField,
)
from phonoscape.state import Label, SpatialTrajDisplay

SOURCE_ID = "LP_PHASEANG"


@dataclass
class PhaseAngConfig:
    f_name: str = "<SCREEN>"
    plot_on_export: bool = True


class PhaseAngLP(LabelProcedure):
    name = "Phase angles"
    configuration_description = (
        "Measure phase within a cycle bracketed by matching first and last labels. "
        "<SCREEN> writes exports to the console."
    )
    configuration_fields = (
        LProcConfigField(
            "f_name",
            "Export destination",
            "path",
            path_filter="TSV files (*.tsv)",
            default_suffix=".tsv",
        ),
        LProcConfigField("plot_on_export", "Make phase plot on export", "boolean"),
    )

    def __init__(self, state):
        super().__init__(state)
        self.config = PhaseAngConfig()

    def get_default_label_color(self, context):
        return self.state.colors[context.spec.traj_name]

    def create_label(self, label, context=None):
        if context is None:
            return super().create_label(label, context)
        signal = display_signal(self.state, context.spec)
        if signal is None:
            return LabelUpdateResult()

        offset_s = label.offset_s
        if signal.sample_rate_hz <= 2000 and _has_control(context.modifiers):
            velocity = np.abs(np.gradient(signal.values))
            snapped = nearest_extremum(velocity, offset_s, signal.sample_rate_hz, "min")
            if snapped is not None:
                offset_s = snapped

        return LabelUpdateResult(
            created_labels=[
                Label(
                    name=signal.name,
                    offset_s=offset_s,
                    note=label.note,
                    color=label.color,
                    lproc_data={"source": SOURCE_ID, "spec": context.spec},
                )
            ]
        )

    def move_label(self, label_idx, offset_s, context):
        if not _has_control(context.modifiers):
            return self.edit_label(label_idx, offset_s=offset_s)
        label = self.state.labels[label_idx]
        data = label.lproc_data
        if not isinstance(data, dict) or data.get("source") != SOURCE_ID:
            return self.edit_label(label_idx, offset_s=offset_s)
        signal = display_signal(self.state, data.get("spec"))
        if signal is None or signal.values.size < 3 or signal.sample_rate_hz > 2000:
            return self.edit_label(label_idx, offset_s=offset_s)
        velocity = np.abs(np.gradient(signal.values))
        snapped = nearest_extremum(velocity, offset_s, signal.sample_rate_hz, "min")
        return self.edit_label(
            label_idx, offset_s=offset_s if snapped is None else snapped
        )

    def import_labels(self, path: Path) -> LabelUpdateResult:
        raise NotImplementedError("label import is not supported for lp_PhaseAng")

    def export_labels(self, labels, path: Path | None) -> None:
        ordered = sorted(labels, key=lambda label: label.offset_s)
        phase = self._phase_values(ordered)
        jaw = self.state.selected_value.trajectories.get("JAW")

        with open_lproc_export(
            path, "SOURCE\tTRAJ\tOFFSET\tDUR\tANGLE\tJAWz\n"
        ) as file:
            for index, label in enumerate(ordered):
                duration, angle = (
                    phase[index] if phase is not None else (math.nan, math.nan)
                )
                jaw_z = math.nan
                if phase is not None and jaw is not None:
                    data = np.asarray(jaw.data, dtype=float)
                    if data.ndim > 1 and data.shape[1] >= 3 and data.size:
                        sample = min(
                            max(
                                int(math.floor(label.offset_s * jaw.sample_rate_hz)), 0
                            ),
                            data.shape[0] - 1,
                        )
                        jaw_z = float(data[sample, 2])
                file.write(
                    f"{self.state.selected_variable}\t{label.name}\t{label.offset_s * 1000.0:.1f}"
                    f"\t{_number(duration * 1000.0)}\t{_number(angle)}\t{_number(jaw_z)}\n"
                )

    def _phase_values(self, labels: list[Label]):
        if len(labels) < 3 or labels[0].name != labels[-1].name:
            return None
        data = labels[0].lproc_data
        if not isinstance(data, dict) or data.get("source") != SOURCE_ID:
            return None
        spec = data.get("spec")
        if spec is None:
            return None
        if isinstance(spec, SpatialTrajDisplay) and len(spec.components) > 1:
            return None
        signal = display_signal(self.state, spec)
        if signal is None or signal.sample_rate_hz > 2000:
            return None

        first = labels[0].offset_s
        last = labels[-1].offset_s
        if last <= first:
            return None
        head = max(0, int(math.floor(first * signal.sample_rate_hz)))
        tail = min(
            signal.values.size - 1,
            int(math.floor(last * signal.sample_rate_hz)),
        )
        movement = np.asarray(signal.values[head : tail + 1], dtype=float)
        if movement.size < 3 or not np.all(np.isfinite(movement)):
            return None
        velocity = np.gradient(signal.values)
        velocity = np.asarray(velocity[head : tail + 1], dtype=float)
        movement = normalized(movement)
        midpoint = int(math.ceil(velocity.size / 2.0))
        opening = _normalize_half(velocity, 0, midpoint)
        closing = _normalize_half(velocity, max(0, midpoint - 1), velocity.size)

        values: list[tuple[float, float]] = []
        duration = last - first
        for index, label in enumerate(labels):
            elapsed = label.offset_s - first
            if index == 0:
                angle = 0.0
            elif index == len(labels) - 1:
                angle = 360.0
            else:
                sample = min(
                    max(
                        int(math.floor(label.offset_s * signal.sample_rate_hz)) - head,
                        0,
                    ),
                    movement.size - 1,
                )
                if elapsed / duration <= 0.5:
                    angle = -math.degrees(math.atan2(opening[sample], movement[sample]))
                else:
                    angle = 360.0 - math.degrees(
                        math.atan2(closing[sample], movement[sample])
                    )
            values.append((elapsed, angle))

        if self.config.plot_on_export:
            self._plot_phase(labels, movement, opening, closing, values)
        return values

    def _plot_phase(self, labels, movement, opening, closing, phase):
        figure, ax = plt.subplots()
        ax.plot(opening, movement, "k-", label="Opening")
        ax.plot(closing, movement, "k--", label="Closing")
        for label, (_, angle) in zip(labels[1:-1], phase[1:-1]):
            fraction = (label.offset_s - labels[0].offset_s) / (
                labels[-1].offset_s - labels[0].offset_s
            )
            index = min(
                max(int(math.floor(fraction * (movement.size - 1))), 0),
                movement.size - 1,
            )
            x = opening[index] if fraction <= 0.5 else closing[index]
            ax.plot(
                [0, x],
                [0, movement[index]],
                marker="o",
                label=f"{label.name} ({angle:.1f}°)",
            )
        ax.axis("equal")
        ax.grid(True)
        ax.set_title(self.state.selected_variable)
        ax.set_xlabel(f"Velocity ({labels[0].name})")
        ax.set_ylabel(f"Displacement ({labels[0].name})")
        ax.legend()
        figure.show()


def _has_control(modifiers: set[str]) -> bool:
    return bool({"control", "ctrl"} & modifiers)


def _normalize_half(values, start: int, stop: int):
    scale = float(np.nanmax(np.abs(values[start:stop])))
    return values.copy() if not np.isfinite(scale) or scale == 0 else values / scale


def _number(value: float) -> str:
    return "NaN" if not np.isfinite(value) else f"{value:.1f}"
