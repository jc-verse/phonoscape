from typing import Protocol, Unpack, TypedDict, Any, Literal, TypeAlias
from enum import Enum, auto
from dataclasses import dataclass, field, is_dataclass, replace
from pathlib import Path
import re

from matplotlib.artist import Artist
from matplotlib.axes import Axes

from ..state import Color, Label, WindowState, TrajDisplay


class LPWindowState:
    """
    An immutable view of the current window state, with only certain properties
    exposed to the label procedure.
    The labeling procedure can still access the full state, but it's strongly
    discouraged.
    """

    def __init__(self, state: WindowState):
        self._state = state

    @property
    def selected_value(self):
        return self._state.selected_value

    @property
    def selected_variable(self):
        return self._state.selected_variable

    @property
    def cursor_s(self):
        return self._state.cursor_s

    @property
    def head_s(self):
        return self._state.head_s

    @property
    def tail_s(self):
        return self._state.tail_s

    @property
    def temporal_displays(self):
        return tuple(self._state.temporal_disp_specs)

    @property
    def colors(self):
        return self._state.colors

    @property
    def labels(self):
        return tuple(self._state.labels)


class ConfigureResult(Enum):
    CANCELLED = auto()
    APPLIED = auto()
    APPLIED_AND_REPLOT = auto()
    APPLIED_AND_INVOKE = auto()


@dataclass(frozen=True)
class LabelExportTarget:
    """A configured export destination; ``None`` means standard output."""

    path: Path | None


LProcConfigValue: TypeAlias = str | int | float | bool | Color


@dataclass(frozen=True)
class LProcConfigField:
    """A UI-independent declaration for one runtime LPROC setting."""

    key: str
    label: str
    kind: Literal["string", "integer", "number", "boolean", "choice", "color", "path"]
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    decimals: int = 4
    choices: tuple[str, ...] = ()
    suffix: str = ""
    description: str = ""
    path_mode: Literal["open", "save", "directory"] = "save"
    path_filter: str = "All files (*)"
    default_suffix: str = ""

    def __post_init__(self) -> None:
        valid_kinds = {
            "string",
            "integer",
            "number",
            "boolean",
            "choice",
            "color",
            "path",
        }
        if not self.key or not self.label:
            raise ValueError("LPROC configuration fields require a key and label")
        if self.kind not in valid_kinds:
            raise ValueError(f"unrecognized LPROC setting kind {self.kind!r}")
        if self.minimum is not None and self.maximum is not None:
            if self.minimum > self.maximum:
                raise ValueError(f"invalid range for LPROC setting {self.key!r}")
        if self.step is not None and self.step <= 0:
            raise ValueError(f"step for LPROC setting {self.key!r} must be positive")
        if self.decimals < 0:
            raise ValueError(
                f"decimal places for LPROC setting {self.key!r} cannot be negative"
            )
        if self.kind == "choice" and not self.choices:
            raise ValueError(f"choice setting {self.key!r} must declare choices")
        if self.default_suffix and not self.default_suffix.startswith("."):
            raise ValueError(
                f"default suffix for LPROC setting {self.key!r} must start with a dot"
            )


@dataclass
class RenderedLabel:
    artists: list[Artist]
    hit_test_artists: list[Artist]


@dataclass
class LabelUpdateResult:
    # Will be added to the end of the label list
    created_labels: list[Label] = field(default_factory=list)
    # Indices in the **original** label list
    deleted_labels: list[int] = field(default_factory=list)
    # Indices in the **original** label list
    edited_labels: dict[int, Label] = field(default_factory=dict)


# Exactly the same as Label
class LabelEdit(TypedDict, total=False):
    name: str
    offset_s: float
    note: str
    color: Color
    lproc_data: Any


@dataclass
class LabelPlotContext:
    ax: Axes
    ax_index: int
    spec: TrajDisplay

    def plot_default(self, label: Label) -> RenderedLabel:
        artist = self.ax.axvline(
            label.offset_s,
            color=label.color,
            linewidth=0.8,
            zorder=999,
            clip_on=True,
        )
        artists: list[Artist] = [artist]
        # Only plot label for framing and first real data trajectory
        if self.ax_index == 0 or self.ax_index == 1:
            text = self.ax.text(
                label.offset_s,
                0.98,
                label.name,
                ha="left",
                va="top",
                color=label.color,
                zorder=999,
                clip_on=False,
                transform=self.ax.get_xaxis_transform(),
            )
            artists.append(text)
        return RenderedLabel(artists=artists, hit_test_artists=[artist])


@dataclass
class ClickContext:
    ax: Axes
    ax_index: int
    spec: TrajDisplay
    modifiers: set[str]
    button: int


_MVIEW_IMPORT_ROW_RE = re.compile(r"(\w*)\s+([0-9.]+)")
_MVIEW_IMPORT_HEADER_RE = re.compile(r"(\w+)")


class LabelProcedure(Protocol):
    name: str = "<Unnamed>"
    configuration_description: str = ""
    configuration_fields: tuple[LProcConfigField, ...] = ()
    state: LPWindowState

    def __init__(self, state: LPWindowState) -> None:
        self.state = state

    def get_configuration(self) -> dict[str, LProcConfigValue]:
        """Return current values for the core-owned configuration dialog."""
        if not self.configuration_fields:
            return {}
        config = getattr(self, "config", None)
        if config is None:
            raise TypeError(
                f"{type(self).__name__} declares configuration fields but has no config object"
            )
        return {
            specification.key: getattr(config, specification.key)
            for specification in self.configuration_fields
        }

    def apply_configuration(
        self, values: dict[str, LProcConfigValue]
    ) -> ConfigureResult:
        """Atomically apply values after the core has parsed the complete form."""
        config = getattr(self, "config", None)
        if config is None or not is_dataclass(config):
            raise TypeError(
                f"{type(self).__name__} must override apply_configuration or use a dataclass config"
            )
        self.config = replace(config, **values)
        return ConfigureResult.APPLIED

    def get_export_target(self) -> LabelExportTarget | None:
        """Return a configured destination, or None to ask the user each time."""
        if not any(field.key == "f_name" for field in self.configuration_fields):
            return None
        value = self.get_configuration().get("f_name")
        if not isinstance(value, str):
            raise TypeError("configured export filename must be a string")
        value = value.strip()
        if not value or value == "<SCREEN>":
            return LabelExportTarget(path=None)
        return LabelExportTarget(path=Path(value))

    def plot_label(self, label: Label, context: LabelPlotContext) -> RenderedLabel:
        return context.plot_default(label)

    def get_default_label_color(self, context: ClickContext) -> Color | None:
        return None

    def create_label(
        self, label: Label, context: ClickContext | None = None
    ) -> LabelUpdateResult:
        return LabelUpdateResult(created_labels=[label])

    def edit_label(
        self, label_idx: int, **kwargs: Unpack[LabelEdit]
    ) -> LabelUpdateResult:
        old_label = self.state.labels[label_idx]
        new_label = Label(**{**vars(old_label), **kwargs})
        return LabelUpdateResult(edited_labels={label_idx: new_label})

    def move_label(
        self, label_idx: int, offset_s: float, context: ClickContext
    ) -> LabelUpdateResult:
        """Handle an interactive label drag, including its current modifiers."""
        return self.edit_label(label_idx, offset_s=offset_s)

    def delete_labels(self, labels: list[int]) -> LabelUpdateResult:
        return LabelUpdateResult(deleted_labels=labels)

    def on_clear_labels(self) -> None:
        """
        Cleanup handler when all labels are cleared. This is called **before**
        the labels are actually cleared from the state, so the procedure can still
        access the labels if needed. It does not return anything, so it cannot
        prevent the clearing of labels.
        """
        pass

    def import_labels(self, path: Path) -> LabelUpdateResult:
        with path.open("r", encoding="utf-8", newline=None) as f:
            lines = f.read().splitlines()

        # MVIEW expects lines{1}; an empty file falls into the catch branch.
        header_tokens = _MVIEW_IMPORT_HEADER_RE.findall(lines[0])
        if (
            len(header_tokens) < 2
            or header_tokens[0] != "LABEL"
            or header_tokens[1] != "OFFSET"
        ):
            raise ValueError("unrecognized format")

        imported_labels: list[Label] = []

        for line in lines[1:]:
            match = _MVIEW_IMPORT_ROW_RE.search(line)
            if match is None:
                continue

            name = match.group(1)
            offset_ms_text = match.group(2)
            offset_ms = float(offset_ms_text)
            offset_s = offset_ms / 1000.0

            # MVIEW import sets HOOK = [], i.e. it does not preserve NOTE.
            imported_labels.append(
                Label(name=name, offset_s=offset_s, note="", color="red")
            )

        return LabelUpdateResult(created_labels=imported_labels)

    def export_labels(self, labels: list[Label], path: Path | None) -> None:
        if path is None:
            print("LABEL\tOFFSET\tNOTE")
            for label in labels:
                print(f"{label.name}\t{label.offset_s * 1000.0:.1f}\t{label.note}")
            return
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("LABEL\tOFFSET\tNOTE\n")
            for label in labels:
                f.write(f"{label.name}\t{label.offset_s * 1000.0:.1f}\t{label.note}\n")
