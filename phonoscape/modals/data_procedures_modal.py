from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

if TYPE_CHECKING:
    from ..menu.data_menu import DataMenu

from ..data.parse import import_proc_ctor
from ..dproc.protocol import DataProcedure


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
    delete_button = QPushButton("Delete", dialog)
    up_button = QPushButton("Move up", dialog)
    down_button = QPushButton("Move down", dialog)
    controls_layout.addWidget(add_button)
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
            procedures.append(dproc_ctor())
            refresh(len(procedures) - 1)
        except Exception as exc:
            QMessageBox.critical(
                dialog,
                "Error loading data procedure",
                f"Error attempting to load {path.name}:\n{exc}",
            )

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
    delete_button.clicked.connect(delete_procedure)
    up_button.clicked.connect(lambda: move_procedure(-1))
    down_button.clicked.connect(lambda: move_procedure(1))
    ok_button.clicked.connect(apply)
    cancel_button.clicked.connect(dialog.reject)

    refresh(0 if procedures else None)
    dialog.exec()
