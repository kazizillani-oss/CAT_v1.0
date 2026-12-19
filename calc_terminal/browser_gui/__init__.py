"""CAT Browser GUI package — OS-native wryview engine (zero QtWebEngine, zero extensions)."""

from __future__ import annotations

__all__ = ["CATWryBrowser", "launch_wry_browser", "CATBrowserTabs", "VerticalTabRow"]


def __getattr__(name: str):
    # Lazy imports prevent loading PySide6 (~40 MB) when launching the pure wryview engine.
    if name in ("CATWryBrowser", "launch_wry_browser"):
        from . import wry_browser
        return getattr(wry_browser, name)
    if name in ("CATBrowserTabs", "VerticalTabRow"):
        from . import tab_bar
        return getattr(tab_bar, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
