from pathlib import Path

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPalette
from PySide6.QtWidgets import (
    QApplication,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
)

from quickdrop.shelf_model import ShelfModel

ICON_SIZE = 32
PIN_SIZE = 16
PAD_X = 10  # space at the left and right edges
PAD_Y = 6  # space above and below
GAP = 10  # space between the icon, the text and the pin
LINE_GAP = 2  # space between the name line and the path line


def _small_font(font: QFont) -> QFont:
    """A slightly smaller copy of a font, used for the path line."""
    small = QFont(font)
    if small.pointSizeF() > 0:
        small.setPointSizeF(max(small.pointSizeF() * 0.85, 7.0))
    return small


class ShelfDelegate(QStyledItemDelegate):
    """Draws one shelf entry: icon, name, dimmer path, and a pin badge."""

    def sizeHint(
        self,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> QSize:
        name_h = QFontMetrics(option.font).height()
        path_h = QFontMetrics(_small_font(option.font)).height()
        height = max(ICON_SIZE, name_h + LINE_GAP + path_h) + 2 * PAD_Y
        # The width is a small placeholder; the view stretches rows to its own width.
        return QSize(160, height)

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        # 1. Let the theme draw the row background (alternating colour and
        #    selection) with no text or icon, so the look matches KDE.
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        opt.icon = QIcon()
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        hovered = bool(opt.state & QStyle.StateFlag.State_MouseOver) and not selected
        opt.state &= ~QStyle.StateFlag.State_MouseOver  # we draw hover ourselves
        widget = opt.widget
        style = widget.style() if widget is not None else QApplication.style()
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)

        if hovered:
            painter.save()
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            glow = QColor(opt.palette.color(QPalette.ColorRole.Highlight))
            glow.setAlphaF(0.18)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawRoundedRect(opt.rect.adjusted(2, 1, -2, -1), 4, 4)
            painter.restore()

        # 2. Ask the model what to show.
        path = Path(str(index.data(ShelfModel.PathRole)))
        pinned = bool(index.data(ShelfModel.PinnedRole))
        missing = bool(index.data(ShelfModel.MissingRole))
        icon = index.data(Qt.ItemDataRole.DecorationRole)

        # 3. Pick colours that suit the theme and the row's state.
        active = bool(opt.state & QStyle.StateFlag.State_Active)
        group = QPalette.ColorGroup.Active if active else QPalette.ColorGroup.Inactive
        palette = opt.palette
        if selected:
            main_color = palette.color(group, QPalette.ColorRole.HighlightedText)
        elif missing:
            main_color = palette.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text)
        else:
            main_color = palette.color(group, QPalette.ColorRole.Text)
        dim_color = QColor(main_color)
        dim_color.setAlphaF(0.7)

        # 4. Work out where everything goes.
        rect = opt.rect
        icon_rect = QRect(
            rect.left() + PAD_X,
            rect.top() + (rect.height() - ICON_SIZE) // 2,
            ICON_SIZE,
            ICON_SIZE,
        )
        if isinstance(icon, QIcon):
            icon.paint(painter, icon_rect)

        right = rect.right() - PAD_X
        if pinned:
            pin_rect = QRect(
                right - PIN_SIZE + 1,
                rect.top() + (rect.height() - PIN_SIZE) // 2,
                PIN_SIZE,
                PIN_SIZE,
            )
            self._paint_pin(painter, pin_rect, main_color, selected)
            right = pin_rect.left() - GAP

        text_left = icon_rect.right() + 1 + GAP
        text_width = max(right - text_left + 1, 0)

        name_font = QFont(opt.font)
        path_font = _small_font(opt.font)
        name_fm = QFontMetrics(name_font)
        path_fm = QFontMetrics(path_font)
        block_height = name_fm.height() + LINE_GAP + path_fm.height()
        top = rect.top() + (rect.height() - block_height) // 2

        name = path.name or str(path)
        second_line = f"Not found · {path}" if missing else str(path)
        align = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter

        # 5. Draw the two lines of text. Names are cut at the end; paths are cut
        #    in the middle, so the start and the end of the path stay visible.
        painter.save()
        painter.setFont(name_font)
        painter.setPen(main_color)
        painter.drawText(
            QRect(text_left, top, text_width, name_fm.height()),
            align,
            name_fm.elidedText(name, Qt.TextElideMode.ElideRight, text_width),
        )
        painter.setFont(path_font)
        painter.setPen(dim_color)
        painter.drawText(
            QRect(text_left, top + name_fm.height() + LINE_GAP, text_width, path_fm.height()),
            align,
            path_fm.elidedText(second_line, Qt.TextElideMode.ElideMiddle, text_width),
        )
        painter.restore()

    def _paint_pin(self, painter: QPainter, rect: QRect, color: QColor, selected: bool) -> None:
        """Draw the pin badge: a theme icon if there is one, otherwise a dot."""
        pin_icon = QIcon.fromTheme("pin", QIcon.fromTheme("emblem-favorite"))
        if not pin_icon.isNull():
            mode = QIcon.Mode.Selected if selected else QIcon.Mode.Normal
            pin_icon.paint(painter, rect, Qt.AlignmentFlag.AlignCenter, mode)
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(rect.adjusted(4, 4, -4, -4))
        painter.restore()
