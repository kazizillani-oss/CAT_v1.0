"""macOS / iPadOS 27-style squircle outlined traffic-light window controls for CAT Browser.

Visual & interaction contract (Safari 27.3 Liquid Glass — Light & Dark modes):
- Three 14px x 14px squircle buttons spaced 8px apart at rest:
    Red Close    #ff5f57  ("×")
    Yellow Min   #febc2e  ("−")
    Green Zoom   #28c840  ("↗")
  Superellipse corner radius interpolates smoothly from 4.5px at rest to 6.0px expanded.
- Crisp theme-aware outline + inner ring:
    Dark active:  1.25px rgba(255,255,255,0.24) + inner 1px rgba(0,0,0,0.32)
    Light active: 1.25px rgba(15,23,42,0.22) + inner 1px rgba(255,255,255,0.45)
- Hidden glyphs rgba(25, 16, 12, 0.85) fade in smoothly (opacity 0 -> 1) on desktop
  hover or touch expansion.
- macOS key-window inactive state:
    Tracks active_window_id across top-level windows, child modals, popovers, and
    drawers via MouseButtonPress, FocusIn, WindowActivate/Deactivate, and app focus.
    When inactive, buttons switch to #4d515c (Dark) or #c6cad2 (Light) with softer
    outlines and toggle property 'is-inactive' on the host window/title bar.
- Hover-to-wake: hovering directly over an inactive cluster immediately restores
  full colors & crisp outlines so the first click runs smoothly.
- Desktop mouse: smooth 1.15x scale, 10px gap, glyphs visible, single-click action.
- Touch / coarse pointer: iPadOS 27 two-tap expansion into a themed frosted glass
  squircle pill (1.35x scale, 12px gap, padding 6px 10px, border-radius 10px);
  first tap expands & wakes only, second tap runs action and collapses; auto-collapses
  on outside tap or after 3.5s of inactivity (timer resets on tap while expanded).
- Full keyboard focus outlines and accessible names ("Window controls",
  "Close window", "Minimize window", "Zoom window"). Event propagation stopped so
  tapping or hovering never initiates a window drag.
"""

from __future__ import annotations

import os
import weakref
from typing import Callable, Dict, Optional

from .theme_tokens import DARK_TOKENS

_QT_BINDING = None
try:
    from PySide6.QtCore import (
        QEasingCurve,
        QEvent,
        QObject,
        QRectF,
        Qt,
        QTimer,
        QVariantAnimation,
    )
    from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
    from PySide6.QtWidgets import QApplication, QPushButton, QWidget
    _QT_BINDING = "PySide6"
except ImportError:
    try:
        from PyQt6.QtCore import (  # type: ignore
            QEasingCurve,
            QEvent,
            QObject,
            QRectF,
            Qt,
            QTimer,
            QVariantAnimation,
        )
        from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen  # type: ignore
        from PyQt6.QtWidgets import QApplication, QPushButton, QWidget  # type: ignore
        _QT_BINDING = "PyQt6"
    except ImportError:
        _QT_BINDING = None


def _qcolor_rgba(val, fallback=(255, 255, 255, 61)) -> "QColor":
    if isinstance(val, (tuple, list)) and len(val) == 4:
        return QColor(int(val[0]), int(val[1]), int(val[2]), int(val[3]))
    if isinstance(val, str):
        qc = QColor(val)
        if qc.isValid():
            return qc
    return QColor(*fallback)


if _QT_BINDING is not None:

    class _KeyWindowTracker(QObject):
        """Tracks the single active (key) window across the app (including child modals/popovers)."""

        _instance: Optional["_KeyWindowTracker"] = None

        def __init__(self, app: QApplication):
            super().__init__(app)
            self._app = app
            self._clusters: list[weakref.ref] = []
            self.active_window_id: Optional[int] = None
            app.installEventFilter(self)
            try:
                app.applicationStateChanged.connect(self._on_app_state)
            except Exception:
                pass
            try:
                app.focusWindowChanged.connect(self._on_focus_window_changed)
            except Exception:
                pass

        @classmethod
        def get(cls) -> Optional["_KeyWindowTracker"]:
            app = QApplication.instance()
            if app is None:
                return None
            if cls._instance is None or cls._instance._app is not app:
                cls._instance = cls(app)
            return cls._instance

        def register(self, cluster: "TrafficLightClusterWidget") -> None:
            self._clusters = [r for r in self._clusters if r() is not None and r() is not cluster]
            self._clusters.append(weakref.ref(cluster))
            self._sync_initial(cluster)

        def _sync_initial(self, cluster: "TrafficLightClusterWidget") -> None:
            host = cluster.window()
            if self.active_window_id is None and host is not None and host.isActiveWindow():
                self.active_window_id = id(host)
            is_key = (self.active_window_id is None) or (host is not None and id(host) == self.active_window_id)
            cluster.set_window_active(is_key)

        def _set_active_window(self, win: Optional[QWidget]) -> None:
            new_id = id(win) if win is not None else None
            if new_id == self.active_window_id:
                return
            self.active_window_id = new_id
            alive: list[weakref.ref] = []
            for ref in self._clusters:
                c = ref()
                if c is None:
                    continue
                alive.append(ref)
                host = c.window()
                c.set_window_active(new_id is not None and host is not None and id(host) == new_id)
            self._clusters = alive

        def _on_app_state(self, state) -> None:
            if state != Qt.ApplicationState.ApplicationActive:
                self._set_active_window(None)
            else:
                win = self._app.activeWindow() or self._app.activeModalWidget() or self._app.activePopupWidget()
                self._set_active_window(win)

        def _on_focus_window_changed(self, _qwin) -> None:
            win = self._app.activePopupWidget() or self._app.activeModalWidget() or self._app.activeWindow()
            if win is None and _qwin is not None:
                # Non-widget / native focus window inside same process.
                return
            self._set_active_window(win)

        def eventFilter(self, obj, ev):
            try:
                t = ev.type()
                if t in (QEvent.Type.MouseButtonPress, QEvent.Type.FocusIn, QEvent.Type.WindowActivate):
                    if isinstance(obj, QWidget):
                        w = obj.window()
                        if w is not None and w.isWindow():
                            self._set_active_window(w)
                elif t == QEvent.Type.WindowDeactivate:
                    if isinstance(obj, QWidget) and id(obj) == self.active_window_id:
                        QTimer.singleShot(0, self, self._refresh_after_deactivate)
                elif t == QEvent.Type.Hide:
                    if isinstance(obj, QWidget) and id(obj) == self.active_window_id:
                        QTimer.singleShot(0, self, self._refresh_after_deactivate)
            except Exception:
                pass
            return False

        def _refresh_after_deactivate(self) -> None:
            win = self._app.activePopupWidget() or self._app.activeModalWidget() or self._app.activeWindow()
            self._set_active_window(win)


    class _TrafficDotButton(QPushButton):
        """Individual squircle outlined traffic-light button with animated glyph opacity."""

        def __init__(
            self,
            color_hex: str,
            glyph: str,
            accessible_name: str,
            cluster: "TrafficLightClusterWidget",
            action_name: str,
        ):
            super().__init__(cluster)
            self._active_color = QColor(color_hex)
            self._glyph = glyph
            self._cluster = cluster
            self._action_name = action_name
            self._glyph_opacity = 0.0
            self._pressed = False
            self.setFlat(True)
            self.setText("")
            self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            self.setAccessibleName(accessible_name)
            self.setToolTip(accessible_name)
            self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
            self.setStyleSheet("QPushButton { background: transparent; border: none; padding: 0; }")

        def set_glyph_opacity(self, value: float) -> None:
            clamped = max(0.0, min(1.0, float(value)))
            if abs(clamped - self._glyph_opacity) > 0.005:
                self._glyph_opacity = clamped
                self.update()

        def enterEvent(self, event):
            self._cluster._on_pointer_enter()
            super().enterEvent(event)

        def leaveEvent(self, event):
            self._cluster._on_pointer_leave()
            super().leaveEvent(event)

        def event(self, ev):
            if ev.type() == QEvent.Type.TouchBegin:
                if self._cluster._handle_touch_tap(self._action_name):
                    ev.accept()
                    return True
            return super().event(ev)

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                event.accept()
                is_synth = False
                try:
                    src = event.source()
                    is_synth = src in (
                        Qt.MouseEventSource.MouseEventSynthesizedBySystem,
                        Qt.MouseEventSource.MouseEventSynthesizedByQt,
                    )
                except Exception:
                    pass
                touch_mode = is_synth or (os.environ.get("CAT_BROWSER_TOUCH_MODE") == "1")
                if touch_mode:
                    self._cluster._handle_touch_tap(self._action_name)
                    return
                self._pressed = True
                self.update()
                return
            event.accept()

        def mouseMoveEvent(self, event):
            event.accept()

        def mouseReleaseEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton and self._pressed:
                self._pressed = False
                self.update()
                pos = event.position().toPoint() if hasattr(event, "position") else event.pos()
                if self.rect().contains(pos):
                    self._cluster._run_action(self._action_name)
                event.accept()
                return
            event.accept()

        def keyPressEvent(self, event):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
                self._cluster._run_action(self._action_name)
                event.accept()
                return
            super().keyPressEvent(event)

        def focusInEvent(self, event):
            self._cluster._on_pointer_enter()
            super().focusInEvent(event)

        def focusOutEvent(self, event):
            self._cluster._on_pointer_leave()
            super().focusOutEvent(event)

        def paintEvent(self, event):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            w = float(self.width())
            h = float(self.height())
            d = min(w, h) - 1.5
            rect = QRectF((w - d) / 2.0, (h - d) / 2.0, d, d)

            # Superellipse squircle radius: 4.5px at rest -> 6.0px expanded
            prog = self._cluster._progress
            squircle_r = 4.5 + (6.0 - 4.5) * prog
            squircle_r = min(squircle_r, d * 0.44)

            tokens = self._cluster._tokens
            show_color = self._cluster.effective_colored
            if show_color:
                fill = QColor(self._active_color)
                if self._pressed:
                    fill = fill.darker(118)
                outline = _qcolor_rgba(tokens.get("squircle_outline"), (255, 255, 255, 61))
                inner_ring = _qcolor_rgba(tokens.get("squircle_inner"), (0, 0, 0, 82))
            else:
                fill = _qcolor_rgba(tokens.get("inactive_fill"), (77, 81, 92, 255))
                outline = _qcolor_rgba(tokens.get("inactive_outline"), (255, 255, 255, 36))
                inner_ring = None

            # Base squircle fill + subtle Liquid Glass top depth sheen
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(fill)
            p.drawRoundedRect(rect, squircle_r, squircle_r)

            if show_color:
                sheen = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                sheen.setColorAt(0.0, QColor(255, 255, 255, 58))
                sheen.setColorAt(0.45, QColor(255, 255, 255, 0))
                sheen.setColorAt(1.0, QColor(0, 0, 0, 26))
                p.setBrush(sheen)
                p.drawRoundedRect(rect, squircle_r, squircle_r)

            # Inner subtle ring (inset 0 0 0 1px ...)
            if inner_ring is not None:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(inner_ring, 1.0))
                inner_rect = rect.adjusted(0.85, 0.85, -0.85, -0.85)
                p.drawRoundedRect(inner_rect, max(2.0, squircle_r - 0.8), max(2.0, squircle_r - 0.8))

            # Crisp outer squircle outline (1.25px)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(outline, 1.25))
            p.drawRoundedRect(rect, squircle_r, squircle_r)

            if self.hasFocus():
                focus_c = _qcolor_rgba(tokens.get("focus_ring"), (255, 255, 255, 200))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(focus_c, 1.5))
                p.drawRoundedRect(rect.adjusted(-1.2, -1.2, 1.2, 1.2), squircle_r + 1.0, squircle_r + 1.0)

            if self._glyph_opacity > 0.01:
                glyph_color = QColor(25, 16, 12, int(217 * self._glyph_opacity))  # rgba(25,16,12,0.85)
                p.setPen(glyph_color)
                font = QFont()
                font.setPixelSize(max(9, int(round(d * 0.68))))
                font.setBold(True)
                p.setFont(font)
                p.drawText(
                    QRectF(rect.x(), rect.y() - 0.4, rect.width(), rect.height()),
                    Qt.AlignmentFlag.AlignCenter,
                    self._glyph,
                )
            p.end()


    class TrafficLightClusterWidget(QWidget):
        """macOS / iPadOS 27 squircle traffic-light window controls container."""

        REST_SIZE = 14
        REST_GAP = 8
        HOVER_SCALE = 1.15
        HOVER_GAP = 10
        TOUCH_SCALE = 1.35
        TOUCH_GAP = 12
        TOUCH_PAD_X = 10
        TOUCH_PAD_Y = 6
        TOUCH_COLLAPSE_MS = 3500

        def __init__(
            self,
            on_close: Callable[[], None],
            on_minimize: Callable[[], None],
            on_zoom: Callable[[], None],
            parent: Optional[QWidget] = None,
            tokens: Optional[Dict[str, object]] = None,
        ):
            super().__init__(parent)
            self._actions = {
                "close": on_close,
                "minimize": on_minimize,
                "zoom": on_zoom,
            }
            self._tokens: Dict[str, object] = dict(tokens or DARK_TOKENS)
            self._window_active = True
            self._touch_expanded = False
            self._hover_active = False
            self._progress = 0.0
            self._target_mode = "rest"  # "rest" | "hover" | "touch"
            self._filter_installed = False

            self.setAccessibleName("Window controls")
            self.setMouseTracking(True)
            self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            slot_w = self.REST_SIZE * 3 + self.REST_GAP * 2 + 8
            self.setFixedSize(slot_w, 28)

            self._pill = _TrafficPillOverlay(self)

            self.close_btn = _TrafficDotButton("#ff5f57", "×", "Close window", self, "close")
            self.min_btn = _TrafficDotButton("#febc2e", "−", "Minimize window", self, "minimize")
            self.max_btn = _TrafficDotButton("#28c840", "↗", "Zoom window", self, "zoom")
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.setParent(self._pill)

            self._anim = QVariantAnimation(self)
            self._anim.setDuration(150)
            self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
            self._anim.valueChanged.connect(self._on_anim_value)

            self._collapse_timer = QTimer(self)
            self._collapse_timer.setSingleShot(True)
            self._collapse_timer.setInterval(self.TOUCH_COLLAPSE_MS)
            self._collapse_timer.timeout.connect(self.collapse_touch)

            self._sync_pill_geometry()
            tracker = _KeyWindowTracker.get()
            if tracker is not None:
                tracker.register(self)

        @property
        def is_touch_expanded(self) -> bool:
            return self._touch_expanded

        @property
        def is_window_active(self) -> bool:
            return self._window_active

        @property
        def effective_colored(self) -> bool:
            """Full color when window is key, hovered (hover-to-wake), or touch-expanded."""
            return self._window_active or self._hover_active or self._touch_expanded

        def set_theme(self, tokens: Dict[str, object]) -> None:
            self._tokens = dict(tokens)
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.update()
            self._pill.update()

        def set_window_active(self, active: bool) -> None:
            active_bool = bool(active)
            if active_bool == self._window_active:
                return
            self._window_active = active_bool
            host = self.window()
            if host is not None:
                host.setProperty("is-inactive", not active_bool)
            parent = self.parentWidget()
            if parent is not None:
                parent.setProperty("is-inactive", not active_bool)
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.update()
            self._pill.update()

        def _run_action(self, action_name: str) -> None:
            fn = self._actions.get(action_name)
            if callable(fn):
                fn()

        def _on_pointer_enter(self) -> None:
            if self._touch_expanded:
                return
            self._hover_active = True
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.update()
            self._animate_to("hover")

        def _on_pointer_leave(self) -> None:
            if self._touch_expanded:
                return
            QTimer.singleShot(25, self, self._maybe_end_hover)

        def _maybe_end_hover(self) -> None:
            if self._touch_expanded:
                return
            if not (
                self.underMouse()
                or self._pill.underMouse()
                or any(b.hasFocus() for b in (self.close_btn, self.min_btn, self.max_btn))
            ):
                self._hover_active = False
                for b in (self.close_btn, self.min_btn, self.max_btn):
                    b.update()
                self._animate_to("rest")

        def _handle_touch_tap(self, action_name: Optional[str]) -> bool:
            if not self._touch_expanded:
                self.expand_touch()
                return True
            if action_name:
                self.collapse_touch()
                self._run_action(action_name)
                return True
            self._collapse_timer.start()
            return True

        def expand_touch(self) -> None:
            self._touch_expanded = True
            self._hover_active = False
            self._install_outside_filter()
            self._collapse_timer.start()
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.update()
            self._animate_to("touch")

        def collapse_touch(self) -> None:
            if not self._touch_expanded and self._target_mode != "touch":
                return
            self._touch_expanded = False
            self._collapse_timer.stop()
            self._remove_outside_filter()
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.update()
            self._animate_to("rest")

        def _install_outside_filter(self) -> None:
            app = QApplication.instance()
            if app is not None and not self._filter_installed:
                app.installEventFilter(self)
                self._filter_installed = True

        def _remove_outside_filter(self) -> None:
            app = QApplication.instance()
            if app is not None and self._filter_installed:
                try:
                    app.removeEventFilter(self)
                except Exception:
                    pass
                self._filter_installed = False

        def eventFilter(self, obj, ev):
            if self._touch_expanded and ev.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.TouchBegin):
                try:
                    gp = ev.globalPosition().toPoint() if hasattr(ev, "globalPosition") else ev.globalPos()
                    local_pill = self._pill.mapFromGlobal(gp)
                    local_slot = self.mapFromGlobal(gp)
                    if not self._pill.rect().contains(local_pill) and not self.rect().contains(local_slot):
                        self.collapse_touch()
                except Exception:
                    pass
            return super().eventFilter(obj, ev)

        def _animate_to(self, mode: str) -> None:
            self._target_mode = mode
            target = 0.0 if mode == "rest" else 1.0
            self._anim.stop()
            if abs(target - self._progress) < 0.005:
                self._on_anim_value(target)
                return
            self._anim.setStartValue(self._progress)
            self._anim.setEndValue(target)
            self._anim.start()

        def _on_anim_value(self, val) -> None:
            self._progress = float(val)
            self._sync_pill_geometry()

        def _current_metrics(self) -> tuple[float, float, float, float]:
            t = self._progress
            if self._target_mode == "touch" or self._touch_expanded:
                scale = 1.0 + (self.TOUCH_SCALE - 1.0) * t
                gap = self.REST_GAP + (self.TOUCH_GAP - self.REST_GAP) * t
                pad_x = self.TOUCH_PAD_X * t
                pad_y = self.TOUCH_PAD_Y * t
            elif self._target_mode == "hover" or (self._hover_active and t > 0.0):
                scale = 1.0 + (self.HOVER_SCALE - 1.0) * t
                gap = self.REST_GAP + (self.HOVER_GAP - self.REST_GAP) * t
                pad_x = 0.0
                pad_y = 0.0
            else:
                scale = 1.0 + (self.HOVER_SCALE - 1.0) * t
                gap = self.REST_GAP + (self.HOVER_GAP - self.REST_GAP) * t
                pad_x = 0.0
                pad_y = 0.0
            return scale, gap, pad_x, pad_y

        def _sync_pill_geometry(self) -> None:
            scale, gap, pad_x, pad_y = self._current_metrics()
            dot_d = self.REST_SIZE * scale
            btn_s = max(self.REST_SIZE, int(round(dot_d + 2)))
            gap_i = int(round(gap))
            px_i = int(round(pad_x))
            py_i = int(round(pad_y))

            pill_w = px_i * 2 + btn_s * 3 + gap_i * 2
            pill_h = py_i * 2 + btn_s + 2

            host = self.window()
            if host is None or host is self:
                host = self.parentWidget()
            if host is not None and self._pill.parentWidget() is not host:
                self._pill.setParent(host)

            anchor_global = self.mapTo(host, self.rect().topLeft()) if host is not None else self.rect().topLeft()
            cy = anchor_global.y() + self.height() // 2
            px = max(2, anchor_global.x() + 4 - px_i)
            py = max(2, cy - pill_h // 2)

            is_touch_vis = bool(self._touch_expanded or (self._target_mode == "touch" and self._progress > 0.05))
            state_key = (px, py, pill_w, pill_h, round(self._progress, 3), is_touch_vis)
            if getattr(self, "_last_pill_state", None) == state_key:
                return
            self._last_pill_state = state_key

            self._pill.setGeometry(px, py, pill_w, pill_h)
            self._pill.set_visual_state(self._progress, is_touch_vis)
            self._pill.raise_()
            self._pill.show()

            x = px_i
            y = (pill_h - btn_s) // 2
            for b in (self.close_btn, self.min_btn, self.max_btn):
                b.setGeometry(x, y, btn_s, btn_s)
                b.set_glyph_opacity(self._progress)
                b.update()
                x += btn_s + gap_i

        def moveEvent(self, event):
            super().moveEvent(event)
            self._sync_pill_geometry()

        def resizeEvent(self, event):
            super().resizeEvent(event)
            self._sync_pill_geometry()

        def showEvent(self, event):
            super().showEvent(event)
            self._sync_pill_geometry()

        def enterEvent(self, event):
            self._on_pointer_enter()
            super().enterEvent(event)

        def leaveEvent(self, event):
            self._on_pointer_leave()
            super().leaveEvent(event)

        def event(self, ev):
            if ev.type() == QEvent.Type.TouchBegin:
                self._handle_touch_tap(None)
                ev.accept()
                return True
            return super().event(ev)

        def mousePressEvent(self, event):
            if event.button() == Qt.MouseButton.LeftButton:
                event.accept()
                if os.environ.get("CAT_BROWSER_TOUCH_MODE") == "1":
                    self._handle_touch_tap(None)
                return
            event.accept()

        def mouseMoveEvent(self, event):
            event.accept()

        def mouseReleaseEvent(self, event):
            event.accept()

        def closeEvent(self, event):
            self._remove_outside_filter()
            self._collapse_timer.stop()
            self._anim.stop()
            super().closeEvent(event)


    class _TrafficPillOverlay(QWidget):
        """Floating overlay child anchored on the top-level window so expansion never clips."""

        def __init__(self, cluster: TrafficLightClusterWidget):
            super().__init__(cluster.parentWidget())
            self._cluster = cluster
            self._progress = 0.0
            self._is_touch = False
            self.setMouseTracking(True)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
            self.setAttribute(Qt.WidgetAttribute.WA_AcceptTouchEvents, True)

        def set_visual_state(self, progress: float, is_touch: bool) -> None:
            self._progress = float(progress)
            self._is_touch = bool(is_touch)
            self.update()

        def enterEvent(self, event):
            self._cluster._on_pointer_enter()
            super().enterEvent(event)

        def leaveEvent(self, event):
            self._cluster._on_pointer_leave()
            super().leaveEvent(event)

        def mousePressEvent(self, event):
            event.accept()
            if event.button() == Qt.MouseButton.LeftButton and self._cluster.is_touch_expanded:
                self._cluster._handle_touch_tap(None)

        def mouseMoveEvent(self, event):
            event.accept()

        def mouseReleaseEvent(self, event):
            event.accept()

        def event(self, ev):
            if ev.type() == QEvent.Type.TouchBegin:
                self._cluster._handle_touch_tap(None)
                ev.accept()
                return True
            return super().event(ev)

        def paintEvent(self, event):
            if not self._is_touch or self._progress <= 0.02:
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
            t = self._progress
            tokens = self._cluster._tokens
            r = QRectF(1.0, 1.0, self.width() - 2.0, self.height() - 2.0)
            radius = min(10.0, r.height() * 0.36)

            bg_c = _qcolor_rgba(tokens.get("touch_pill_bg"), (22, 26, 36, 235))
            bd_c = _qcolor_rgba(tokens.get("touch_pill_border"), (255, 255, 255, 36))
            sh_c = _qcolor_rgba(tokens.get("touch_pill_shadow"), (0, 0, 0, 115))
            bg_c.setAlpha(int(round(bg_c.alpha() * t)))
            bd_c.setAlpha(int(round(bd_c.alpha() * t)))
            sh_c.setAlpha(int(round(sh_c.alpha() * 0.45 * t)))

            # Soft outer shadow (avoids QGraphicsDropShadowEffect GPU overhead)
            p.setBrush(sh_c)
            p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(r.adjusted(-1.0, 0.5, 1.0, 2.5), radius + 1.0, radius + 1.0)
            # Themed frosted glass squircle container
            p.setBrush(bg_c)
            p.setPen(QPen(bd_c, 1.0))
            p.drawRoundedRect(r, radius, radius)
            p.end()

else:

    class TrafficLightClusterWidget:  # type: ignore
        def __init__(self, *args, **kwargs):
            pass
