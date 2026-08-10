from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QDialog,
    QHeaderView,
    QHBoxLayout,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTableWidgetSelectionRange,
    QVBoxLayout,
)

if TYPE_CHECKING:
    from ..menu.label_menu import LabelMenu
from ..state import Label
from .label_modal import open_label_dialog


def _move_selected_rows(
    row_count: int, selected_rows: list[int], direction: int
) -> list[int]:
    """Return a permutation that moves each selected block by one row."""
    order = list(range(row_count))
    selected = sorted(set(selected_rows))
    blocks: list[tuple[int, int]] = []
    for row in selected:
        if not blocks or row > blocks[-1][1] + 1:
            blocks.append((row, row))
        else:
            blocks[-1] = (blocks[-1][0], row)

    if direction < 0:
        for start, end in blocks:
            if start > 0:
                order[start - 1 : end + 1] = order[start : end + 1] + [order[start - 1]]
    else:
        for start, end in reversed(blocks):
            if end + 1 < row_count:
                order[start : end + 2] = [order[end + 1]] + order[start : end + 1]

    return order


def open_edit_labels_dialog(parent: LabelMenu) -> None:
    dialog = QDialog(parent.root)
    dialog.setWindowTitle("Edit labels")
    dialog.setModal(True)
    dialog.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)

    outer_layout = QVBoxLayout(dialog)
    outer_layout.setContentsMargins(12, 12, 12, 12)
    outer_layout.setSpacing(8)

    label_table = QTableWidget(0, 3, dialog)
    label_table.setHorizontalHeaderLabels(["Label", "Offset (ms)", "Note"])
    label_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    label_table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
    label_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    label_table.setMinimumWidth(330)
    label_table.setFixedHeight(200)
    label_table.verticalHeader().setVisible(False)

    header = label_table.horizontalHeader()
    header.setSectionsClickable(True)
    header.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
    header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
    label_table.setColumnWidth(0, 120)

    outer_layout.addWidget(label_table)

    buttons_layout = QHBoxLayout()
    buttons_layout.setContentsMargins(0, 0, 0, 0)
    buttons_layout.setSpacing(6)
    buttons_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
    outer_layout.addLayout(buttons_layout)

    def selected_rows() -> list[int]:
        return sorted(
            index.row() for index in label_table.selectionModel().selectedRows()
        )

    def refresh_labels(rows_to_select: list[int] | None = None) -> None:
        label_table.clearContents()
        label_table.setRowCount(len(parent.state.labels))
        for row, label in enumerate(parent.state.labels):
            name_item = QTableWidgetItem(label.name)
            name_item.setData(Qt.ItemDataRole.UserRole, label)
            offset_item = QTableWidgetItem(f"{label.offset_s * 1000:.1f}")
            offset_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            note_item = QTableWidgetItem(label.note)
            label_table.setItem(row, 0, name_item)
            label_table.setItem(row, 1, offset_item)
            label_table.setItem(row, 2, note_item)
        for row in rows_to_select or []:
            if 0 <= row < label_table.rowCount():
                label_table.setRangeSelected(
                    QTableWidgetSelectionRange(row, 0, row, 2), True
                )

    refresh_labels()

    def on_edit() -> None:
        if len(selected_rows()) != 1:
            return
        selected = selected_rows()
        open_label_dialog(parent.root.temporal_view, ("edit", selected[0]))
        header.setSortIndicatorShown(False)
        refresh_labels()

    def on_delete() -> None:
        if not selected_rows():
            return
        selected = selected_rows()
        result = parent.state.lproc.delete_labels(selected)
        parent.state.apply_label_update(result)
        parent.root.temporal_view.update_plot(labels=result)
        refresh_labels()

    def apply_order(order: list[int], old_selected: list[int]) -> None:
        if order == list(range(len(order))):
            return
        parent.state.labels[:] = [parent.state.labels[idx] for idx in order]
        parent.root.temporal_view.reorder_rendered_labels(order)
        selected = set(old_selected)
        refresh_labels(
            [row for row, old_row in enumerate(order) if old_row in selected]
        )

    def on_move(direction: int) -> None:
        selected = selected_rows()
        order = _move_selected_rows(label_table.rowCount(), selected, direction)
        if order != list(range(len(order))):
            header.setSortIndicatorShown(False)
        apply_order(order, selected)

    def on_header_clicked(section: int) -> None:
        if section != 1:
            return
        header.setSortIndicator(1, Qt.SortOrder.AscendingOrder)
        header.setSortIndicatorShown(True)
        on_sort()

    def on_sort() -> None:
        selected = selected_rows()
        order = sorted(
            range(len(parent.state.labels)),
            key=lambda idx: parent.state.labels[idx].offset_s,
        )
        apply_order(order, selected)

    def on_close() -> None:
        dialog.accept()

    up_button = QPushButton("Move up", dialog, autoDefault=False)
    up_button.clicked.connect(lambda: on_move(-1))
    buttons_layout.addWidget(up_button)

    down_button = QPushButton("Move down", dialog, autoDefault=False)
    down_button.clicked.connect(lambda: on_move(1))
    buttons_layout.addWidget(down_button)

    edit_button = QPushButton("Edit", dialog, autoDefault=False)
    edit_button.clicked.connect(on_edit)
    buttons_layout.addWidget(edit_button)

    delete_button = QPushButton("Delete", dialog, autoDefault=False)
    delete_button.clicked.connect(on_delete)
    buttons_layout.addWidget(delete_button)

    close_button = QPushButton("Close", dialog, autoDefault=True, default=True)
    close_button.clicked.connect(on_close)
    buttons_layout.addWidget(close_button)

    def update_buttons() -> None:
        selected = selected_rows()
        selected_set = set(selected)
        n_selected = len(selected)
        edit_button.setEnabled(n_selected == 1)
        delete_button.setEnabled(n_selected > 0)
        up_button.setEnabled(
            any(row > 0 and row - 1 not in selected_set for row in selected)
        )
        down_button.setEnabled(
            any(
                row + 1 < label_table.rowCount() and row + 1 not in selected_set
                for row in selected
            )
        )

    label_table.itemSelectionChanged.connect(update_buttons)
    label_table.itemDoubleClicked.connect(lambda _item: on_edit())
    header.sectionClicked.connect(on_header_clicked)

    update_buttons()

    dialog.adjustSize()
    dialog.setFixedSize(dialog.sizeHint())

    root_geometry = parent.root.frameGeometry()
    dialog_geometry = dialog.frameGeometry()
    dialog_geometry.moveCenter(root_geometry.center())
    dialog.move(dialog_geometry.topLeft())

    dialog.exec()
