"""Safari 27.3 Liquid Glass Appearance Popover for CAT Browser.

Provides live controls for:
- Theme mode: System / Light / Dark
- Glass Clarity slider: 0% (Clear) .. 100% (Tinted) — default 22%
- Tab Orientation: Horizontal / Vertical (automatically maps Edge top <-> left)
- Tab Edge: Top / Bottom (Horizontal) or Left / Right (Vertical)
- Horizontal Style: Separate / Compact
- Adaptive Dark Mode toggle (dark styling for light-only webpages)
"""

from __future__ import annotations

from typing import Callable, Dict, Optional

try:
    from PySide6.QtCore import Qt, Signal
    from PySide6.QtWidgets import (
        QCheckBox,
        QHBoxLayout,
        QLabel,
        QPushButton,
        QSlider,
        QVBoxLayout,
        QWidget,
    )
    _HAS_QT = True
except ImportError:
    try:
        from PyQt6.QtCore import Qt, pyqtSignal as Signal  # type: ignore
        from PyQt6.QtWidgets import (  # type: ignore
            QCheckBox,
            QHBoxLayout,
            QLabel,
            QPushButton,
            QSlider,
            QVBoxLayout,
            QWidget,
        )
        _HAS_QT = True
    except ImportError:
        _HAS_QT = False


if _HAS_QT:

    class _SegmentedRow(QWidget):
        """Compact segmented control matching Safari 27.3 Liquid Glass popovers."""

        changed = Signal(str)

        def __init__(self, options: list[tuple[str, str]], parent: Optional[QWidget] = None):
            super().__init__(parent)
            self._options = options
            self._value = options[0][0] if options else ""
            self._buttons: dict[str, QPushButton] = {}
            self._tokens: dict[str, object] = {}

            lay = QHBoxLayout(self)
            lay.setContentsMargins(2, 2, 2, 2)
            lay.setSpacing(2)
            for key, label in options:
                btn = QPushButton(label, self)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setCheckable(True)
                btn.clicked.connect(lambda _checked=False, k=key: self._select(k))
                btn.setFixedHeight(24)
                self._buttons[key] = btn
                lay.addWidget(btn, 1)

        def set_options(self, options: list[tuple[str, str]], current: str) -> None:
            lay = self.layout()
            while lay.count():
                item = lay.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            self._buttons.clear()
            self._options = options
            for key, label in options:
                btn = QPushButton(label, self)
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.setCheckable(True)
                btn.clicked.connect(lambda _checked=False, k=key: self._select(k))
                btn.setFixedHeight(24)
                self._buttons[key] = btn
                lay.addWidget(btn, 1)
            self.set_value(current)
            if self._tokens:
                self.apply_theme(self._tokens)

        def set_value(self, value: str) -> None:
            self._value = value
            for k, btn in self._buttons.items():
                btn.blockSignals(True)
                btn.setChecked(k == value)
                btn.blockSignals(False)
            if self._tokens:
                self.apply_theme(self._tokens)

        def _select(self, key: str) -> None:
            if key == self._value:
                self.set_value(key)
                return
            self.set_value(key)
            self.changed.emit(key)

        def apply_theme(self, tokens: Dict[str, object]) -> None:
            self._tokens = dict(tokens)
            bg = tokens.get("btn_bg", "rgba(255,255,255,0.07)")
            border = tokens.get("border", "rgba(255,255,255,0.14)")
            text = tokens.get("text", "#f3f5f9")
            muted = tokens.get("text_muted", "rgba(243,245,249,0.62)")
            active = tokens.get("btn_active", "rgba(110,168,254,0.28)")
            accent = tokens.get("accent", "#6ea8fe")
            self.setStyleSheet(
                f"_SegmentedRow {{ background: {bg}; border: 1px solid {border}; border-radius: 8px; }}"
            )
            for k, btn in self._buttons.items():
                if k == self._value:
                    btn.setStyleSheet(
                        f"QPushButton {{ background: {active}; color: {text}; "
                        f"border: 1px solid {accent}; border-radius: 6px; "
                        f"font-size: 11px; font-weight: 700; padding: 0 8px; }}"
                    )
                else:
                    btn.setStyleSheet(
                        f"QPushButton {{ background: transparent; color: {muted}; "
                        f"border: 1px solid transparent; border-radius: 6px; "
                        f"font-size: 11px; font-weight: 600; padding: 0 8px; }}"
                        f"QPushButton:hover {{ color: {text}; background: {bg}; }}"
                    )


    class BrowserAppearancePopover(QWidget):
        """Popup appearance & layout switcher matching Safari 27.3 Liquid Glass."""

        themeModeChanged = Signal(str)
        glassTintChanged = Signal(int)
        tabLayoutChanged = Signal(str, str)  # (tab_style, tab_position)
        adaptiveDarkChanged = Signal(bool)

        def __init__(
            self,
            *,
            theme_mode: str = "system",
            glass_tint: int = 22,
            tab_style: str = "separate",
            tab_position: str = "top",
            adaptive_dark: bool = False,
            tokens: Dict[str, object],
            parent: Optional[QWidget] = None,
        ):
            super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
            self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
            self.setFixedWidth(268)
            self._tab_style = tab_style
            self._tab_position = tab_position
            self._tokens = dict(tokens)

            lay = QVBoxLayout(self)
            lay.setContentsMargins(14, 12, 14, 12)
            lay.setSpacing(10)

            self._title_lbl = QLabel("Appearance & Tabs")
            lay.addWidget(self._title_lbl)

            # Theme Mode
            self._theme_hdr = QLabel("THEME")
            lay.addWidget(self._theme_hdr)
            self.theme_seg = _SegmentedRow(
                [("system", "System"), ("light", "Light"), ("dark", "Dark")],
                self,
            )
            self.theme_seg.set_value(theme_mode)
            self.theme_seg.changed.connect(self.themeModeChanged.emit)
            lay.addWidget(self.theme_seg)

            # Glass Clarity Slider
            tint_row = QHBoxLayout()
            self._tint_hdr = QLabel("GLASS CLARITY")
            self._tint_val = QLabel(f"{int(glass_tint)}%")
            tint_row.addWidget(self._tint_hdr, 1)
            tint_row.addWidget(self._tint_val, 0)
            lay.addLayout(tint_row)

            self.tint_slider = QSlider(Qt.Orientation.Horizontal, self)
            self.tint_slider.setRange(0, 100)
            self.tint_slider.setValue(max(0, min(100, int(glass_tint))))
            self.tint_slider.valueChanged.connect(self._on_tint_changed)
            lay.addWidget(self.tint_slider)

            # Orientation
            self._orient_hdr = QLabel("ORIENTATION")
            lay.addWidget(self._orient_hdr)
            orient = "vertical" if tab_position in ("left", "right") else "horizontal"
            self.orient_seg = _SegmentedRow(
                [("horizontal", "Horizontal"), ("vertical", "Vertical")],
                self,
            )
            self.orient_seg.set_value(orient)
            self.orient_seg.changed.connect(self._on_orient_changed)
            lay.addWidget(self.orient_seg)

            # Edge
            self._edge_hdr = QLabel("EDGE")
            lay.addWidget(self._edge_hdr)
            edge_opts = [("left", "Left"), ("right", "Right")] if orient == "vertical" else [("top", "Top"), ("bottom", "Bottom")]
            self.edge_seg = _SegmentedRow(edge_opts, self)
            self.edge_seg.set_value(tab_position)
            self.edge_seg.changed.connect(self._on_edge_changed)
            lay.addWidget(self.edge_seg)

            # Horizontal Style
            self._hstyle_hdr = QLabel("HORIZONTAL STYLE")
            lay.addWidget(self._hstyle_hdr)
            self.hstyle_seg = _SegmentedRow(
                [("separate", "Separate"), ("compact", "Compact")],
                self,
            )
            self.hstyle_seg.set_value("compact" if tab_style == "compact" else "separate")
            self.hstyle_seg.changed.connect(self._on_hstyle_changed)
            lay.addWidget(self.hstyle_seg)
            self._sync_hstyle_enabled(orient)

            # Adaptive Dark Mode toggle
            self.adaptive_chk = QCheckBox("Adaptive Dark Mode for light sites", self)
            self.adaptive_chk.setChecked(bool(adaptive_dark))
            self.adaptive_chk.setCursor(Qt.CursorShape.PointingHandCursor)
            self.adaptive_chk.toggled.connect(self.adaptiveDarkChanged.emit)
            lay.addWidget(self.adaptive_chk)

            self.apply_theme(tokens)

        def _sync_hstyle_enabled(self, orient: str) -> None:
            is_h = orient == "horizontal"
            self._hstyle_hdr.setVisible(is_h)
            self.hstyle_seg.setVisible(is_h)
            self.adjustSize()

        def _on_tint_changed(self, value: int) -> None:
            self._tint_val.setText(f"{int(value)}%")
            self.glassTintChanged.emit(int(value))

        def _on_orient_changed(self, orient: str) -> None:
            if orient == "vertical":
                new_pos = self._tab_position if self._tab_position in ("left", "right") else "left"
                self._tab_style = "vertical"
                self._tab_position = new_pos
                self.edge_seg.set_options([("left", "Left"), ("right", "Right")], new_pos)
            else:
                new_pos = self._tab_position if self._tab_position in ("top", "bottom") else "top"
                self._tab_style = self.hstyle_seg._value if self.hstyle_seg._value in ("separate", "compact") else "separate"
                self._tab_position = new_pos
                self.edge_seg.set_options([("top", "Top"), ("bottom", "Bottom")], new_pos)
            self._sync_hstyle_enabled(orient)
            self.tabLayoutChanged.emit(self._tab_style, self._tab_position)

        def _on_edge_changed(self, edge: str) -> None:
            self._tab_position = edge
            if edge in ("left", "right"):
                self._tab_style = "vertical"
            elif self._tab_style == "vertical":
                self._tab_style = "separate"
            self.tabLayoutChanged.emit(self._tab_style, self._tab_position)

        def _on_hstyle_changed(self, style: str) -> None:
            self._tab_style = style
            if self._tab_position not in ("top", "bottom"):
                self._tab_position = "top"
            self.tabLayoutChanged.emit(self._tab_style, self._tab_position)

        def sync_state(
            self,
            *,
            theme_mode: str,
            glass_tint: int,
            tab_style: str,
            tab_position: str,
            adaptive_dark: bool,
            tokens: Dict[str, object],
        ) -> None:
            self._tab_style = tab_style
            self._tab_position = tab_position
            self.theme_seg.set_value(theme_mode)
            self.tint_slider.blockSignals(True)
            self.tint_slider.setValue(max(0, min(100, int(glass_tint))))
            self.tint_slider.blockSignals(False)
            self._tint_val.setText(f"{int(glass_tint)}%")
            orient = "vertical" if tab_position in ("left", "right") else "horizontal"
            self.orient_seg.set_value(orient)
            edge_opts = [("left", "Left"), ("right", "Right")] if orient == "vertical" else [("top", "Top"), ("bottom", "Bottom")]
            self.edge_seg.set_options(edge_opts, tab_position)
            self.hstyle_seg.set_value("compact" if tab_style == "compact" else "separate")
            self._sync_hstyle_enabled(orient)
            self.adaptive_chk.blockSignals(True)
            self.adaptive_chk.setChecked(bool(adaptive_dark))
            self.adaptive_chk.blockSignals(False)
            self.apply_theme(tokens)

        def apply_theme(self, tokens: Dict[str, object]) -> None:
            self._tokens = dict(tokens)
            bg = tokens.get("popover_bg", "rgba(22,26,36,0.94)")
            border = tokens.get("popover_border", "rgba(255,255,255,0.15)")
            text = tokens.get("text", "#f3f5f9")
            muted = tokens.get("text_muted", "rgba(243,245,249,0.62)")
            accent = tokens.get("accent", "#6ea8fe")
            track = tokens.get("btn_bg", "rgba(255,255,255,0.12)")
            self.setStyleSheet(
                f"BrowserAppearancePopover {{ background: {bg}; border: 1px solid {border}; border-radius: 12px; }}"
                f"QLabel {{ background: transparent; border: none; color: {text}; }}"
                f"QCheckBox {{ color: {text}; font-size: 11px; font-weight: 600; spacing: 7px; background: transparent; }}"
                f"QCheckBox::indicator {{ width: 15px; height: 15px; border-radius: 4px; border: 1px solid {border}; background: {track}; }}"
                f"QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}"
                f"QSlider::groove:horizontal {{ height: 4px; background: {track}; border-radius: 2px; }}"
                f"QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 2px; }}"
                f"QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; background: {text}; border: 1px solid {border}; }}"
            )
            self._title_lbl.setStyleSheet(f"font-size: 12px; font-weight: 800; color: {text};")
            hdr_ss = f"font-size: 9px; font-weight: 800; letter-spacing: 0.9px; color: {muted};"
            for h in (self._theme_hdr, self._tint_hdr, self._orient_hdr, self._edge_hdr, self._hstyle_hdr):
                h.setStyleSheet(hdr_ss)
            self._tint_val.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {accent};")
            self.theme_seg.apply_theme(tokens)
            self.orient_seg.apply_theme(tokens)
            self.edge_seg.apply_theme(tokens)
            self.hstyle_seg.apply_theme(tokens)
