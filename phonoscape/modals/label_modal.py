from typing import TYPE_CHECKING, Literal, TypeAlias

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

if TYPE_CHECKING:
    from ..views.temporal_view import TemporalView
    from ..lproc.protocol import ClickContext
from ..state import Label
from ..widgets.color_button import ColorButton

LabelDialogAction: TypeAlias = (
    tuple[Literal["create"], float] | tuple[Literal["edit"], int]
)


def open_label_dialog(
    parent: TemporalView,
    action: LabelDialogAction,
    click_context: ClickContext | None = None,
) -> None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"{action[0].capitalize()} label")
    dialog.setModal(True)
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

    outer_layout = QVBoxLayout(dialog)
    outer_layout.setContentsMargins(12, 12, 12, 12)
    outer_layout.setSpacing(16)

    main_layout = QGridLayout()
    main_layout.setContentsMargins(0, 0, 0, 0)
    main_layout.setHorizontalSpacing(6)
    main_layout.setVerticalSpacing(8)

    init_label = parent.state.labels[action[1]] if action[0] == "edit" else None
    init_name = init_label.name if init_label else ""
    init_offset_s = (
        init_label.offset_s
        if init_label
        else action[1] if action[0] == "create" else 0.0
    )
    init_note = init_label.note if init_label else ""
    default_color = (
        parent.state.lproc.get_default_label_color(click_context)
        if click_context is not None
        else None
    )
    init_color = init_label.color if init_label else default_color or "red"
    name_entry = QLineEdit(init_name, dialog)
    offset_ms_entry = QLineEdit(f"{init_offset_s * 1000.0:.1f}", dialog)
    note_entry = QLineEdit(init_note, dialog)
    color_button = ColorButton(
        init_color,
        dialog,
        f"Set color for {init_name}" if init_name else "Set label color",
    )

    name_entry.setFixedWidth(120)
    offset_ms_entry.setFixedWidth(90)
    note_entry.setFixedWidth(260)

    main_layout.addWidget(
        QLabel("Name:", dialog), 0, 0, alignment=Qt.AlignmentFlag.AlignRight
    )
    main_layout.addWidget(name_entry, 0, 1)

    main_layout.addWidget(
        QLabel("Offset (ms):", dialog), 0, 2, alignment=Qt.AlignmentFlag.AlignRight
    )
    main_layout.addWidget(offset_ms_entry, 0, 3)

    main_layout.addWidget(
        QLabel("Note:", dialog), 1, 0, alignment=Qt.AlignmentFlag.AlignRight
    )
    main_layout.addWidget(note_entry, 1, 1, 1, 3)

    main_layout.addWidget(
        QLabel("Color:", dialog), 2, 0, alignment=Qt.AlignmentFlag.AlignRight
    )
    main_layout.addWidget(color_button, 2, 1)

    outer_layout.addLayout(main_layout)

    def on_ok() -> None:
        name = name_entry.text().strip()

        try:
            offset_ms = float(offset_ms_entry.text())
        except ValueError:
            QMessageBox.critical(dialog, "Invalid offset", "Offset must be a number.")
            return

        duration_ms = parent.state.selected_value.duration_s * 1000.0
        if not 0.0 <= offset_ms <= duration_ms:
            QMessageBox.critical(
                dialog,
                "Invalid offset",
                f"Offset must be between 0 and {duration_ms:.1f} ms.",
            )
            return

        note = note_entry.text().strip()
        color = color_button.color
        if color is None:
            return

        if action[0] == "create":
            result = parent.state.lproc.create_label(
                Label(name=name, offset_s=offset_ms / 1000.0, note=note, color=color),
                click_context,
            )
            parent.state.apply_label_update(result)
            parent.update_plot(labels=result)
        else:
            result = parent.state.lproc.edit_label(
                action[1],
                name=name,
                offset_s=offset_ms / 1000.0,
                note=note,
                color=color,
            )
            parent.state.apply_label_update(result)
            parent.update_plot(labels=result)

        dialog.accept()

    def on_cancel() -> None:
        dialog.reject()

    def on_delete() -> None:
        if action[0] != "edit" or not init_label:
            return
        result = parent.state.lproc.delete_labels([action[1]])
        parent.state.apply_label_update(result)
        parent.update_plot(labels=result)
        dialog.accept()

    buttons_layout = QHBoxLayout()
    buttons_layout.setContentsMargins(0, 0, 0, 0)
    buttons_layout.setSpacing(6)
    buttons_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

    ok_button = QPushButton("OK", dialog, autoDefault=True, default=True)
    ok_button.clicked.connect(on_ok)
    buttons_layout.addWidget(ok_button)

    cancel_button = QPushButton("Cancel", dialog, autoDefault=False)
    cancel_button.clicked.connect(on_cancel)
    buttons_layout.addWidget(cancel_button)

    if action[0] == "edit":
        delete_button = QPushButton("Delete", dialog, autoDefault=False)
        delete_button.clicked.connect(on_delete)
        buttons_layout.addWidget(delete_button)

    outer_layout.addLayout(buttons_layout)

    dialog.adjustSize()
    dialog.setFixedSize(dialog.sizeHint())

    parent_window = parent.window()
    root_geometry = parent_window.frameGeometry()
    dialog_geometry = dialog.frameGeometry()
    dialog_geometry.moveCenter(root_geometry.center())
    dialog.move(dialog_geometry.topLeft())

    dialog.exec()
