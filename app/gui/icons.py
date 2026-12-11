"""UI icons as inline SVG (crisp at any scale)."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .theme import ASSETS

_STROKE = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{c}" '
           'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{body}</svg>')
_FILL = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="{c}">{body}</svg>'

PATHS = {
    "play": (_FILL, '<path d="M8 5.5v13a1 1 0 0 0 1.5.86l10.5-6.5a1 1 0 0 0 0-1.72L9.5 4.64A1 1 0 0 0 8 5.5z"/>'),
    "pause": (_FILL, '<rect x="6" y="5" width="4" height="14" rx="1.2"/><rect x="14" y="5" width="4" height="14" rx="1.2"/>'),
    "stop": (_FILL, '<rect x="6" y="6" width="12" height="12" rx="2"/>'),
    "rewind": (_STROKE, '<path d="M4 5v14"/><path d="M20 6l-10 6 10 6z"/>'),
    "folder": (_STROKE, '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>'),
    "save": (_STROKE, '<path d="M12 4v11"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>'),
    "plus": (_STROKE, '<path d="M12 5v14M5 12h14"/>'),
    "reset": (_STROKE, '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>'),
    "music": (_STROKE, '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>'),
}


def _render(svg: bytes, size: int) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    r = QSvgRenderer(QByteArray(svg))
    p = QPainter(pm)
    r.render(p, QRectF(0, 0, size, size))
    p.end()
    return pm


def icon(name: str, color: str = "#e9ebf1") -> QIcon:
    tpl, body = PATHS[name]
    svg = tpl.format(c=color, body=body).encode()
    ic = QIcon()
    for s in (16, 20, 24, 32, 48, 64):
        ic.addPixmap(_render(svg, s))
    return ic


def app_icon() -> QIcon:
    svg = (ASSETS / "audioflex.svg").read_bytes()
    ic = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        ic.addPixmap(_render(svg, s))
    return ic


def app_pixmap(size: int) -> QPixmap:
    return _render((ASSETS / "audioflex.svg").read_bytes(), size)
