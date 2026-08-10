from math import isfinite
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from ..menu.data_menu import DataMenu

from ..data.parse import import_proc_ctor
from ..dproc.protocol import (
    ConstructorArgument,
    DataProcedure,
    DProcArgument,
)


def _matches_kind(value: object, kind: str) -> bool:
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _initial_values(
    specifications: tuple[DProcArgument, ...], current: tuple[object, ...]
) -> list[list[object]]:
    remaining = list(current)
    result: list[list[object]] = []
    for specification in specifications:
        values: list[object] = []
        if specification.repeatable:
            while (
                remaining
                and _matches_kind(remaining[0], specification.kind)
                and (
                    specification.maximum is None or len(values) < specification.maximum
                )
            ):
                values.append(remaining.pop(0))
            if not values:
                values.extend(specification.default_values())
            while len(values) < max(1, specification.minimum):
                values.append("")
        elif remaining:
            values.append(remaining.pop(0))
        else:
            defaults = specification.default_values()
            values.append(defaults[0] if defaults else "")
        result.append(values)
    if remaining:
        raise ValueError(
            "The current constructor arguments do not match the procedure's declared fields"
        )
    return result


def _parse_field(specification: DProcArgument, text: str) -> ConstructorArgument:
    if specification.kind == "string":
        return text
    if specification.kind == "integer":
        try:
            return int(text)
        except ValueError:
            raise ValueError(f"{specification.name} must be an integer") from None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{specification.name} must be a finite number") from None
    if not isfinite(value):
        raise ValueError(f"{specification.name} must be a finite number")
    return value


def prompt_for_arguments(
    parent: QWidget, dproc_ctor: type[DataProcedure], current: tuple[object, ...] = ()
) -> tuple[ConstructorArgument, ...] | None:
    specifications = dproc_ctor.arguments
    if not specifications:
        return ()

    argument_dialog = QDialog(parent)
    argument_dialog.setWindowTitle(f"Arguments for {dproc_ctor.__name__}")
    argument_dialog.setModal(True)
    argument_dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    layout = QVBoxLayout(argument_dialog)
    form = QFormLayout()
    layout.addLayout(form)

    try:
        values_by_field = _initial_values(specifications, current)
    except ValueError as exc:
        QMessageBox.critical(parent, "Invalid constructor declaration", str(exc))
        return None

    inputs: list[tuple[DProcArgument, list[QLineEdit]]] = []
    for specification, values in zip(specifications, values_by_field):
        field_container = QWidget(argument_dialog)
        field_layout = QVBoxLayout(field_container)
        field_layout.setContentsMargins(0, 0, 0, 0)
        field_layout.setSpacing(4)
        fields: list[QLineEdit] = []

        def add_field(
            value: object = "",
            *,
            fields: list[QLineEdit] = fields,
            field_layout: QVBoxLayout = field_layout,
            specification: DProcArgument = specification,
        ) -> None:
            if (
                specification.maximum is not None
                and len(fields) >= specification.maximum
            ):
                return
            field = QLineEdit(str(value), field_container)
            fields.append(field)
            field_layout.insertWidget(len(fields) - 1, field)

        for value in values:
            add_field(value)
        if specification.repeatable:
            add_field_button = QPushButton(f"Add {specification.name}", field_container)
            add_field_button.clicked.connect(
                lambda _checked=False, add_field=add_field: add_field()
            )
            field_layout.addWidget(add_field_button)
        form.addRow(f"{specification.name}:", field_container)
        inputs.append((specification, fields))

    buttons = QDialogButtonBox(
        QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel,
        parent=argument_dialog,
    )
    buttons.accepted.connect(argument_dialog.accept)
    buttons.rejected.connect(argument_dialog.reject)
    layout.addWidget(buttons)
    while argument_dialog.exec() == QDialog.DialogCode.Accepted:
        result: list[ConstructorArgument] = []
        omitted_field: str | None = None
        try:
            for specification, fields in inputs:
                field_values = [
                    _parse_field(specification, field.text().strip())
                    for field in fields
                    if field.text().strip()
                ]
                if specification.repeatable:
                    if len(field_values) < specification.minimum:
                        raise ValueError(
                            f"{specification.name} requires at least {specification.minimum} values"
                        )
                    if (
                        specification.maximum is not None
                        and len(field_values) > specification.maximum
                    ):
                        raise ValueError(
                            f"{specification.name} accepts at most {specification.maximum} values"
                        )
                elif not field_values:
                    defaults = specification.default_values()
                    if defaults:
                        field_values.extend(defaults)
                    elif specification.required:
                        raise ValueError(f"{specification.name} is required")
                    else:
                        omitted_field = specification.name
                if omitted_field is not None and field_values:
                    raise ValueError(
                        f"{omitted_field} must be provided before {specification.name}"
                    )
                result.extend(field_values)
        except ValueError as exc:
            QMessageBox.critical(
                argument_dialog, "Invalid constructor arguments", str(exc)
            )
            continue
        return tuple(result)
    return None


def open_data_procedures_dialog(parent: DataMenu) -> None:
    dialog = QDialog(parent.root)
    dialog.setWindowTitle("Configure data procedures")
    dialog.setModal(True)
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
    dialog.resize(520, 360)

    procedures = list(parent.state.app_config.dprocs)

    outer_layout = QVBoxLayout(dialog)
    outer_layout.setContentsMargins(12, 12, 12, 12)
    outer_layout.setSpacing(8)
    outer_layout.addWidget(QLabel("Procedures run from top to bottom.", dialog))

    procedure_list = QListWidget(dialog)
    procedure_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
    outer_layout.addWidget(procedure_list, stretch=1)

    controls_layout = QHBoxLayout()
    controls_layout.setContentsMargins(0, 0, 0, 0)
    controls_layout.setSpacing(6)
    add_button = QPushButton("Add...", dialog)
    arguments_button = QPushButton("Arguments...", dialog)
    delete_button = QPushButton("Delete", dialog)
    up_button = QPushButton("Move up", dialog)
    down_button = QPushButton("Move down", dialog)
    controls_layout.addWidget(add_button)
    controls_layout.addWidget(arguments_button)
    controls_layout.addWidget(delete_button)
    controls_layout.addStretch(1)
    controls_layout.addWidget(up_button)
    controls_layout.addWidget(down_button)
    outer_layout.addLayout(controls_layout)

    action_layout = QHBoxLayout()
    action_layout.setContentsMargins(0, 8, 0, 0)
    action_layout.setSpacing(6)
    action_layout.addStretch(1)
    ok_button = QPushButton("OK", dialog, autoDefault=True, default=True)
    cancel_button = QPushButton("Cancel", dialog, autoDefault=False)
    action_layout.addWidget(ok_button)
    action_layout.addWidget(cancel_button)
    outer_layout.addLayout(action_layout)

    def refresh(selected_index: int | None = None) -> None:
        procedure_list.clear()
        for procedure in procedures:
            procedure_list.addItem(f"{procedure.name} ({type(procedure).__name__})")
        if selected_index is not None and procedures:
            procedure_list.setCurrentRow(min(selected_index, len(procedures) - 1))
        update_buttons()

    def update_buttons() -> None:
        selected_index = procedure_list.currentRow()
        arguments_button.setEnabled(
            selected_index >= 0 and bool(procedures[selected_index].arguments)
        )
        delete_button.setEnabled(selected_index >= 0)
        up_button.setEnabled(selected_index > 0)
        down_button.setEnabled(0 <= selected_index < len(procedures) - 1)

    def add_procedure() -> None:
        default_dir = Path(__file__).resolve().parent.parent / "dproc"
        file_name, _selected_filter = QFileDialog.getOpenFileName(
            dialog, "Add data procedure", str(default_dir), "Data procedures (dp_*.py)"
        )
        if not file_name:
            return
        path = Path(file_name)
        if path.suffix != ".py" or not path.name.startswith("dp_"):
            QMessageBox.critical(
                dialog, "Invalid data procedure", "Choose a Python file named dp_*.py."
            )
            return
        try:
            dproc_ctor: type[DataProcedure] = import_proc_ctor(path, "dp")
            args = prompt_for_arguments(dialog, dproc_ctor)
            if args is None:
                return
            procedures.append(dproc_ctor(*args))
            refresh(len(procedures) - 1)
        except Exception as exc:
            QMessageBox.critical(
                dialog,
                "Error loading data procedure",
                f"Error attempting to load {path.name}:\n{exc}",
            )

    def update_arguments() -> None:
        selected_index = procedure_list.currentRow()
        if selected_index < 0:
            return
        procedure = procedures[selected_index]
        args = prompt_for_arguments(
            dialog, type(procedure), procedure.constructor_arguments
        )
        if args is None:
            return
        try:
            procedures[selected_index] = type(procedure)(*args)
            refresh(selected_index)
        except Exception as exc:
            QMessageBox.critical(dialog, "Error updating data procedure", str(exc))

    def delete_procedure() -> None:
        selected_index = procedure_list.currentRow()
        if selected_index < 0:
            return
        procedures.pop(selected_index)
        refresh(selected_index)

    def move_procedure(offset: int) -> None:
        selected_index = procedure_list.currentRow()
        destination = selected_index + offset
        if selected_index < 0 or destination < 0 or destination >= len(procedures):
            return
        procedures[selected_index], procedures[destination] = (
            procedures[destination],
            procedures[selected_index],
        )
        refresh(destination)

    def apply() -> None:
        try:
            parent.root.window_manager.replace_data_procedures(tuple(procedures))
        except Exception as exc:
            QMessageBox.critical(dialog, "Error applying data procedures", str(exc))
            return
        dialog.accept()

    procedure_list.currentRowChanged.connect(lambda _row: update_buttons())
    add_button.clicked.connect(add_procedure)
    arguments_button.clicked.connect(update_arguments)
    delete_button.clicked.connect(delete_procedure)
    up_button.clicked.connect(lambda: move_procedure(-1))
    down_button.clicked.connect(lambda: move_procedure(1))
    ok_button.clicked.connect(apply)
    cancel_button.clicked.connect(dialog.reject)

    refresh(0 if procedures else None)
    dialog.exec()
