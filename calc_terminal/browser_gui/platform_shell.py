"""OS-specific native window shell isolating Windows, macOS, Linux, and optional Android.

- Windows: Pure Win32 window (`WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN | WS_CLIPSIBLINGS`,
  `WM_ERASEBKGND` returning 1, NEVER `WS_EX_COMPOSITED`), DPI-aware client bounds,
  WebView2 extension-free browser args keeping GPU video decode / MSE / EME / WebGL ON.
- macOS: AppKit `NSWindow` + content `NSView` handle (requires PyObjC AppKit).
- Linux: `wryview.ensure_gtk_init()`, `WindowHandleKind.Gtk` for Wayland/X11, and
  `wryview.pump_events()` every 16 ms when outer loop is not GTK.
- Android: Optional `pywebview` v6 shell adapter keeping the exact same `cat://` UI
  bundle with the vertical tab rail collapsed into a slide-over drawer.
"""

from __future__ import annotations

import logging
import os
import queue
import sys
from pathlib import Path
from typing import Callable, Optional, Tuple

logger = logging.getLogger("cat_browser.platform")

# Hardware GPU acceleration, hardware video decode, MSE/EME codecs, and WebGL stay ON.
# Only extensions, Edge bloat/telemetry, and runaway renderer/heap growth are trimmed.
WEBVIEW2_SAFE_ARGS = (
    "--disable-extensions "
    "--disable-component-extensions-with-background-pages "
    "--disable-background-networking "
    "--disable-component-update "
    "--disable-sync "
    "--disable-default-apps "
    "--disable-save-password-bubble "
    "--disable-features=msEdgeSidebar,msEdgeShopping,msEdgeTranslate,OptimizationHints,MediaRouter,AutofillServerCommunication "
    "--renderer-process-limit=3 "
    "--js-flags=--max-old-space-size=384"
)


_BLOCKED_DEBUG_FLAGS = (
    "--remote-debugging-port",
    "--remote-debugging-pipe",
    "--remote-debugging-address",
    "--remote-allow-origins",
    "--inspect",
    "--inspect-brk",
)


def _strip_debug_flags(raw_args: str) -> str:
    tokens = []
    for tok in str(raw_args or "").split():
        low = tok.lower()
        if any(low == flag or low.startswith(flag + "=") for flag in _BLOCKED_DEBUG_FLAGS):
            continue
        tokens.append(tok)
    return " ".join(tokens)


def configure_native_runtime_env() -> None:
    """Apply extension-free, remote-debug-blocked native WebView flags before first WebContext."""
    if sys.platform == "win32":
        existing = _strip_debug_flags(os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", ""))
        if "--disable-extensions" not in existing:
            os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
                f"{existing} {WEBVIEW2_SAFE_ARGS}".strip() if existing else WEBVIEW2_SAFE_ARGS
            )
        else:
            os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = existing
    elif sys.platform.startswith("linux"):
        try:
            import wryview
            wryview.ensure_gtk_init()
        except Exception:
            pass


def default_user_data_dir() -> str:
    """Single shared WebContext directory across all tabs (prevents multi-env RAM bloat)."""
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "CATBrowser" / "WebView2Profile"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "CATBrowser" / "Profile"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share"))) / "cat-browser" / "profile"
    base.mkdir(parents=True, exist_ok=True)
    return str(base)


def detect_platform() -> str:
    override = os.environ.get("CAT_BROWSER_PLATFORM", "").strip().lower()
    if override in ("windows", "win32", "macos", "darwin", "linux", "android"):
        return {"win32": "windows", "darwin": "macos"}.get(override, override)
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    if "ANDROID_ROOT" in os.environ or "ANDROID_DATA" in os.environ:
        return "android"
    return "linux"


def get_parent_hwnd_kind():
    """Return wryview WindowHandleKind matched to the current OS."""
    import wryview
    plat = detect_platform()
    if plat == "linux":
        return wryview.WindowHandleKind.Gtk
    if plat == "macos":
        return wryview.WindowHandleKind.AppKit
    return wryview.WindowHandleKind.Win32


class BasePlatformShell:
    """Common shell interface consumed by `wry_browser.py`."""

    is_drawer_mode: bool = False

    def __init__(self, title: str, width: int = 1280, height: int = 820):
        self.title = title
        self._width = int(width)
        self._height = int(height)
        self.on_resize: Optional[Callable[[int, int], None]] = None
        self.on_close: Optional[Callable[[], None]] = None
        self.on_tick_200ms: Optional[Callable[[], None]] = None
        self.on_tick_16ms: Optional[Callable[[], None]] = None
        self._main_queue: "queue.Queue[Callable[[], None]]" = queue.Queue()

    @property
    def handle(self) -> int:
        raise NotImplementedError

    def client_size(self) -> Tuple[int, int]:
        return self._width, self._height

    def post_to_main(self, fn: Callable[[], None]) -> None:
        self._main_queue.put(fn)

    def _drain_queue(self) -> None:
        for _ in range(64):
            try:
                fn = self._main_queue.get_nowait()
            except queue.Empty:
                break
            try:
                fn()
            except Exception:
                logger.exception("Main-thread callback failed")

    def set_title(self, title: str) -> None:
        self.title = title

    def minimize(self) -> None:
        pass

    def toggle_maximize(self) -> None:
        pass

    def start_drag(self) -> None:
        pass

    def close(self) -> None:
        pass

    def run(self) -> int:
        raise NotImplementedError


if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _LRESULT = ctypes.c_ssize_t
    _WNDPROC = ctypes.WINFUNCTYPE(_LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)

    _WM_DESTROY = 0x0002
    _WM_SIZE = 0x0005
    _WM_CLOSE = 0x0010
    _WM_ERASEBKGND = 0x0014
    _WM_GETMINMAXINFO = 0x0024
    _WM_NCCALCSIZE = 0x0083
    _WM_NCHITTEST = 0x0084
    _WM_TIMER = 0x0113
    _WM_SYSCOMMAND = 0x0112
    _WM_DPICHANGED = 0x02E0
    _WM_NCLBUTTONDOWN = 0x00A1
    _WM_APP_DRAIN = 0x8001
    _MONITOR_DEFAULTTONEAREST = 2
    _CS_DBLCLKS = 0x0008
    _SM_CXICON = 11
    _SM_CYICON = 12
    _SM_CXSMICON = 49
    _SM_CYSMICON = 50
    _ICON_SMALL = 0
    _ICON_BIG = 1
    _WM_SETICON = 0x0080
    _HTCLIENT = 1
    _HTCAPTION = 2
    _HTLEFT = 10
    _HTRIGHT = 11
    _HTTOP = 12
    _HTTOPLEFT = 13
    _HTTOPRIGHT = 14
    _HTBOTTOM = 15
    _HTBOTTOMLEFT = 16
    _HTBOTTOMRIGHT = 17
    _SM_CXSIZEFRAME = 32
    _SM_CYSIZEFRAME = 33
    _SM_CXPADDEDBORDER = 92
    _SWP_NOSIZE = 0x0001
    _SWP_NOMOVE = 0x0002
    _SWP_NOZORDER = 0x0004
    _SWP_FRAMECHANGED = 0x0020
    _WS_OVERLAPPEDWINDOW = 0x00CF0000
    _WS_CLIPCHILDREN = 0x02000000
    _WS_CLIPSIBLINGS = 0x04000000
    _WS_VISIBLE = 0x10000000
    _WS_EX_COMPOSITED = 0x02000000  # Explicitly NEVER set!
    _SW_MINIMIZE = 6
    _SW_MAXIMIZE = 3
    _SW_RESTORE = 9

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [
            ("rgrc", wintypes.RECT * 3),
            ("lppos", ctypes.c_void_p),
        ]

    class _MINMAXINFO(ctypes.Structure):
        _fields_ = [
            ("ptReserved", wintypes.POINT),
            ("ptMaxSize", wintypes.POINT),
            ("ptMaxPosition", wintypes.POINT),
            ("ptMinTrackSize", wintypes.POINT),
            ("ptMaxTrackSize", wintypes.POINT),
        ]

    class _MONITORINFO(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", wintypes.RECT),
            ("rcWork", wintypes.RECT),
            ("dwFlags", wintypes.DWORD),
        ]

    class _WNDCLASSEXW(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.UINT),
            ("style", wintypes.UINT),
            ("lpfnWndProc", _WNDPROC),
            ("cbClsExtra", ctypes.c_int),
            ("cbWndExtra", ctypes.c_int),
            ("hInstance", wintypes.HINSTANCE),
            ("hIcon", wintypes.HICON),
            ("hCursor", wintypes.HICON),
            ("hbrBackground", wintypes.HBRUSH),
            ("lpszMenuName", wintypes.LPCWSTR),
            ("lpszClassName", wintypes.LPCWSTR),
            ("hIconSm", wintypes.HICON),
        ]

    class WindowsShell(BasePlatformShell):
        """Pure Win32 host window with zero flicker and explicit 64-bit ctypes signatures."""

        def __init__(self, title: str = "CAT Browser", width: int = 1280, height: int = 820):
            super().__init__(title, width, height)
            configure_native_runtime_env()
            self._user32 = ctypes.windll.user32
            self._gdi32 = ctypes.windll.gdi32
            self._kernel32 = ctypes.windll.kernel32
            self._setup_signatures()
            self._enable_dpi_awareness()
            self._set_app_user_model_id()

            self._hwnd = 0
            self._dpi_scale = 1.0
            self._closed = False
            self._hicon_big = None
            self._hicon_small = None
            self._hinst = self._kernel32.GetModuleHandleW(None)
            self._bg_brush = self._gdi32.CreateSolidBrush(0x00140E0B)  # COLORREF BGR for #0b0e14
            self._wndproc_ref = _WNDPROC(self._wndproc)
            self._preload_class_icons()

            cls_name = f"CATBrowserWryHost_{id(self)}"
            wc = _WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(_WNDCLASSEXW)
            wc.style = _CS_DBLCLKS
            wc.lpfnWndProc = self._wndproc_ref
            wc.hInstance = self._hinst
            wc.hIcon = self._hicon_big
            wc.hIconSm = self._hicon_small
            wc.hCursor = self._user32.LoadCursorW(None, ctypes.cast(32512, wintypes.LPCWSTR))
            wc.hbrBackground = self._bg_brush
            wc.lpszClassName = cls_name
            self._class_name = cls_name
            self._user32.RegisterClassExW(ctypes.byref(wc))

            # Strictly WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN | WS_CLIPSIBLINGS; NEVER WS_EX_COMPOSITED.
            style = _WS_OVERLAPPEDWINDOW | _WS_CLIPCHILDREN | _WS_CLIPSIBLINGS | _WS_VISIBLE
            ex_style = 0
            assert not (ex_style & _WS_EX_COMPOSITED)
            self._hwnd = int(self._user32.CreateWindowExW(
                ex_style,
                cls_name,
                title,
                style,
                100,
                80,
                int(width),
                int(height),
                None,
                None,
                self._hinst,
                None,
            ) or 0)
            if not self._hwnd:
                raise RuntimeError("Failed to create Win32 host window for CAT Browser")

            self._apply_dark_dwm_frame()
            self._load_window_icon()
            self._apply_window_app_identity()
            self._refresh_dpi_scale()
            # Convert requested logical (width, height) into physical pixels clamped to the monitor work area.
            try:
                if self._dpi_scale > 1.05:
                    wa = wintypes.RECT()
                    self._user32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.POINTER(wintypes.RECT), wintypes.UINT]
                    if self._user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(wa), 0):  # SPI_GETWORKAREA
                        max_w = max(640, (wa.right - wa.left) - 40)
                        max_h = max(480, (wa.bottom - wa.top) - 40)
                    else:
                        max_w, max_h = int(width * self._dpi_scale), int(height * self._dpi_scale)
                    phys_w = min(max_w, int(round(width * self._dpi_scale)))
                    phys_h = min(max_h, int(round(height * self._dpi_scale)))
                    self._user32.SetWindowPos(
                        wintypes.HWND(self._hwnd), None, 40, 28, phys_w, phys_h,
                        _SWP_NOZORDER | _SWP_FRAMECHANGED,
                    )
            except Exception:
                pass
            self._width, self._height = self.client_size()
            self._user32.SetTimer(wintypes.HWND(self._hwnd), 1, 200, None)

        def _setup_signatures(self) -> None:
            u, g, k = self._user32, self._gdi32, self._kernel32
            u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.DefWindowProcW.restype = _LRESULT
            u.CreateWindowExW.argtypes = [
                wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
            ]
            u.CreateWindowExW.restype = wintypes.HWND
            u.RegisterClassExW.argtypes = [ctypes.POINTER(_WNDCLASSEXW)]
            u.RegisterClassExW.restype = wintypes.ATOM
            u.LoadCursorW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
            u.LoadCursorW.restype = wintypes.HICON
            u.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]
            u.LoadImageW.restype = wintypes.HANDLE
            u.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            u.GetClientRect.restype = wintypes.BOOL
            u.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
            u.GetWindowRect.restype = wintypes.BOOL
            u.SetWindowPos.argtypes = [
                wintypes.HWND, wintypes.HWND,
                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT,
            ]
            u.SetWindowPos.restype = wintypes.BOOL
            u.SetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPCWSTR]
            u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            u.IsZoomed.argtypes = [wintypes.HWND]
            u.IsZoomed.restype = wintypes.BOOL
            u.ReleaseCapture.argtypes = []
            u.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
            u.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]
            u.DestroyWindow.argtypes = [wintypes.HWND]
            u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            u.MonitorFromWindow.restype = wintypes.HANDLE
            u.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MONITORINFO)]
            u.GetMonitorInfoW.restype = wintypes.BOOL
            g.CreateSolidBrush.argtypes = [wintypes.DWORD]
            g.CreateSolidBrush.restype = wintypes.HBRUSH
            g.DeleteObject.argtypes = [wintypes.HGDIOBJ]
            k.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
            k.GetModuleHandleW.restype = wintypes.HMODULE

        def _enable_dpi_awareness(self) -> None:
            try:
                self._user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
                self._user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
                self._user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
            except Exception:
                pass

        def _refresh_dpi_scale(self) -> None:
            try:
                self._user32.GetDpiForWindow.argtypes = [wintypes.HWND]
                self._user32.GetDpiForWindow.restype = wintypes.UINT
                dpi = self._user32.GetDpiForWindow(wintypes.HWND(self._hwnd)) or 96
                self._dpi_scale = max(1.0, float(dpi) / 96.0)
            except Exception:
                self._dpi_scale = 1.0

        def _apply_dark_dwm_frame(self) -> None:
            try:
                dwmapi = ctypes.windll.dwmapi
                dwmapi.DwmSetWindowAttribute.argtypes = [wintypes.HWND, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
                dark = ctypes.c_int(1)
                dwmapi.DwmSetWindowAttribute(wintypes.HWND(self._hwnd), 20, ctypes.byref(dark), ctypes.sizeof(dark))
                corners = ctypes.c_int(2)  # DWMWCP_ROUND
                dwmapi.DwmSetWindowAttribute(wintypes.HWND(self._hwnd), 33, ctypes.byref(corners), ctypes.sizeof(corners))
                # Extend 1px frame into client area so Windows 11 keeps native drop shadow
                # and rounded corners even with WM_NCCALCSIZE removing the native title bar.
                dwmapi.DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(_MARGINS)]
                margins = _MARGINS(1, 1, 1, 1)
                dwmapi.DwmExtendFrameIntoClientArea(wintypes.HWND(self._hwnd), ctypes.byref(margins))
                # Force frame recalculation immediately so native title bar disappears on frame 0.
                self._user32.SetWindowPos(
                    wintypes.HWND(self._hwnd), None, 0, 0, 0, 0,
                    _SWP_FRAMECHANGED | _SWP_NOMOVE | _SWP_NOSIZE | _SWP_NOZORDER,
                )
            except Exception:
                pass

        def _frame_border_px(self) -> tuple[int, int]:
            try:
                self._user32.GetDpiForWindow.argtypes = [wintypes.HWND]
                self._user32.GetDpiForWindow.restype = wintypes.UINT
                dpi = self._user32.GetDpiForWindow(wintypes.HWND(self._hwnd)) or 96
                self._user32.GetSystemMetricsForDpi.argtypes = [ctypes.c_int, wintypes.UINT]
                self._user32.GetSystemMetricsForDpi.restype = ctypes.c_int
                pad = self._user32.GetSystemMetricsForDpi(_SM_CXPADDEDBORDER, dpi)
                fx = self._user32.GetSystemMetricsForDpi(_SM_CXSIZEFRAME, dpi) + pad
                fy = self._user32.GetSystemMetricsForDpi(_SM_CYSIZEFRAME, dpi) + pad
                return max(4, fx), max(4, fy)
            except Exception:
                return 8, 8

        def _set_app_user_model_id(self) -> None:
            """Assign explicit AppUserModelID so Windows taskbar shows CAT Browser's own icon."""
            try:
                shell32 = ctypes.windll.shell32
                shell32.SetCurrentProcessExplicitAppUserModelID.argtypes = [wintypes.LPCWSTR]
                shell32.SetCurrentProcessExplicitAppUserModelID.restype = ctypes.c_long
                shell32.SetCurrentProcessExplicitAppUserModelID("CAT.Browser.App.v1")
            except Exception:
                pass

        def _apply_window_app_identity(self) -> None:
            """Stamp Windows AppUserModel relaunch properties directly on the HWND
            so Taskbar, Alt+Tab, and pinning identify the window as CAT Browser."""
            try:
                shell32 = ctypes.windll.shell32
                ole32 = ctypes.windll.ole32
                local_app = os.environ.get("LOCALAPPDATA") or os.path.expanduser(r"~\AppData\Local")
                exe_path = os.environ.get("CAT_BROWSER_EXE") or os.path.join(local_app, "Programs", "CAT", "CATBrowser.exe")
                ico_path = os.path.join(local_app, "Programs", "CAT", "cat_browser.ico")
                if not os.path.isfile(ico_path):
                    ico_path = str(Path(__file__).resolve().parent.parent / "cat_browser.ico")

                class _GUID(ctypes.Structure):
                    _fields_ = [
                        ("Data1", wintypes.DWORD),
                        ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD),
                        ("Data4", ctypes.c_ubyte * 8),
                    ]

                class _PROPERTYKEY(ctypes.Structure):
                    _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]

                class _PROPVARIANT(ctypes.Structure):
                    _fields_ = [
                        ("vt", wintypes.WORD),
                        ("wReserved1", wintypes.WORD),
                        ("wReserved2", wintypes.WORD),
                        ("wReserved3", wintypes.WORD),
                        ("ptr", ctypes.c_void_p),
                        ("pad", ctypes.c_uint64),
                    ]

                def _guid_from_str(s: str) -> _GUID:
                    g = _GUID()
                    ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(_GUID)]
                    ole32.CLSIDFromString.restype = ctypes.c_long
                    ole32.CLSIDFromString(s, ctypes.byref(g))
                    return g

                iid_ps = _guid_from_str("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
                fmtid_aumid = _guid_from_str("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}")

                store_ptr = ctypes.c_void_p()
                shell32.SHGetPropertyStoreForWindow.argtypes = [
                    wintypes.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p),
                ]
                shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long
                hr = shell32.SHGetPropertyStoreForWindow(wintypes.HWND(self._hwnd), ctypes.byref(iid_ps), ctypes.byref(store_ptr))
                if hr != 0 or not store_ptr.value:
                    return

                vtbl = ctypes.cast(store_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                _SetValue = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT))(vtbl[6])
                _Commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
                _Release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])

                def _set_str(pid: int, text: str) -> None:
                    buf = ctypes.create_unicode_buffer(text)
                    pv = _PROPVARIANT()
                    pv.vt = 31  # VT_LPWSTR
                    pv.ptr = ctypes.cast(buf, ctypes.c_void_p)
                    pk = _PROPERTYKEY(fmtid_aumid, pid)
                    _SetValue(store_ptr, ctypes.byref(pk), ctypes.byref(pv))

                _set_str(5, "CAT.Browser.App.v1")
                _set_str(4, "CAT Browser")
                if os.path.isfile(exe_path):
                    _set_str(2, f'"{exe_path}"')
                    _set_str(3, f"{exe_path},0")
                elif os.path.isfile(ico_path):
                    _set_str(3, f"{ico_path},0")
                _Commit(store_ptr)
                _Release(store_ptr)
            except Exception:
                pass

        def _preload_class_icons(self) -> None:
            try:
                ico = Path(__file__).resolve().parent.parent / "cat_browser.ico"
                if not ico.is_file():
                    return
                self._user32.GetSystemMetrics.argtypes = [ctypes.c_int]
                self._user32.GetSystemMetrics.restype = ctypes.c_int
                cx_big = max(32, int(self._user32.GetSystemMetrics(_SM_CXICON) or 48))
                cy_big = max(32, int(self._user32.GetSystemMetrics(_SM_CYICON) or 48))
                cx_sm = max(16, int(self._user32.GetSystemMetrics(_SM_CXSMICON) or 16))
                cy_sm = max(16, int(self._user32.GetSystemMetrics(_SM_CYSMICON) or 16))
                # IMAGE_ICON=1, LR_LOADFROMFILE=0x0010
                self._hicon_big = self._user32.LoadImageW(None, str(ico), 1, cx_big, cy_big, 0x0010)
                self._hicon_small = self._user32.LoadImageW(None, str(ico), 1, cx_sm, cy_sm, 0x0010)
            except Exception:
                pass

        def _load_window_icon(self) -> None:
            try:
                if not self._hicon_big or not self._hicon_small:
                    self._preload_class_icons()
                if self._hicon_small:
                    self._user32.SendMessageW(wintypes.HWND(self._hwnd), _WM_SETICON, _ICON_SMALL, int(self._hicon_small))
                if self._hicon_big:
                    self._user32.SendMessageW(wintypes.HWND(self._hwnd), _WM_SETICON, _ICON_BIG, int(self._hicon_big))
            except Exception:
                pass

        @property
        def handle(self) -> int:
            return self._hwnd

        @property
        def dpi_scale(self) -> float:
            return self._dpi_scale

        def client_size(self) -> Tuple[int, int]:
            rect = wintypes.RECT()
            if self._hwnd and self._user32.GetClientRect(wintypes.HWND(self._hwnd), ctypes.byref(rect)):
                # wryview expects logical pixels on Windows.
                pw = max(1, rect.right - rect.left)
                ph = max(1, rect.bottom - rect.top)
                return max(1, int(round(pw / self._dpi_scale))), max(1, int(round(ph / self._dpi_scale)))
            return self._width, self._height

        def post_to_main(self, fn: Callable[[], None]) -> None:
            super().post_to_main(fn)
            if self._hwnd and not self._closed:
                self._user32.PostMessageW(wintypes.HWND(self._hwnd), _WM_APP_DRAIN, 0, 0)

        def set_title(self, title: str) -> None:
            super().set_title(title)
            if self._hwnd:
                self._user32.SetWindowTextW(wintypes.HWND(self._hwnd), title)

        def minimize(self) -> None:
            if self._hwnd:
                self._user32.ShowWindow(wintypes.HWND(self._hwnd), _SW_MINIMIZE)

        def toggle_maximize(self) -> None:
            if self._hwnd:
                cmd = _SW_RESTORE if self._user32.IsZoomed(wintypes.HWND(self._hwnd)) else _SW_MAXIMIZE
                self._user32.ShowWindow(wintypes.HWND(self._hwnd), cmd)

        def start_drag(self) -> None:
            if self._hwnd:
                self._user32.ReleaseCapture()
                self._user32.SendMessageW(wintypes.HWND(self._hwnd), _WM_NCLBUTTONDOWN, _HTCAPTION, 0)

        def close(self) -> None:
            if self._hwnd and not self._closed:
                self._user32.PostMessageW(wintypes.HWND(self._hwnd), _WM_CLOSE, 0, 0)

        def _monitor_work_area(self, hwnd):
            """Return (rcMonitor, rcWork) for the monitor containing *hwnd*."""
            try:
                hmon = self._user32.MonitorFromWindow(wintypes.HWND(hwnd), _MONITOR_DEFAULTTONEAREST)
                if hmon:
                    mi = _MONITORINFO()
                    mi.cbSize = ctypes.sizeof(_MONITORINFO)
                    if self._user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                        return mi.rcMonitor, mi.rcWork
            except Exception:
                pass
            return None, None

        def _wndproc(self, hwnd, msg, wp, lp):
            if msg == _WM_NCCALCSIZE and wp:
                # Remove the native OS title bar & caption completely while preserving
                # native resize, Snap Layouts, taskbar animations, and exact work-area bounds.
                if self._user32.IsZoomed(wintypes.HWND(hwnd)):
                    params = ctypes.cast(lp, ctypes.POINTER(_NCCALCSIZE_PARAMS)).contents
                    _rc_mon, rc_work = self._monitor_work_area(hwnd)
                    if rc_work is not None:
                        params.rgrc[0].left = rc_work.left
                        params.rgrc[0].top = rc_work.top
                        params.rgrc[0].right = rc_work.right
                        params.rgrc[0].bottom = rc_work.bottom
                    else:
                        fx, fy = self._frame_border_px()
                        params.rgrc[0].left += fx
                        params.rgrc[0].top += fy
                        params.rgrc[0].right -= fx
                        params.rgrc[0].bottom -= fy
                return 0
            if msg == _WM_NCHITTEST and not self._user32.IsZoomed(wintypes.HWND(hwnd)):
                rect = wintypes.RECT()
                if self._user32.GetWindowRect(wintypes.HWND(hwnd), ctypes.byref(rect)):
                    x = ctypes.c_short(lp & 0xFFFF).value
                    y = ctypes.c_short((lp >> 16) & 0xFFFF).value
                    border = max(6, int(round(6 * self._dpi_scale)))
                    left = x < rect.left + border
                    right = x >= rect.right - border
                    top = y < rect.top + border
                    bottom = y >= rect.bottom - border
                    if top and left:
                        return _HTTOPLEFT
                    if top and right:
                        return _HTTOPRIGHT
                    if bottom and left:
                        return _HTBOTTOMLEFT
                    if bottom and right:
                        return _HTBOTTOMRIGHT
                    if left:
                        return _HTLEFT
                    if right:
                        return _HTRIGHT
                    if top:
                        return _HTTOP
                    if bottom:
                        return _HTBOTTOM
                return _HTCLIENT
            if msg == _WM_ERASEBKGND:
                return 1  # Prevent white erase flash on first load / resize.
            if msg == _WM_GETMINMAXINFO and lp:
                mmi = ctypes.cast(lp, ctypes.POINTER(_MINMAXINFO)).contents
                mmi.ptMinTrackSize.x = max(520, int(round(520 * self._dpi_scale)))
                mmi.ptMinTrackSize.y = max(360, int(round(360 * self._dpi_scale)))
                rc_mon, rc_work = self._monitor_work_area(hwnd)
                if rc_mon is not None and rc_work is not None:
                    mmi.ptMaxPosition.x = rc_work.left - rc_mon.left
                    mmi.ptMaxPosition.y = rc_work.top - rc_mon.top
                    mmi.ptMaxSize.x = rc_work.right - rc_work.left
                    mmi.ptMaxSize.y = rc_work.bottom - rc_work.top
                return 0
            if msg == _WM_DPICHANGED and lp:
                self._dpi_scale = max(1.0, float(wp & 0xFFFF) / 96.0)
                suggested = ctypes.cast(lp, ctypes.POINTER(wintypes.RECT)).contents
                self._user32.SetWindowPos(
                    wintypes.HWND(hwnd), None,
                    suggested.left, suggested.top,
                    max(1, suggested.right - suggested.left),
                    max(1, suggested.bottom - suggested.top),
                    _SWP_NOZORDER,
                )
                self._load_window_icon()
                return 0
            if msg == _WM_APP_DRAIN:
                self._drain_queue()
                return 0
            if msg == _WM_TIMER and wp == 1:
                self._drain_queue()
                if self.on_tick_200ms is not None:
                    try:
                        self.on_tick_200ms()
                    except Exception:
                        logger.exception("200ms timer callback failed")
                return 0
            if msg == _WM_SIZE:
                self._refresh_dpi_scale()
                w, h = self.client_size()
                self._width, self._height = w, h
                if self.on_resize is not None:
                    try:
                        self.on_resize(w, h)
                    except Exception:
                        logger.exception("Resize callback failed")
                return 0
            if msg == _WM_CLOSE:
                self._closed = True
                try:
                    self._user32.KillTimer(wintypes.HWND(hwnd), 1)
                except Exception:
                    pass
                if self.on_close is not None:
                    try:
                        self.on_close()
                    except Exception:
                        logger.exception("Close callback failed")
                self._user32.DestroyWindow(wintypes.HWND(hwnd))
                return 0
            if msg == _WM_DESTROY:
                if self._bg_brush:
                    self._gdi32.DeleteObject(self._bg_brush)
                    self._bg_brush = None
                self._user32.PostQuitMessage(0)
                return 0
            return self._user32.DefWindowProcW(hwnd, msg, wp, lp)

        def run(self) -> int:
            msg = wintypes.MSG()
            while self._user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                self._user32.TranslateMessage(ctypes.byref(msg))
                self._user32.DispatchMessageW(ctypes.byref(msg))
            return int(msg.wParam)


class LinuxGtkShell(BasePlatformShell):
    """GTK 3/4 host shell for Linux X11 & Wayland using wryview.WindowHandleKind.Gtk."""

    def __init__(self, title: str = "CAT Browser", width: int = 1280, height: int = 820):
        super().__init__(title, width, height)
        import wryview
        wryview.ensure_gtk_init()
        import gi
        gi.require_version("Gtk", "3.0")
        from gi.repository import GLib, Gtk  # type: ignore

        self._Gtk = Gtk
        self._GLib = GLib
        self._win = Gtk.Window(title=title)
        self._win.set_default_size(width, height)
        self._fixed = Gtk.Fixed()
        self._win.add(self._fixed)
        self._win.connect("destroy", self._handle_destroy)
        self._win.connect("size-allocate", self._handle_resize)
        self._win.show_all()
        self._handle = int(hash(self._fixed))
        # Try extracting underlying GtkWidget pointer for wryview WindowHandleKind.Gtk
        try:
            self._handle = int(self._fixed.__gpointer__)
        except Exception:
            pass
        GLib.timeout_add(200, self._tick_200)
        GLib.timeout_add(16, self._tick_16)

    @property
    def handle(self) -> int:
        return self._handle

    def _tick_16(self) -> bool:
        import wryview
        self._drain_queue()
        wryview.pump_events()
        if self.on_tick_16ms is not None:
            self.on_tick_16ms()
        return True

    def _tick_200(self) -> bool:
        if self.on_tick_200ms is not None:
            self.on_tick_200ms()
        return True

    def _handle_resize(self, _widget, alloc) -> None:
        self._width, self._height = max(1, alloc.width), max(1, alloc.height)
        if self.on_resize is not None:
            self.on_resize(self._width, self._height)

    def _handle_destroy(self, _widget) -> None:
        if self.on_close is not None:
            self.on_close()
        self._Gtk.main_quit()

    def minimize(self) -> None:
        self._win.iconify()

    def toggle_maximize(self) -> None:
        if self._win.is_maximized():
            self._win.unmaximize()
        else:
            self._win.maximize()

    def close(self) -> None:
        self._win.close()

    def run(self) -> int:
        self._Gtk.main()
        return 0


class MacOSAppKitShell(BasePlatformShell):
    """AppKit NSWindow shell for macOS WKWebView."""

    def __init__(self, title: str = "CAT Browser", width: int = 1280, height: int = 820):
        super().__init__(title, width, height)
        from AppKit import (  # type: ignore
            NSApplication,
            NSBackingStoreBuffered,
            NSColor,
            NSMakeRect,
            NSWindow,
            NSWindowStyleMaskClosable,
            NSWindowStyleMaskMiniaturizable,
            NSWindowStyleMaskResizable,
            NSWindowStyleMaskTitled,
        )
        from Foundation import NSTimer  # type: ignore
        import objc  # type: ignore

        self._app = NSApplication.sharedApplication()
        mask = (
            NSWindowStyleMaskTitled
            | NSWindowStyleMaskClosable
            | NSWindowStyleMaskMiniaturizable
            | NSWindowStyleMaskResizable
        )
        self._win = NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            NSMakeRect(120, 120, width, height), mask, NSBackingStoreBuffered, False
        )
        self._win.setTitle_(title)
        self._win.setBackgroundColor_(NSColor.colorWithSRGBRed_green_blue_alpha_(11 / 255.0, 14 / 255.0, 20 / 255.0, 1.0))
        self._win.makeKeyAndOrderFront_(None)
        self._view = self._win.contentView()
        self._handle = int(objc.pyobjc_id(self._view))
        self._NSTimer = NSTimer

    @property
    def handle(self) -> int:
        return self._handle

    def set_title(self, title: str) -> None:
        super().set_title(title)
        self._win.setTitle_(title)

    def minimize(self) -> None:
        self._win.miniaturize_(None)

    def toggle_maximize(self) -> None:
        self._win.zoom_(None)

    def close(self) -> None:
        if self.on_close is not None:
            self.on_close()
        self._win.close()

    def run(self) -> int:
        self._app.run()
        return 0


class AndroidPyWebViewShell(BasePlatformShell):
    """Optional Android build adapter using pywebview v6 with drawer-collapsed rail."""

    is_drawer_mode: bool = True

    def __init__(self, title: str = "CAT Browser", width: int = 412, height: int = 915):
        super().__init__(title, width, height)
        import webview  # type: ignore
        self._webview = webview
        self._win = None

    @property
    def handle(self) -> int:
        return 0

    def open_url(self, url: str) -> None:
        self._win = self._webview.create_window(
            self.title,
            url,
            width=self._width,
            height=self._height,
            background_color="#0b0e14",
        )

    def run(self) -> int:
        self._webview.start(debug=False)
        return 0


def create_platform_shell(title: str = "CAT Browser", width: int = 1280, height: int = 820) -> BasePlatformShell:
    """Create the native OS host shell matching the active platform."""
    plat = detect_platform()
    if plat == "android":
        return AndroidPyWebViewShell(title=title, width=width, height=height)
    if plat == "windows":
        return WindowsShell(title=title, width=width, height=height)
    if plat == "macos":
        return MacOSAppKitShell(title=title, width=width, height=height)
    return LinuxGtkShell(title=title, width=width, height=height)
