"""Preview dialog for images, text, audio and video files."""

from PyQt5.QtCore import QSize, QUrl, Qt
from PyQt5.QtGui import QDesktopServices, QPixmap
from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QTextEdit,
    QVBoxLayout,
)

from ..core.preview import detect_preview_kind, read_text_preview

try:
    from PyQt5.QtMultimedia import QMediaContent, QMediaPlayer
    from PyQt5.QtMultimediaWidgets import QVideoWidget

    MULTIMEDIA_AVAILABLE = True
except Exception:  # pragma: no cover - optional PyQt5 module
    QMediaContent = QMediaPlayer = QVideoWidget = None
    MULTIMEDIA_AVAILABLE = False


def format_duration(milliseconds: int) -> str:
    """Format milliseconds as ``m:ss``."""
    seconds = max(0, int(milliseconds) // 1000)
    return f"{seconds // 60}:{seconds % 60:02d}"


class PreviewDialog(QDialog):
    """Show a local copy of a device file: image, text, audio or video."""

    def __init__(self, local_path: str, display_name: str, strings: dict, parent=None):
        super().__init__(parent)
        self.local_path = local_path
        self.display_name = display_name
        self.strings = strings
        self.kind = detect_preview_kind(display_name or local_path)
        self.image_label = None
        self.text_edit = None
        self.player = None
        self.video_widget = None
        self._pixmap = None
        self._play_btn = None
        self._position_slider = None
        self._time_label = None
        self._dragging = False

        self.setWindowTitle(strings["preview_title"].format(display_name))
        self.resize(760, 620)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(10)

        self.name_label = QLabel(display_name)
        self.name_label.setObjectName("cardTitle")
        self.name_label.setWordWrap(True)
        layout.addWidget(self.name_label)

        self.content_layout = QVBoxLayout()
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(8)
        layout.addLayout(self.content_layout, 1)

        self.error_label = QLabel("")
        self.error_label.setObjectName("hintLabel")
        self.error_label.setWordWrap(True)
        self.error_label.setVisible(False)
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        self.external_btn = QPushButton(strings["preview_open_external"])
        self.external_btn.clicked.connect(self._open_external)
        buttons.addWidget(self.external_btn)
        self.close_btn = QPushButton(strings["btn_close"])
        self.close_btn.clicked.connect(self.close)
        buttons.addWidget(self.close_btn)
        layout.addLayout(buttons)

        self._build_content()

    # -- content ----------------------------------------------------------
    def _build_content(self) -> None:
        if self.kind == "image":
            self._build_image()
        elif self.kind == "text":
            self._build_text()
        elif self.kind in ("audio", "video"):
            self._build_media()
        else:
            self._build_unavailable()

    def _build_image(self) -> None:
        pixmap = QPixmap(self.local_path)
        if pixmap.isNull():
            self._build_unavailable(self.strings["preview_image_error"])
            return
        self._pixmap = pixmap
        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setMinimumSize(320, 220)
        self.content_layout.addWidget(self.image_label, 1)
        self._rescale_pixmap()

    def _rescale_pixmap(self) -> None:
        if self._pixmap is None or self.image_label is None:
            return
        size = self.image_label.size()
        if size.width() < 32 or size.height() < 32:
            return
        scaled = self._pixmap.scaled(
            QSize(size.width() - 8, size.height() - 8),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._rescale_pixmap()

    def _build_text(self) -> None:
        try:
            text, truncated = read_text_preview(self.local_path)
        except Exception:
            self._build_unavailable()
            return
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setPlainText(text)
        self.text_edit.setStyleSheet(
            'font-family: "DejaVu Sans Mono", "Noto Sans Mono", monospace;'
        )
        self.content_layout.addWidget(self.text_edit, 1)
        if truncated:
            hint = QLabel(self.strings["preview_text_truncated"])
            hint.setObjectName("hintLabel")
            self.content_layout.addWidget(hint)

    def _build_media(self) -> None:
        if not MULTIMEDIA_AVAILABLE:
            self._build_unavailable(self.strings["preview_no_player"])
            return

        if self.kind == "video":
            self.video_widget = QVideoWidget(self)
            self.video_widget.setMinimumSize(320, 200)
            self.content_layout.addWidget(self.video_widget, 1)
        else:
            self.content_layout.addStretch(1)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        self._play_btn = QPushButton(self.strings["preview_play"])
        self._play_btn.setObjectName("primaryButton")
        self._play_btn.clicked.connect(self._toggle_playback)
        controls.addWidget(self._play_btn)

        self._position_slider = QSlider(Qt.Horizontal)
        self._position_slider.setRange(0, 0)
        self._position_slider.sliderPressed.connect(self._on_slider_pressed)
        self._position_slider.sliderReleased.connect(self._on_slider_released)
        controls.addWidget(self._position_slider, 1)

        self._time_label = QLabel("0:00 / 0:00")
        self._time_label.setObjectName("dimLabel")
        controls.addWidget(self._time_label)
        self.content_layout.addLayout(controls)

        self.player = QMediaPlayer(self)
        if self.video_widget is not None:
            self.player.setVideoOutput(self.video_widget)
        self.player.setMedia(QMediaContent(QUrl.fromLocalFile(self.local_path)))
        self.player.setVolume(80)
        self.player.stateChanged.connect(self._on_state_changed)
        self.player.durationChanged.connect(self._on_duration_changed)
        self.player.positionChanged.connect(self._on_position_changed)
        self.player.error.connect(self._on_media_error)

    def _build_unavailable(self, message: str = "") -> None:
        label = QLabel(message or self.strings["preview_unavailable"])
        label.setObjectName("hintLabel")
        label.setAlignment(Qt.AlignCenter)
        label.setWordWrap(True)
        self.content_layout.addStretch(1)
        self.content_layout.addWidget(label)
        self.content_layout.addStretch(1)

    # -- media controls ---------------------------------------------------
    def _toggle_playback(self) -> None:
        if self.player is None:
            return
        if self.player.state() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _on_state_changed(self, state) -> None:
        if self._play_btn is None:
            return
        if state == QMediaPlayer.PlayingState:
            self._play_btn.setText(self.strings["preview_pause"])
        else:
            self._play_btn.setText(self.strings["preview_play"])

    def _on_duration_changed(self, duration: int) -> None:
        if self._position_slider is not None:
            self._position_slider.setRange(0, max(0, duration))
        self._update_time_label(self.player.position() if self.player else 0, duration)

    def _on_position_changed(self, position: int) -> None:
        if self._position_slider is not None and not self._dragging:
            self._position_slider.blockSignals(True)
            self._position_slider.setValue(position)
            self._position_slider.blockSignals(False)
        duration = self.player.duration() if self.player else 0
        self._update_time_label(position, duration)

    def _update_time_label(self, position: int, duration: int) -> None:
        if self._time_label is not None:
            self._time_label.setText(
                f"{format_duration(position)} / {format_duration(duration)}"
            )

    def _on_slider_pressed(self) -> None:
        self._dragging = True

    def _on_slider_released(self) -> None:
        self._dragging = False
        if self.player is not None and self._position_slider is not None:
            self.player.setPosition(self._position_slider.value())

    def _on_media_error(self, *_args) -> None:
        self.error_label.setText(self.strings["preview_media_error"])
        self.error_label.setVisible(True)

    # -- actions ----------------------------------------------------------
    def _open_external(self) -> None:
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.local_path))

    def closeEvent(self, event) -> None:
        if self.player is not None:
            try:
                self.player.stop()
            except Exception:
                pass
        super().closeEvent(event)
