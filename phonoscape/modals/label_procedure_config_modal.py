from collections.abc import Callable
from math import isfinite
from pathlib import Path
from typing import cast

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..lproc.protocol import (
    ConfigureResult,
    LabelProcedure,
    LProcConfigField,
    LProcConfigValue,
)
from ..state import Color
from ..widgets.color_button import ColorButton

FieldReader = Callable[[], LProcConfigValue]


def _set_help(widget: QWidget, specification: LProcConfigField) -> None:
    if specification.description:
        widget.setToolTip(specification.description)


def _path_input(
    parent: QWidget, specification: LProcConfigField, value: object
) -> tuple[QWidget, FieldReader]:
    container = QWidget(parent)
    layout = QHBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    field = QLineEdit(str(value), container)
    browse = QPushButton("Browse...", container)
    layout.addWidget(field, stretch=1)
    layout.addWidget(browse)

    def choose_path() -> None:
        current = field.text().strip()
        if current == "<SCREEN>":
            current = ""
        if specification.path_mode == "open":
            selected, _ = QFileDialog.getOpenFileName(
                container, specification.label, current, specification.path_filter
            )
        elif specification.path_mode == "directory":
            selected = QFileDialog.getExistingDirectory(
                container, specification.label, current
            )
        else:
            selected, _ = QFileDialog.getSaveFileName(
                container, specification.label, current, specification.path_filter
            )
        if selected:
            field.setText(selected)

    browse.clicked.connect(choose_path)

    def read_path() -> str:
        selected = field.text().strip()
        if (
            selected
            and selected != "<SCREEN>"
            and specification.default_suffix
            and not Path(selected).suffix
        ):
            selected += specification.default_suffix
        return selected

    return container, read_path


def _make_input(
    parent: QWidget, specification: LProcConfigField, value: LProcConfigValue
) -> tuple[QWidget, FieldReader]:
    if specification.kind == "boolean":
        if not isinstance(value, bool):
            raise TypeError(f"{specification.key} must initially be a boolean")
        widget = QCheckBox(parent)
        widget.setChecked(value)
        reader: FieldReader = widget.isChecked
    elif specification.kind == "integer":
        if not isinstance(value, int) or isinstance(value, bool):
            raise TypeError(f"{specification.key} must initially be an integer")
        widget = QSpinBox(parent)
        widget.setRange(
            int(specification.minimum if specification.minimum is not None else -1e9),
            int(specification.maximum if specification.maximum is not None else 1e9),
        )
        if not widget.minimum() <= value <= widget.maximum():
            raise ValueError(f"initial {specification.key} is outside its range")
        widget.setValue(value)
        widget.setSingleStep(int(specification.step or 1))
        widget.setSuffix(specification.suffix)
        reader = widget.value
    elif specification.kind == "number":
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise TypeError(f"{specification.key} must initially be a number")
        if not isfinite(value):
            raise ValueError(f"initial {specification.key} must be finite")
        widget = QDoubleSpinBox(parent)
        widget.setDecimals(specification.decimals)
        widget.setRange(
            specification.minimum if specification.minimum is not None else -1e100,
            specification.maximum if specification.maximum is not None else 1e100,
        )
        if not widget.minimum() <= value <= widget.maximum():
            raise ValueError(f"initial {specification.key} is outside its range")
        widget.setValue(float(value))
        widget.setSingleStep(specification.step or 0.01)
        widget.setSuffix(specification.suffix)
        reader = widget.value
    elif specification.kind == "choice":
        if not isinstance(value, str) or value not in specification.choices:
            raise TypeError(
                f"{specification.key} must initially be one of {specification.choices}"
            )
        widget = QComboBox(parent)
        widget.addItems(specification.choices)
        widget.setCurrentText(value)
        reader = widget.currentText
    elif specification.kind == "color":
        widget = ColorButton(
            cast(Color, value), parent, f"Select {specification.label.lower()}"
        )

        def read_color() -> LProcConfigValue:
            if widget.color is None:
                raise ValueError(f"{specification.label} is required")
            return widget.color

        reader = read_color
    elif specification.kind == "path":
        widget, reader = _path_input(parent, specification, value)
    else:
        if not isinstance(value, str):
            raise TypeError(f"{specification.key} must initially be a string")
        widget = QLineEdit(value, parent)
        reader = lambda: widget.text()
    _set_help(widget, specification)
    return widget, reader


def configure_label_procedure(
    parent: QWidget, procedure: LabelProcedure
) -> ConfigureResult:
    """Show a transactional core-owned form for an LPROC instance."""
    specifications = procedure.configuration_fields
    if not specifications:
        return ConfigureResult.APPLIED

    try:
        current = procedure.get_configuration()
        expected = {specification.key for specification in specifications}
        if len(expected) != len(specifications):
            raise ValueError("configuration_fields contains duplicate keys")
        if set(current) != expected:
            raise ValueError(
                "get_configuration() keys must exactly match configuration_fields"
            )
    except Exception as exc:
        QMessageBox.critical(parent, "Invalid label procedure configuration", str(exc))
        return ConfigureResult.CANCELLED

    dialog = QDialog(parent)
    dialog.setWindowTitle(f"Configure {procedure.name}")
    dialog.setModal(True)
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    outer = QVBoxLayout(dialog)
    outer.setContentsMargins(12, 12, 12, 12)
    outer.setSpacing(12)
    if procedure.configuration_description:
        description = QLabel(procedure.configuration_description, dialog)
        description.setWordWrap(True)
        outer.addWidget(description)
    form = QFormLayout()
    form.setHorizontalSpacing(8)
    form.setVerticalSpacing(8)
    outer.addLayout(form)

    readers: dict[str, FieldReader] = {}
    try:
        for specification in specifications:
            widget, reader = _make_input(
                dialog, specification, current[specification.key]
            )
            form.addRow(f"{specification.label}:", widget)
            readers[specification.key] = reader
    except Exception as exc:
        QMessageBox.critical(dialog, "Invalid label procedure configuration", str(exc))
        dialog.deleteLater()
        return ConfigureResult.CANCELLED

    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        parent=dialog,
    )
    outer.addWidget(buttons)
    result = ConfigureResult.CANCELLED

    def apply() -> None:
        nonlocal result
        try:
            values = {key: reader() for key, reader in readers.items()}
            result = procedure.apply_configuration(values)
            if not isinstance(result, ConfigureResult):
                raise TypeError("apply_configuration() must return ConfigureResult")
        except (TypeError, ValueError) as exc:
            QMessageBox.critical(dialog, "Invalid configuration", str(exc))
            return
        dialog.accept()

    buttons.accepted.connect(apply)
    buttons.rejected.connect(dialog.reject)
    dialog.setMinimumWidth(430)
    dialog.exec()
    return result
