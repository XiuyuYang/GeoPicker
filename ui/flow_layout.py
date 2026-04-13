# -*- coding: utf-8 -*-
"""
FlowLayout
===========
Arranges child widgets left-to-right, wrapping to the next row
when the available horizontal space is exhausted. Items in each row
expand horizontally to fill remaining width.
"""

from PySide2 import QtCore, QtWidgets


class FlowLayout(QtWidgets.QLayout):
    """
    Drop-in replacement for QHBoxLayout that wraps children.

    Usage:
        layout = FlowLayout(h_spacing=6, v_spacing=6)
        layout.addWidget(widget_a)
        layout.addWidget(widget_b)
        container.setLayout(layout)
    """

    def __init__(self, parent=None, h_spacing=6, v_spacing=6):
        super(FlowLayout, self).__init__(parent)
        self._h_spacing = h_spacing
        self._v_spacing = v_spacing
        self._items = []
        self.setContentsMargins(4, 4, 4, 4)

    # ------------------------------------------------------------------
    # QLayout interface
    # ------------------------------------------------------------------

    def addItem(self, item):
        self._items.append(item)

    def count(self):
        return len(self._items)

    def itemAt(self, index):
        if 0 <= index < len(self._items):
            return self._items[index]
        return None

    def takeAt(self, index):
        if 0 <= index < len(self._items):
            return self._items.pop(index)
        return None

    def expandingDirections(self):
        return QtCore.Qt.Orientations(QtCore.Qt.Horizontal | QtCore.Qt.Vertical)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, width):
        rows = self._group_rows(width)
        total = 0
        for row in rows:
            rh = 0
            for item in row:
                rh = max(rh, item.sizeHint().height())
            total += rh + self._v_spacing
        if total:
            total -= self._v_spacing
        m = self.contentsMargins()
        return total + m.top() + m.bottom()

    def setGeometry(self, rect):
        super(FlowLayout, self).setGeometry(rect)
        self._do_layout(rect)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        size = QtCore.QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        size += QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    # ------------------------------------------------------------------
    # Layout logic
    # ------------------------------------------------------------------

    @staticmethod
    def _min_width(item):
        return max(item.minimumSize().width(), item.sizeHint().width())

    def _group_rows(self, avail_w):
        """Split items into rows based on available width.
        Returns list of lists of items."""
        rows = []
        cur_row = []
        cur_w = 0
        m = self.contentsMargins()
        usable = avail_w - m.left() - m.right()

        for item in self._items:
            w = self._min_width(item)
            needed = w + self._h_spacing if cur_row else w
            if cur_w + needed > usable and cur_row:
                rows.append(cur_row)
                cur_row = [item]
                cur_w = w
            else:
                cur_row.append(item)
                cur_w += needed

        if cur_row:
            rows.append(cur_row)
        return rows

    def _do_layout(self, rect):
        m = self.contentsMargins()
        left = rect.x() + m.left()
        top  = rect.y() + m.top()
        avail_w = rect.width() - m.left() - m.right()

        rows = self._group_rows(rect.width())
        y = top
        for row in rows:
            max_h = 0
            min_ws = []
            for item in row:
                w = self._min_width(item)
                h = item.sizeHint().height()
                min_ws.append(w)
                max_h = max(max_h, h)

            total_min = sum(min_ws) + self._h_spacing * (len(row) - 1)
            extra = max(0, avail_w - total_min)
            extra_per = extra // len(row) if len(row) > 1 else 0
            remainder = extra - extra_per * len(row)

            px = left
            for ri, item in enumerate(row):
                w = min_ws[ri] + extra_per
                if ri == len(row) - 1:
                    w += remainder
                item.setGeometry(QtCore.QRect(px, y, w, max_h))
                px += w + self._h_spacing

            y += max_h + self._v_spacing
