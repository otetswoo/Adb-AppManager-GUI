"""Embedding a foreign X11 window into a Qt widget.

On GNOME Wayland/XWayland the scrcpy window is a normal top-level window
managed by mutter (XWM). ``QWidget.createWindowContainer`` alone cannot keep
it inside the Qt window: the window manager re-frames the reparented window
immediately, so the scrcpy window stays a separate top-level window.

This module wraps the few libX11 calls needed to embed it reliably:

1. Set ``override-redirect`` on the scrcpy window, so the window manager
   stops managing it.
2. Reparent the scrcpy window into the X11 window of the Qt container.
3. Keep the embedded window at ``(0, 0)`` with the size of the container.

No third-party dependencies are required: libX11 is loaded with ``ctypes``.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os
from typing import Optional

CWOverrideRedirect = 1 << 9


class _XSetWindowAttributes(ctypes.Structure):
    """Xlib's XSetWindowAttributes (only fields set by this module)."""

    _fields_ = [
        ("background_pixmap", ctypes.c_ulong),
        ("background_pixel", ctypes.c_ulong),
        ("border_pixmap", ctypes.c_ulong),
        ("border_pixel", ctypes.c_ulong),
        ("bit_gravity", ctypes.c_int),
        ("win_gravity", ctypes.c_int),
        ("backing_store", ctypes.c_int),
        ("backing_planes", ctypes.c_ulong),
        ("backing_pixel", ctypes.c_ulong),
        ("save_under", ctypes.c_int),
        ("event_mask", ctypes.c_long),
        ("do_not_propagate_mask", ctypes.c_long),
        ("override_redirect", ctypes.c_int),
        ("colormap", ctypes.c_ulong),
        ("cursor", ctypes.c_ulong),
    ]


class _XErrorEvent(ctypes.Structure):
    """Xlib's XErrorEvent (only fields used by the error handler)."""

    _fields_ = [
        ("type", ctypes.c_int),
        ("display", ctypes.c_void_p),
        ("resourceid", ctypes.c_ulong),
        ("serial", ctypes.c_ulong),
        ("error_code", ctypes.c_ubyte),
        ("request_code", ctypes.c_ubyte),
        ("minor_code", ctypes.c_ubyte),
    ]


_ErrorHandler = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
_last_x_error = 0


def _ignore_x_error(_display, event):
    """Remember an X error instead of letting Xlib print it and exit."""
    global _last_x_error
    try:
        err = ctypes.cast(event, ctypes.POINTER(_XErrorEvent)).contents
        _last_x_error = int(err.error_code)
    except Exception:
        _last_x_error = 1
    return 0


# Keep a reference for as long as the process lives: Xlib calls it later.
_X_ERROR_HANDLER = _ErrorHandler(_ignore_x_error)


class X11WindowEmbedder:
    """Tiny libX11 wrapper used to embed a foreign X11 window.

    ``available`` is False when X11/libX11 is not reachable (for example in
    a native Wayland session or on a system without Xlib); all operations
    then return False instead of raising.
    """

    def __init__(self, display: Optional[str] = None):
        self._lib = None
        self._dpy = None
        self._display_name = os.environ.get("DISPLAY") if display is None else display
        self._open_display()

    # -- lifecycle --------------------------------------------------------
    def _open_display(self) -> None:
        if not self._display_name:
            return
        try:
            library = ctypes.util.find_library("X11") or "libX11.so.6"
            lib = ctypes.CDLL(library)
        except OSError:
            return
        lib.XOpenDisplay.restype = ctypes.c_void_p
        lib.XOpenDisplay.argtypes = [ctypes.c_char_p]
        lib.XCloseDisplay.argtypes = [ctypes.c_void_p]
        lib.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        lib.XChangeWindowAttributes.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.POINTER(_XSetWindowAttributes),
        ]
        lib.XReparentWindow.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
        ]
        lib.XMoveResizeWindow.argtypes = [
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
            ctypes.c_uint,
        ]
        lib.XMapWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        lib.XSetErrorHandler.argtypes = [ctypes.c_void_p]
        lib.XSetErrorHandler.restype = ctypes.c_void_p

        dpy = lib.XOpenDisplay(self._display_name.encode())
        if not dpy:
            return
        self._lib = lib
        self._dpy = dpy
        lib.XSetErrorHandler(ctypes.cast(_X_ERROR_HANDLER, ctypes.c_void_p))

    @property
    def available(self) -> bool:
        return bool(self._lib is not None and self._dpy)

    def close(self) -> None:
        if self._lib is not None and self._dpy:
            try:
                self._lib.XCloseDisplay(self._dpy)
            except Exception:
                pass
        self._dpy = None
        self._lib = None

    # -- X11 operations ---------------------------------------------------
    def _sync(self) -> bool:
        global _last_x_error
        if not self.available:
            return False
        _last_x_error = 0
        try:
            self._lib.XSync(self._dpy, 0)
        except Exception:
            return False
        return _last_x_error == 0

    def detach_from_wm(self, win_id: int) -> bool:
        """Set override-redirect so the window manager stops managing it."""
        if not self.available:
            return False
        attrs = _XSetWindowAttributes()
        attrs.override_redirect = 1
        _last_x_error = 0
        try:
            self._lib.XChangeWindowAttributes(
                self._dpy, win_id, CWOverrideRedirect, ctypes.byref(attrs)
            )
        except Exception:
            return False
        return self._sync()

    def reparent(self, win_id: int, parent_win_id: int) -> bool:
        """Move the window into the given parent X11 window at (0, 0)."""
        if not self.available:
            return False
        _last_x_error = 0
        try:
            self._lib.XReparentWindow(self._dpy, win_id, parent_win_id, 0, 0)
        except Exception:
            return False
        return self._sync()

    def move_resize(self, win_id: int, width: int, height: int) -> bool:
        """Place the embedded window at (0, 0) and match the container size."""
        if not self.available:
            return False
        _last_x_error = 0
        try:
            self._lib.XMoveResizeWindow(
                self._dpy,
                win_id,
                0,
                0,
                max(1, int(width)),
                max(1, int(height)),
            )
        except Exception:
            return False
        return self._sync()

    def map_window(self, win_id: int) -> bool:
        """Show the embedded window (it is mapped only after reparenting)."""
        if not self.available:
            return False
        _last_x_error = 0
        try:
            self._lib.XMapWindow(self._dpy, win_id)
        except Exception:
            return False
        return self._sync()
