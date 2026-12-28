"""设置对话框（无边框、圆角、模态）。"""

from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

from .config import APP_NAME, APP_NAME_EN, APP_VERSION
from .widgets import (
    IconWidget,
    ToggleSwitch,
    add_shadow,
    make_button,
    make_divider,
    make_icon_button,
    make_label,
)

_SETTING_ROWS = [
    ("start_with_windows", "开机自动启动", "写入当前用户启动项，不需要管理员权限。"),
    ("close_to_tray", "关闭窗口时最小化到托盘", "提醒会在后台继续；右键托盘图标可退出。"),
    ("sound", "提醒出现时播放提示音", "一段柔和的本地合成钟音；不会播放其他声音。"),
    ("reduce_motion", "减少动效", "关闭呼吸光晕与漂浮光点；计时与功能不受影响。"),
]
_IDLE_ROW = ("auto_pause_idle", "离座自动暂停计时", "键鼠 3 分钟无操作后暂停，回来时所有倒计时顺延。")


class SettingsDialog(QDialog):
    toggle_requested = Signal(str, bool)
    open_data_dir_requested = Signal()
    open_learn_requested = Signal()

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setFixedSize(580, 640)
        self._switches: Dict[str, ToggleSwitch] = {}
        self._drag_offset = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        self.panel = QFrame()
        self.panel.setObjectName("settingsPanel")
        add_shadow(self.panel, 46, 12, 80)
        outer.addWidget(self.panel)

        root = QVBoxLayout(self.panel)
        root.setContentsMargins(26, 20, 26, 18)
        root.setSpacing(8)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(1)
        title_col.addWidget(make_label("设置", size=22, weight=700, color="ink"))
        title_col.addWidget(make_label(f"{APP_NAME} {APP_NAME_EN} · v{APP_VERSION}", obj="caption"))
        header.addLayout(title_col)
        header.addStretch(1)
        close_btn = make_icon_button("close", "关闭设置", "ink_2", 34, 18)
        close_btn.clicked.connect(self.reject)
        header.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(header)

        root.addWidget(make_label("通用", obj="sectionLabel"))
        for key, title, desc in _SETTING_ROWS:
            root.addLayout(self._make_row(key, title, desc))

        root.addWidget(make_divider())
        root.addWidget(make_label("节律", obj="sectionLabel"))
        root.addLayout(self._make_row(*_IDLE_ROW))

        root.addWidget(make_divider())
        root.addWidget(make_label("数据", obj="sectionLabel"))
        data_row = QHBoxLayout()
        data_col = QVBoxLayout()
        data_col.setSpacing(2)
        data_col.addWidget(make_label("本地数据目录", size=13, weight=600, color="ink"))
        data_col.addWidget(make_label("设置与统计只保存在这台电脑上；不联网、不需要账号。",
                                      obj="caption", wrap=True))
        data_row.addLayout(data_col, 1)
        open_dir_btn = make_button("打开目录", "soft", "folder", "pine", height=34)
        open_dir_btn.clicked.connect(self.open_data_dir_requested.emit)
        data_row.addWidget(open_dir_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(data_row)

        self.error_label = make_label("", obj="errorText", wrap=True)
        self.error_label.setVisible(False)
        root.addWidget(self.error_label)

        root.addStretch(1)
        root.addWidget(make_divider())
        about = QHBoxLayout()
        about.setSpacing(8)
        about.addWidget(IconWidget("shield", "ink_3", 16), 0, Qt.AlignmentFlag.AlignTop)
        about.addWidget(make_label(
            "健康习惯辅助工具，不是医疗器械，不构成医疗建议。\n"
            "有持续眼痛、头痛或视力变化，请及时就医。",
            size=12, color="ink_2", wrap=True,
        ), 1)
        learn_btn = make_button("查看科普与来源", "linkBtn", "arrow_up_right", "pine", height=30)
        learn_btn.clicked.connect(self._on_learn)
        about.addWidget(learn_btn, 0, Qt.AlignmentFlag.AlignBottom)
        root.addLayout(about)

    def _make_row(self, key: str, title: str, desc: str) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(12)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(make_label(title, size=13, weight=600, color="ink"))
        col.addWidget(make_label(desc, obj="caption", wrap=True))
        row.addLayout(col, 1)
        switch = ToggleSwitch(False)
        switch.setAccessibleName(title)
        switch.toggled.connect(lambda value, k=key: self.toggle_requested.emit(k, bool(value)))
        self._switches[key] = switch
        row.addWidget(switch, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _on_learn(self) -> None:
        self.accept()
        self.open_learn_requested.emit()

    def set_values(self, settings: dict) -> None:
        for key, switch in self._switches.items():
            switch.blockSignals(True)
            switch.setChecked(bool(settings.get(key, False)))
            switch.blockSignals(False)
        self.error_label.setVisible(False)

    def set_toggle(self, key: str, value: bool) -> None:
        switch = self._switches.get(key)
        if switch is not None:
            switch.blockSignals(True)
            switch.setChecked(bool(value))
            switch.blockSignals(False)

    def show_error(self, text: str) -> None:
        self.error_label.setText(text)
        self.error_label.setVisible(True)

    def clear_error(self) -> None:
        self.error_label.setVisible(False)

    # 拖动无边框对话框
    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and event.position().y() < 86:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._drag_offset is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_offset)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        self._drag_offset = None
        super().mouseReleaseEvent(event)
