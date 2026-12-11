"""Colors and the style sheet (dark theme)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

ASSETS = Path(__file__).parent / "assets"

BG = "#0e1014"
SURFACE = "#161920"
SURFACE2 = "#1e222b"
BORDER = "#2a2f3a"
TEXT = "#e9ebf1"
MUTED = "#8a91a3"
FAINT = "#4f5566"
ACCENT = "#6d7dff"
ACCENT_HOVER = "#8290ff"
ORIGINAL = "#7c8396"
PLAYHEAD = "#ffbf5a"
GOOD = "#4fd69c"

QSS = f"""
* {{ font-size: 10pt; }}
QMainWindow, QWidget#root, QStackedWidget {{ background: {BG}; }}
QWidget {{ color: {TEXT}; }}
QLabel {{ background: transparent; }}
QLabel[role="muted"] {{ color: {MUTED}; }}
QLabel[role="small"] {{ color: {MUTED}; font-size: 8.5pt; }}
QLabel[role="title"] {{ font-size: 10.5pt; font-weight: 600; }}
QLabel[role="brand"] {{ font-size: 13pt; font-weight: 700; letter-spacing: 0.5px; }}
QLabel[role="value"] {{ color: {TEXT}; font-size: 9pt; }}
QLabel[role="mono"] {{ color: {MUTED}; font-family: "Menlo", "Consolas", "DejaVu Sans Mono", monospace; font-size: 10pt; }}
QLabel[role="hero"] {{ font-size: 17pt; font-weight: 600; }}

QFrame#card {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#tile {{ background: {SURFACE}; border: 1px solid {BORDER}; border-radius: 12px; }}
QFrame#header {{ background: {SURFACE}; border-bottom: 1px solid {BORDER}; }}
QFrame#chip {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 10px; }}
QFrame#drop {{ background: {SURFACE}; border: 2px dashed {BORDER}; border-radius: 22px; }}
QFrame#drop[hover="true"] {{ border-color: {ACCENT}; background: #171b29; }}

QPushButton {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 9px;
              padding: 7px 14px; color: {TEXT}; }}
QPushButton:hover {{ background: #252a35; border-color: #3a4152; }}
QPushButton:pressed {{ background: #1a1e26; }}
QPushButton:disabled {{ color: {FAINT}; background: {SURFACE}; }}
QPushButton:focus {{ border-color: {ACCENT}; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {ACCENT}; color: white; font-weight: 600; }}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#primary:disabled {{ background: #262c48; border-color: #262c48; color: #6f789c; }}
QPushButton#flat {{ background: transparent; border: 1px solid transparent; color: {MUTED}; padding: 5px 9px; }}
QPushButton#flat:hover {{ background: {SURFACE2}; color: {TEXT}; }}

QPushButton#seg {{ border-radius: 0; padding: 6px 14px; margin: 0; background: {SURFACE2}; }}
QPushButton#seg[pos="first"] {{ border-top-left-radius: 9px; border-bottom-left-radius: 9px; }}
QPushButton#seg[pos="last"] {{ border-top-right-radius: 9px; border-bottom-right-radius: 9px; }}
QPushButton#seg:checked {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 600; }}
QPushButton#seg:disabled {{ color: {FAINT}; }}

QToolButton#play {{ background: {ACCENT}; border: none; border-radius: 24px; }}
QToolButton#play:hover {{ background: {ACCENT_HOVER}; }}
QToolButton#play:disabled {{ background: #262c48; }}
QToolButton#icon {{ background: transparent; border: none; border-radius: 9px; padding: 6px; }}
QToolButton#icon:hover {{ background: {SURFACE2}; }}

QSlider {{ min-height: 22px; }}
QSlider::groove:horizontal {{ height: 4px; background: #2a2f3b; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::sub-page:horizontal:disabled {{ background: {FAINT}; }}
QSlider::handle:horizontal {{ background: #f2f4ff; width: 14px; height: 14px; margin: -5px 0;
                              border-radius: 7px; border: 2px solid {SURFACE}; }}
QSlider::handle:horizontal:hover {{ background: white; border-color: {ACCENT}; }}
QSlider::handle:disabled {{ background: {FAINT}; }}
QSlider::groove:vertical {{ width: 4px; background: #2a2f3b; border-radius: 2px; }}
QSlider::handle:vertical {{ background: #f2f4ff; width: 16px; height: 16px; margin: 0 -6px;
                            border-radius: 8px; border: 2px solid {SURFACE}; }}
QSlider::handle:vertical:hover {{ border-color: {ACCENT}; }}

QComboBox {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 9px; padding: 6px 10px; }}
QComboBox:hover {{ border-color: #3a4152; }}
QComboBox:disabled {{ color: {FAINT}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url("{(ASSETS / "chevron.svg").as_posix()}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px;
                               selection-background-color: {ACCENT}; outline: 0; padding: 4px; }}

QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QScrollBar:vertical {{ width: 10px; background: transparent; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2c3240; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #3a4152; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ height: 0; background: none; }}

QProgressBar#busy {{ border: none; background: transparent; max-height: 2px; }}
QProgressBar#busy::chunk {{ background: {ACCENT}; }}
QToolTip {{ background: {SURFACE2}; color: {TEXT}; border: 1px solid {BORDER}; padding: 6px 8px; }}
QMessageBox, QInputDialog, QFileDialog {{ background: {SURFACE}; }}
QLineEdit {{ background: {SURFACE2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QSplitter::handle {{ background: transparent; }}
"""


def apply(app: QApplication) -> None:
    app.setStyle("Fusion")
    p = QPalette()
    for role, c in ((QPalette.ColorRole.Window, SURFACE), (QPalette.ColorRole.WindowText, TEXT),
                    (QPalette.ColorRole.Base, SURFACE2), (QPalette.ColorRole.AlternateBase, SURFACE),
                    (QPalette.ColorRole.Text, TEXT), (QPalette.ColorRole.Button, SURFACE2),
                    (QPalette.ColorRole.ButtonText, TEXT), (QPalette.ColorRole.Highlight, ACCENT),
                    (QPalette.ColorRole.HighlightedText, "#ffffff"), (QPalette.ColorRole.ToolTipBase, SURFACE2),
                    (QPalette.ColorRole.ToolTipText, TEXT), (QPalette.ColorRole.PlaceholderText, MUTED)):
        p.setColor(role, QColor(c))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(FAINT))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText, QColor(FAINT))
    p.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(FAINT))
    app.setPalette(p)
    app.setStyleSheet(QSS)
