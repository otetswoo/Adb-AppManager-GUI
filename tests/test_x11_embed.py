"""Tests for embedding the scrcpy X11 window into the Qt container."""

from PyQt5.QtCore import QEvent
from PyQt5.QtWidgets import QWidget

from src.android_manager.core.adb_controller import AdbController
from src.android_manager.core.x11_embed import X11WindowEmbedder
from src.android_manager.ui.mirror_page import MirrorPage
from src.android_manager.utils.i18n import get_strings


def test_x11_embedder_unavailable_display():
    embedder = X11WindowEmbedder(display=":987654321")
    assert embedder.available is False
    assert embedder.detach_from_wm(1) is False
    assert embedder.reparent(1, 2) is False
    assert embedder.move_resize(1, 100, 100) is False
    assert embedder.map_window(1) is False
    embedder.close()


class _FakeEmbedder:
    instances = []

    def __init__(self):
        self.available = True
        self.calls = []
        self.closed = False
        _FakeEmbedder.instances.append(self)

    def detach_from_wm(self, win_id):
        self.calls.append(("detach", win_id))
        return True

    def reparent(self, win_id, parent_win_id):
        self.calls.append(("reparent", win_id, parent_win_id))
        return True

    def move_resize(self, win_id, width, height):
        self.calls.append(("move_resize", win_id, width, height))
        return True

    def map_window(self, win_id):
        self.calls.append(("map", win_id))
        return True

    def close(self):
        self.closed = True


class _FakeWindow:
    @staticmethod
    def fromWinId(win_id):
        return object()


class _FakeQWidget(QWidget):
    @staticmethod
    def createWindowContainer(window, parent=None):
        return QWidget(parent)


def _patch_embedding(monkeypatch, embedder_cls=_FakeEmbedder):
    from src.android_manager.ui import mirror_page as mp

    _FakeEmbedder.instances = []
    monkeypatch.setattr(mp, "X11WindowEmbedder", embedder_cls)
    monkeypatch.setattr(mp, "QWindow", _FakeWindow)
    monkeypatch.setattr(mp, "QWidget", _FakeQWidget)
    return mp


def test_mirror_page_embed_reparents_and_tracks_resize(qapp, monkeypatch):
    _patch_embedding(monkeypatch)
    page = MirrorPage(AdbController(), get_strings("en"))
    try:
        assert page._embed_window(4242) is True
        embedder = _FakeEmbedder.instances[-1]
        container = page._container
        assert container is not None
        assert page.placeholder.isHidden()
        assert page._embedded_win_id == 4242
        assert ("detach", 4242) in embedder.calls
        assert ("reparent", 4242, int(container.winId())) in embedder.calls
        assert ("map", 4242) in embedder.calls
        assert any(call[0] == "move_resize" and call[1] == 4242
                   for call in embedder.calls)

        container.resize(800, 500)
        page.eventFilter(container, QEvent(QEvent.Resize))
        assert ("move_resize", 4242, max(1, container.width()),
                max(1, container.height())) in embedder.calls

        page._cleanup_container()
        assert embedder.closed is True
        assert page._container is None
        assert page._embedded_win_id == 0
        assert page._embedder is None
        assert not page.placeholder.isHidden()
        assert container.isHidden()
    finally:
        page.close()


def test_mirror_page_embed_reparent_failure_cleans_up(qapp, monkeypatch):
    class _FailingEmbedder(_FakeEmbedder):
        def reparent(self, win_id, parent_win_id):
            self.calls.append(("reparent", win_id, parent_win_id))
            return False

    _patch_embedding(monkeypatch, _FailingEmbedder)
    page = MirrorPage(AdbController(), get_strings("en"))
    try:
        assert page._embed_window(111) is False
        embedder = _FakeEmbedder.instances[-1]
        assert embedder.closed is True
        assert ("map", 111) not in embedder.calls
        assert page._container is None
        assert page._embedded_win_id == 0
        assert page._embedder is None
        assert page.status_label.text() == get_strings("en")["mirror_embed_failed"]
    finally:
        page.close()
