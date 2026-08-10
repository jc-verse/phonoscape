from typing import TYPE_CHECKING

from PySide6.QtWidgets import QMenu, QMenuBar

from .file_menu import FileMenu
from .data_menu import DataMenu
from .view_menu import ViewMenu
from .play_menu import PlayMenu
from .selection_menu import SelectionMenu
from .movement_menu import MovementMenu
from .label_menu import LabelMenu

if TYPE_CHECKING:
    from .. import VarWindow


class MenuBar(QMenuBar):
    def __init__(self, parent: VarWindow) -> None:
        super().__init__(parent)

        self.root = parent
        self.state = parent.state

        self._menus: list[QMenu] = []
        self.rebuild()

    def rebuild(self) -> None:
        old_menus = self._menus
        self.clear()

        self._menus = [FileMenu(self), DataMenu(self), ViewMenu(self)]
        if self.state.app_config.audio_traj is not None:
            self._menus.append(PlayMenu(self))
        self.label_menu = LabelMenu(self)
        self._menus.extend([SelectionMenu(self), MovementMenu(self), self.label_menu])

        for menu in self._menus:
            self.addMenu(menu)

        for menu in old_menus:
            menu.deleteLater()

    def _todo(self, action: str):
        return lambda: print(f"TODO: {action}")
