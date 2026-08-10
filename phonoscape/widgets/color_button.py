import matplotlib.pyplot as plt
from matplotlib.colors import to_rgb

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QPushButton, QWidget

from ..state import Color


def _color_to_qcolor(color: Color) -> QColor:
    if isinstance(color, str):
        r, g, b = to_rgb(color)
        return QColor.fromRgbF(r, g, b)
    return QColor.fromRgbF(*color)


def _install_matplotlib_default_colors() -> None:
    colors = plt.rcParams["axes.prop_cycle"].by_key()["color"]
    for idx, color in enumerate(colors[:16]):
        QColorDialog.setCustomColor(idx, _color_to_qcolor(color))


class ColorButton(QPushButton):
    color_changed = Signal(object)

    def __init__(
        self,
        color: Color | None = None,
        parent: QWidget | None = None,
        dialog_title: str = "Select color",
    ) -> None:
        super().__init__("Select", parent)
        self._color: Color | None = None
        self._dialog_title = dialog_title
        self.setMinimumWidth(103)
        self.clicked.connect(self._select_color)
        if color is not None:
            self.set_color(color)

    @property
    def color(self) -> Color | None:
        return self._color

    def set_color(self, color: Color) -> None:
        self._color = color
        qcolor = _color_to_qcolor(color)
        r = qcolor.redF()
        g = qcolor.greenF()
        b = qcolor.blueF()

        # WCAG relative luminance, with sRGB linearization.
        def linearize(channel: float) -> float:
            if channel <= 0.03928:
                return channel / 12.92
            return ((channel + 0.055) / 1.055) ** 2.4

        luminance = (
            0.2126 * linearize(r) + 0.7152 * linearize(g) + 0.0722 * linearize(b)
        )
        text_color = "#000000" if luminance > 0.179 else "#ffffff"

        self.setText(qcolor.name().upper())
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {qcolor.name()};
                color: {text_color};
            }}
            QPushButton:disabled {{
                background-color: palette(button);
                color: palette(button-text);
            }}
            """)

    def clear_color(self) -> None:
        self._color = None
        self.setText("Select")
        self.setStyleSheet("")

    def set_dialog_title(self, title: str) -> None:
        self._dialog_title = title

    def _select_color(self) -> None:
        if self._color is None:
            return

        _install_matplotlib_default_colors()
        color = QColorDialog.getColor(
            _color_to_qcolor(self._color),
            self.window(),
            self._dialog_title,
            QColorDialog.ColorDialogOption.DontUseNativeDialog,
        )
        if not color.isValid():
            return

        selected = (color.redF(), color.greenF(), color.blueF())
        self.set_color(selected)
        self.color_changed.emit(selected)
