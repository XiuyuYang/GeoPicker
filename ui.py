# -*- coding: utf-8 -*-
"""GeoPicker UI — dock, panels, theme (single module)."""
from __future__ import print_function


# ======================================================================
# ui/theme.py
# ======================================================================

"""Shared UI colours for dock + plugin panels."""

BG_HEADER = "rgba(0,0,0,40)"
BG_FIELD = "rgba(0,0,0,55)"
BG_BTN = "rgba(255,255,255,12)"
BG_BTN_HOVER = "rgba(255,255,255,24)"
BG_PANEL = "rgba(0,0,0,40)"
BG_PANEL_HOT = "rgba(59,138,255,30)"
FG_MAIN = "#dcdcdc"
FG_DIM = "#9aa0a8"
FG_FAINT = "#6b7079"
FG_WARN = "#e0a262"
FG_OK = "#7bcf99"
FG_ERR = "#e06b6b"
ACCENT = "#3b8aff"
ACCENT_HOVER = "#4f96ff"
SEP = "rgba(255,255,255,20)"

CHIP_QUEUED = "rgba(255,255,255,40)"
CHIP_CURRENT = ACCENT
CHIP_DONE = "#5fa372"
CHIP_FAILED = "#c45656"
CHIP_PENDING = "rgba(255,255,255,40)"

VIEWER_BG = "#2a2d33"
BORDER = "rgba(255,255,255,18)"
BORDER_HOT = ACCENT


def fmt_count(n):
    """Format integer with thousands separator (Py2/Py3 compatible)."""
    try:
        return u"{0:,}".format(int(n))
    except Exception:
        return u"{0}".format(n)



# dock colour aliases (former ui.theme import)
_BG_HEADER = BG_HEADER
_BG_FIELD = BG_FIELD
_BG_BTN = BG_BTN
_BG_BTN_HOVER = BG_BTN_HOVER
_FG_MAIN = FG_MAIN
_FG_DIM = FG_DIM
_FG_FAINT = FG_FAINT
_FG_WARN = FG_WARN
_FG_OK = FG_OK
_FG_ERR = FG_ERR
_ACCENT = ACCENT
_ACCENT_HOVER = ACCENT_HOVER
_SEP = SEP
_CHIP_CURRENT = CHIP_CURRENT
_CHIP_DONE = CHIP_DONE
_CHIP_FAILED = CHIP_FAILED
_CHIP_PENDING = CHIP_PENDING
_fmt_count = fmt_count

# status constants from lod_manager (same process via geopicker)
from geopicker import QUEUED, RUNNING, DONE, FAILED, CacheManager

# ======================================================================
# ui/flow_layout.py
# ======================================================================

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


# ======================================================================
# ui/plugin_panel.py
# ======================================================================

"""
GeoPicker - Plugin Panel
=========================
Each plugin gets one PluginPanel widget containing:
  - a title bar (plugin name + status badge)
  - a MeshViewer (QPainter software renderer) for interactive 3D preview
Single-click -> emits clicked signal (plugin_id)
Double-click -> emits confirmed signal (plugin_id)

MeshViewer uses pure-Python perspective projection + painter's algorithm.
No OpenGL bindings required (works around broken PySide2 / Maya 2020 GL).

Face topology is preserved: tris show as tris, quads as quads, N-gons as N-gons.
Controls: left-drag to orbit, scroll wheel to zoom.
"""

import array
import math

from PySide2 import QtCore, QtGui, QtWidgets

# theme aliases (symbols defined earlier in this module)
_BG = BG_PANEL
_BG_SOFT = BG_PANEL_HOT
_FG_MAIN = FG_MAIN
_FG_DIM = FG_DIM
_FG_FAINT = FG_FAINT
_FG_ERR = FG_ERR
_ACCENT = ACCENT
_BORDER = BORDER
_BORDER_HOT = BORDER_HOT
_fmt_count = fmt_count

PANEL_HEIGHT = 230
PANEL_MIN_W  = 230

# Max faces rendered per frame (software renderer performance cap)
_MAX_RENDER_FACES = 6000

# Light direction (world space, will be normalised)
_LIGHT = (0.6, 1.0, 0.8)


# ======================================================================
# Pure-Python 3-D math
# ======================================================================

def _normalize3(x, y, z):
    l = math.sqrt(x * x + y * y + z * z)
    if l < 1e-9:
        return 0.0, 1.0, 0.0
    return x / l, y / l, z / l


def _cross3(ax, ay, az, bx, by, bz):
    return (ay * bz - az * by,
            az * bx - ax * bz,
            ax * by - ay * bx)


def _build_view_mat(yaw_deg, pitch_deg, dist):
    """16-element row-major look-at matrix; camera orbits world origin."""
    yr = math.radians(yaw_deg)
    pr = math.radians(pitch_deg)
    ex = dist * math.cos(pr) * math.sin(yr)
    ey = dist * math.sin(pr)
    ez = dist * math.cos(pr) * math.cos(yr)

    # forward = normalize(center - eye) = normalize(-eye)
    fx, fy, fz = _normalize3(-ex, -ey, -ez)

    # right = normalize(cross(forward, world_up))
    rx, ry, rz = _cross3(fx, fy, fz, 0.0, 1.0, 0.0)
    rl = math.sqrt(rx * rx + ry * ry + rz * rz)
    if rl < 1e-9:
        rx, ry, rz = 1.0, 0.0, 0.0
    else:
        rx /= rl; ry /= rl; rz /= rl

    # up = cross(right, forward)
    ux, uy, uz = _cross3(rx, ry, rz, fx, fy, fz)

    tx = -(rx * ex + ry * ey + rz * ez)
    ty = -(ux * ex + uy * ey + uz * ez)
    tz =   fx * ex + fy * ey + fz * ez    # dot(f, eye)

    return [
         rx,   ry,   rz,  tx,
         ux,   uy,   uz,  ty,
        -fx,  -fy,  -fz,  tz,
        0.0,  0.0,  0.0, 1.0,
    ]


def _build_proj_mat(fov_deg, aspect, near, far):
    """16-element row-major perspective projection matrix."""
    f  = 1.0 / math.tan(math.radians(fov_deg) * 0.5)
    nf = 1.0 / (near - far)
    return [
        f / aspect, 0.0, 0.0,                    0.0,
        0.0,        f,   0.0,                    0.0,
        0.0,        0.0, (far + near) * nf,      2.0 * far * near * nf,
        0.0,        0.0, -1.0,                   0.0,
    ]


def _mat4_mul_vec(m, vx, vy, vz, vw=1.0):
    """Multiply row-major 4x4 matrix by column vector."""
    rx = m[0]  * vx + m[1]  * vy + m[2]  * vz + m[3]  * vw
    ry = m[4]  * vx + m[5]  * vy + m[6]  * vz + m[7]  * vw
    rz = m[8]  * vx + m[9]  * vy + m[10] * vz + m[11] * vw
    rw = m[12] * vx + m[13] * vy + m[14] * vz + m[15] * vw
    return rx, ry, rz, rw


# ======================================================================
# Mesh loading helper
# ======================================================================

def load_fbx_mesh(fbx_path):
    """
    Import an FBX into Maya temporarily, extract mesh data via OpenMaya 2,
    then delete the imported nodes.

    Returns:
        (positions, None, face_polys, None)

        positions  : array('f') -- flat [x0,y0,z0, x1,y1,z1, ...]
        None       : normals unused (viewer uses Newell face normals)
        face_polys : list of tuples of int --
                     each tuple is the vertex indices for one face,
                     preserving the original tri / quad / N-gon topology.
        None       : placeholder (edge_idx not needed; wireframe comes
                     from face outlines)

    Returns (None, None, None, None) on failure.
    """
    import maya.cmds as _cmds
    import maya.api.OpenMaya as _om

    new_nodes = []
    ns = ""
    # Snapshot the user's current selection so we can restore it after the
    # FBX import side-effects.  cmds.file(i=True) silently selects the imported
    # nodes which would otherwise hijack the user's Maya selection.
    saved_sel = _cmds.ls(selection=True, long=True) or []
    try:
        # ---- Pick a temporary namespace ----
        ns_base = "_GPLoader"
        ns = ns_base
        counter = 0
        while _cmds.namespace(exists=ns):
            counter += 1
            ns = "{0}{1}".format(ns_base, counter)

        # ---- Import FBX ----
        before = set(_cmds.ls(long=True))
        _cmds.file(
            fbx_path,
            i=True,
            type="FBX",
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
            namespace=ns,
            returnNewNodes=True,
        )
        after = set(_cmds.ls(long=True))
        new_nodes = list(after - before)

        # ---- Collect mesh shapes ----
        mesh_shapes = [
            n for n in new_nodes
            if _cmds.nodeType(n) == "mesh"
            and not _cmds.getAttr("{0}.intermediateObject".format(n))
        ]

        if not mesh_shapes:
            return None, None, None, None

        all_pos   = []
        all_faces = []   # list of tuples of global vertex indices
        base      = 0

        for shape in mesh_shapes:
            try:
                sel = _om.MSelectionList()
                sel.add(shape)
                dag = sel.getDagPath(0)
                fn  = _om.MFnMesh(dag)

                # World-space vertex positions
                points = fn.getPoints(_om.MSpace.kWorld)
                for p in points:
                    all_pos.extend([p.x, p.y, p.z])

                # ---- Preserve polygon topology (tri / quad / N-gon) ----
                for fi in range(fn.numPolygons):
                    verts = fn.getPolygonVertices(fi)
                    if len(verts) >= 3:
                        all_faces.append(
                            tuple(base + int(v) for v in verts)
                        )

                base += fn.numVertices

            except Exception as e:
                _cmds.warning(
                    "[GeoPicker] mesh extract error: {0}".format(repr(e))
                )
                continue

        if not all_pos or not all_faces:
            return None, None, None, None

        positions = array.array('f', all_pos)

        return positions, None, all_faces, None

    except Exception as e:
        try:
            _cmds.warning(
                "[GeoPicker] load_fbx_mesh error: {0}".format(repr(e))
            )
        except Exception:
            pass
        return None, None, None, None

    finally:
        if new_nodes:
            existing = [n for n in new_nodes if _cmds.objExists(n)]
            roots = [
                n for n in existing
                if _cmds.nodeType(n) == "transform"
                and not _cmds.listRelatives(n, parent=True)
            ]
            if not roots:
                roots = existing
            for r in roots:
                if _cmds.objExists(r):
                    try:
                        _cmds.delete(r)
                    except Exception:
                        pass
        if ns and _cmds.namespace(exists=ns):
            try:
                _cmds.namespace(
                    removeNamespace=ns, mergeNamespaceWithRoot=True
                )
            except Exception:
                pass

        # ---- Restore user selection ----
        # cmds.file(i=True) and cmds.delete() both touch Maya's active
        # selection.  Restore exactly what the user had before this call.
        try:
            existing = [n for n in saved_sel if _cmds.objExists(n)]
            if existing:
                _cmds.select(existing, replace=True, noExpand=True)
            else:
                # Original selection is gone — clear, don't pick something else.
                _cmds.select(clear=True)
        except Exception:
            pass


# ======================================================================
# Software 3-D Viewer  (QPainter -- no OpenGL)
# ======================================================================

class MeshViewer(QtWidgets.QWidget):
    """
    Interactive mesh preview using QPainter software rendering.

    Rendering pipeline
    ------------------
    1. Project all vertices with a look-at + perspective matrix (pure Python).
    2. Per-face: Newell method face normal -> double-sided diffuse shading.
    3. Painter's algorithm: sort faces back-to-front, draw filled + outline.
       Face topology is preserved: tri/quad/N-gon drawn as-is.

    Controls
    --------
    Left-drag  -> orbit (yaw / pitch)
    Wheel      -> zoom in / out
    """

    def __init__(self, parent=None):
        super(MeshViewer, self).__init__(parent)
        # Viewer fills the area between title and footer (caller controls
        # exact height); we just enforce a sane minimum.
        self.setMinimumSize(PANEL_MIN_W - 8, 100)

        # Mesh data
        self._positions  = None   # array('f') flat x,y,z per vertex
        self._face_polys = None   # list of tuples of int (variable length)
        self._face_count = 0

        # Bounding centre (for auto-centering in view)
        self._cx = 0.0
        self._cy = 0.0
        self._cz = 0.0

        # Camera
        self._yaw    = 30.0
        self._pitch  = 20.0
        self._dist   = 3.0
        self._radius = 1.0

        # Placeholder text shown when no mesh is loaded
        self._placeholder = u"Waiting"

        # Mouse drag
        self._last_pos = None
        self._press_pos = None
        self._did_drag = False

        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_mesh(self, positions, normals=None, face_polys=None, edge_idx=None):
        """
        Store mesh arrays and refresh view.
        normals    : accepted for API compatibility, not used
                     (shading uses Newell face normals in paint).
        face_polys : list of tuples of int (tri / quad / N-gon vertex indices).
        edge_idx   : accepted for API compatibility, not used.
        """
        self._positions  = positions
        self._face_polys = face_polys
        self._face_count = len(face_polys) if face_polys else 0

        if positions and len(positions) >= 3:
            n_v = len(positions) // 3
            xs = [positions[i * 3]     for i in range(n_v)]
            ys = [positions[i * 3 + 1] for i in range(n_v)]
            zs = [positions[i * 3 + 2] for i in range(n_v)]
            self._cx = (max(xs) + min(xs)) * 0.5
            self._cy = (max(ys) + min(ys)) * 0.5
            self._cz = (max(zs) + min(zs)) * 0.5
            self._radius = max(
                max(xs) - self._cx,
                max(ys) - self._cy,
                max(zs) - self._cz,
                0.01,
            )
            self._dist = self._radius * 3.5

        self.update()

    def clear_mesh(self):
        self._face_count = 0
        self.update()

    def set_placeholder(self, text):
        """Set the text shown when no mesh is loaded."""
        self._placeholder = text
        if self._face_count == 0:
            self.update()

    # ------------------------------------------------------------------
    # Paint
    # ------------------------------------------------------------------

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)

        w = self.width()
        h = self.height()

        # Background — solid neutral grey so the mesh always reads, regardless
        # of the panel's translucent card tint underneath.
        painter.fillRect(0, 0, w, h, QtGui.QColor(VIEWER_BG))

        if self._face_count == 0 or self._positions is None:
            painter.setPen(QtGui.QColor(_FG_FAINT))
            font = QtGui.QFont()
            font.setPointSize(9)
            painter.setFont(font)
            painter.drawText(self.rect(), QtCore.Qt.AlignCenter, self._placeholder)
            painter.end()
            return

        # ---- Build transform matrices ----
        view = _build_view_mat(self._yaw, self._pitch, self._dist)
        proj = _build_proj_mat(45.0, float(w) / max(h, 1), 0.01, 1000.0)

        pos   = self._positions
        n_v   = len(pos) // 3
        cx    = self._cx
        cy    = self._cy
        cz    = self._cz
        half_w = w * 0.5
        half_h = h * 0.5

        # ---- Project all vertices to screen space ----
        sx   = [0.0] * n_v
        sy   = [0.0] * n_v
        vz_a = [0.0] * n_v    # view-space Z for depth sort

        for i in range(n_v):
            wx = pos[i * 3]     - cx
            wy = pos[i * 3 + 1] - cy
            wz = pos[i * 3 + 2] - cz

            vx, vy, vz, vw = _mat4_mul_vec(view, wx, wy, wz, 1.0)
            vz_a[i] = vz

            px, py, pz, pw = _mat4_mul_vec(proj, vx, vy, vz, vw)

            if abs(pw) < 1e-9:
                sx[i] = -99999.0
                sy[i] = -99999.0
                continue

            sx[i] =  half_w + (px / pw) * half_w
            sy[i] =  half_h - (py / pw) * half_h    # flip Y

        # ---- Light direction (world space, normalised) ----
        lx, ly, lz = _normalize3(_LIGHT[0], _LIGHT[1], _LIGHT[2])

        # ---- Build face list with depth and shading ----
        face_polys = self._face_polys
        fc = self._face_count

        # Sub-sample when too many faces
        if fc > _MAX_RENDER_FACES:
            step = int(math.ceil(float(fc) / _MAX_RENDER_FACES))
        else:
            step = 1

        faces = []
        fi = 0
        while fi < fc:
            verts = face_polys[fi]
            nv    = len(verts)

            # Average view-space Z (depth sort key)
            avg_vz = sum(vz_a[v] for v in verts) / nv

            # ---- Newell face normal (works for any planar polygon) ----
            # nx = sum( (y_i - y_j) * (z_i + z_j) )
            # ny = sum( (z_i - z_j) * (x_i + x_j) )
            # nz = sum( (x_i - x_j) * (y_i + y_j) )
            nnx = 0.0; nny = 0.0; nnz = 0.0
            for k in range(nv):
                v0 = verts[k]
                v1 = verts[(k + 1) % nv]
                x0 = pos[v0 * 3]     - cx;  y0 = pos[v0 * 3 + 1] - cy;  z0 = pos[v0 * 3 + 2] - cz
                x1 = pos[v1 * 3]     - cx;  y1 = pos[v1 * 3 + 1] - cy;  z1 = pos[v1 * 3 + 2] - cz
                nnx += (y0 - y1) * (z0 + z1)
                nny += (z0 - z1) * (x0 + x1)
                nnz += (x0 - x1) * (y0 + y1)

            nnx, nny, nnz = _normalize3(nnx, nny, nnz)

            # Double-sided diffuse + ambient
            d_fwd = max(nnx * lx + nny * ly + nnz * lz, 0.0)
            d_bck = max(-nnx * lx - nny * ly - nnz * lz, 0.0) * 0.4
            intensity = 0.25 + 0.75 * max(d_fwd, d_bck)

            faces.append((avg_vz, verts, intensity))
            fi += step

        # ---- Painter's algorithm: sort back -> front ----
        # Camera looks down -Z; farthest faces have the most-negative vz.
        # Ascending sort draws them first (back to front).
        faces.sort(key=lambda q: q[0])

        # ---- Draw ----
        wire_pen = QtGui.QPen(QtGui.QColor(36, 36, 36))
        wire_pen.setWidth(0)
        no_pen   = QtCore.Qt.NoPen
        no_brush = QtCore.Qt.NoBrush

        # Cooler steel-blue tint reads well on Maya's grey viewport bg.
        for avg_vz, verts, intensity in faces:
            ir = int(120 * intensity)
            ig = int(140 * intensity)
            ib = int(170 * intensity)

            pts = [QtCore.QPointF(sx[v], sy[v]) for v in verts]
            poly = QtGui.QPolygonF(pts)

            # Filled face
            painter.setPen(no_pen)
            painter.setBrush(QtGui.QColor(ir, ig, ib))
            painter.drawPolygon(poly)

            # Wireframe outline (same polygon, no fill)
            painter.setPen(wire_pen)
            painter.setBrush(no_brush)
            painter.drawPolygon(poly)

        # The face/vertex stats are now rendered in the panel footer
        # rather than as an overlay, so the viewer stays clean.

        painter.end()

    # ------------------------------------------------------------------
    # Mouse: orbit + zoom
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._last_pos = event.pos()
            self._press_pos = event.pos()
            self._did_drag = False
        event.accept()

    def mouseMoveEvent(self, event):
        if self._last_pos is None:
            event.ignore()
            return
        dx = event.x() - self._last_pos.x()
        dy = event.y() - self._last_pos.y()
        if self._press_pos is not None:
            tdx = event.x() - self._press_pos.x()
            tdy = event.y() - self._press_pos.y()
            if abs(tdx) + abs(tdy) > 4:
                self._did_drag = True
        # Negate both so drag direction matches intuitive "grab-and-rotate":
        # drag right  -> model turns right (yaw decreases)
        # drag down   -> model tilts down  (pitch decreases)
        self._yaw   = (self._yaw   - dx * 0.5) % 360.0
        self._pitch = max(-89.0, min(89.0, self._pitch + dy * 0.5))
        self._last_pos = event.pos()
        self.update()
        event.accept()

    def mouseReleaseEvent(self, event):
        self._last_pos = None
        event.accept()

    def wheelEvent(self, event):
        delta = event.angleDelta().y()
        factor = 0.88 if delta > 0 else 1.12
        self._dist = max(self._radius * 0.5, self._dist * factor)
        self.update()
        event.accept()


# ======================================================================
# Plugin Panel (outer container)
# ======================================================================

# Maps task status -> (footer right text)
_FOOTER_TEXT = {
    QUEUED:  u"Queued",
    RUNNING: u"Working",
    DONE:    u"Double-click to apply",
    FAILED:  u"Failed",
}


class _PreviewBadge(QtWidgets.QLabel):
    """Small uppercase 'PREVIEW' chip pinned to the top-right of the panel.

    Displayed only when the panel is currently the active preview.
    """

    def __init__(self, parent=None):
        super(_PreviewBadge, self).__init__(u"PREVIEW", parent)
        self.setStyleSheet(
            "QLabel {{"
            "  color: {fg}; background: rgba(59,138,255,40);"
            "  border: 1px solid {fg}; border-radius: 2px;"
            "  font-size: 9px; padding: 1px 5px;"
            "  letter-spacing: 1px;"
            "}}".format(fg=_ACCENT)
        )
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.hide()


class _ThinProgressBar(QtWidgets.QWidget):
    """A 3px horizontal progress strip, used in the panel footer."""

    def __init__(self, parent=None):
        super(_ThinProgressBar, self).__init__(parent)
        self._value = 0     # 0..100
        self.setFixedHeight(3)
        self.setVisible(False)

    def set_value(self, v):
        self._value = max(0, min(100, int(v)))
        self.update()

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        w = self.width(); h = self.height()
        p.fillRect(0, 0, w, h, QtGui.QColor(35, 40, 49))
        if self._value > 0:
            fw = int(w * self._value / 100.0)
            p.fillRect(0, 0, fw, h, QtGui.QColor(_ACCENT))
        p.end()


class PluginPanel(QtWidgets.QFrame):
    """
    One panel per plugin.
    Emits clicked(plugin_id)   on single-click anywhere (incl. 3-D viewer),
           confirmed(plugin_id) on double-click anywhere.
    """

    clicked   = QtCore.Signal(str)
    confirmed = QtCore.Signal(str)

    def __init__(self, plugin_id, plugin_name, plugin_version="", parent=None):
        super(PluginPanel, self).__init__(parent)
        self._plugin_id     = plugin_id
        self._plugin_name   = plugin_name
        self._selected      = False
        self._status        = QUEUED
        self._gen_seconds   = None    # last generation time, in seconds
        self._face_count    = 0       # cached for footer display
        self._gen_start_ms  = None    # epoch ms when RUNNING began (for elapsed time)

        self.setMinimumWidth(PANEL_MIN_W)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Preferred,
            QtWidgets.QSizePolicy.Fixed,
        )
        self.setFixedHeight(PANEL_HEIGHT)
        self._build_ui(plugin_name, plugin_version)
        self._viewer.installEventFilter(self)
        self._apply_border(False)

        # Internal pulse timer that drives the indeterminate "Working" bar
        self._pulse_timer = QtCore.QTimer(self)
        self._pulse_timer.setInterval(60)
        self._pulse_timer.timeout.connect(self._on_pulse)
        self._pulse_value = 0
        # Qt sends an extra MouseButtonRelease after DblClick; ignore it so
        # dock does not reload preview right after replace.
        self._skip_click_after_dbl = False

    # ------------------------------------------------------------------

    def _build_ui(self, name, version):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)   # leave room for the 1-px border
        root.setSpacing(0)

        # ---- Title bar ----
        title_bar = QtWidgets.QWidget()
        title_bar.setFixedHeight(28)
        title_bar.setStyleSheet("background: transparent;")
        tb_layout = QtWidgets.QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(12, 4, 10, 2)
        tb_layout.setSpacing(6)

        self._name_lbl = QtWidgets.QLabel(name)
        self._name_lbl.setStyleSheet(
            "color: {0}; font-size: 12px; font-weight: 500;".format(_FG_MAIN)
        )
        tb_layout.addWidget(self._name_lbl)
        tb_layout.addStretch()

        # PREVIEW badge — added to the title bar, hidden by default.
        self._badge = _PreviewBadge(self)
        tb_layout.addWidget(self._badge)

        if version:
            self._ver_lbl = QtWidgets.QLabel("v{0}".format(version))
            self._ver_lbl.setStyleSheet(
                "color: {0}; font-size: 10px;".format(_FG_FAINT)
            )
            self._ver_lbl.hide()    # version hidden — badge takes that slot
            tb_layout.addWidget(self._ver_lbl)

        root.addWidget(title_bar)

        # ---- 3-D viewer ----
        self._viewer = MeshViewer(self)
        root.addWidget(self._viewer, 1)

        # ---- Footer info bar ----
        footer = QtWidgets.QWidget()
        footer.setFixedHeight(22)
        footer.setStyleSheet("background: transparent;")
        ft = QtWidgets.QHBoxLayout(footer)
        ft.setContentsMargins(12, 0, 12, 4)
        ft.setSpacing(6)

        self._face_lbl = QtWidgets.QLabel("")
        self._face_lbl.setStyleSheet(
            "color: {0}; font-size: 11px; font-weight: 600;".format(_FG_MAIN)
        )
        ft.addWidget(self._face_lbl)
        ft.addStretch()

        self._hint_lbl = QtWidgets.QLabel(_FOOTER_TEXT[QUEUED])
        self._hint_lbl.setStyleSheet(
            "color: {0}; font-size: 10px;".format(_FG_DIM)
        )
        ft.addWidget(self._hint_lbl)

        root.addWidget(footer)

        # ---- Error label (overlays the footer when shown) ----
        self._err_label = QtWidgets.QLabel("")
        self._err_label.setWordWrap(True)
        self._err_label.setVisible(False)
        self._err_label.setAlignment(QtCore.Qt.AlignCenter)
        self._err_label.setStyleSheet(
            "color: {0}; font-size: 10px; padding: 2px 8px;".format(_FG_ERR)
        )
        root.addWidget(self._err_label)

        # ---- Thin progress bar at the very bottom ----
        self._progress = _ThinProgressBar(self)
        root.addWidget(self._progress)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    _PLACEHOLDERS = {
        QUEUED:  u"Waiting",
        RUNNING: u"Working…",
        DONE:    u"No mesh data",
        FAILED:  u"Failed",
    }

    def set_status(self, status):
        import time as _time
        self._status = status
        # Badge shown whenever this panel is the active preview, regardless
        # of status — RUNNING + selected is a legitimate state when the user
        # selects the panel mid-generation.
        self._badge.setVisible(self._selected)
        self._viewer.set_placeholder(self._PLACEHOLDERS.get(status, u"Waiting"))

        if status == RUNNING:
            self._gen_start_ms = _time.time()
            self._pulse_value = 0
            self._progress.setVisible(True)
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()

        if status == DONE:
            self._progress.setVisible(False)
            if self._gen_start_ms is not None:
                self._gen_seconds = _time.time() - self._gen_start_ms
                self._gen_start_ms = None
        elif status == FAILED:
            self._progress.setVisible(False)
            self._gen_start_ms = None
        elif status == QUEUED:
            self._progress.setVisible(False)
            self._gen_seconds = None

        self._refresh_footer()

    def load_fbx(self, fbx_path):
        """Load an FBX file into the 3-D viewer."""
        pos, _nrm, faces, _ = load_fbx_mesh(fbx_path)
        if pos is None:
            self._err_label.setText(u"FBX load failed: {0}".format(fbx_path))
            self._err_label.setVisible(True)
            self._face_count = 0
        else:
            self._err_label.setVisible(False)
            self._viewer.load_mesh(pos, face_polys=faces)
            self._face_count = len(faces) if faces else 0
        self._refresh_footer()

    def set_error(self, msg):
        self._status = FAILED
        self._pulse_timer.stop()
        self._progress.setVisible(False)
        self._err_label.setText(msg)
        self._err_label.setVisible(True)
        self._viewer.clear_mesh()
        self._face_count = 0
        self._refresh_footer()

    def set_selected(self, selected):
        self._selected = selected
        self._badge.setVisible(selected)
        self._apply_border(selected)

    def reset(self):
        """Reset panel to empty queued state."""
        self._viewer.clear_mesh()
        self._err_label.setVisible(False)
        self._face_count = 0
        self._gen_seconds = None
        self._gen_start_ms = None
        self._pulse_timer.stop()
        self._progress.setVisible(False)
        self._status = QUEUED
        self._refresh_footer()

    # ------------------------------------------------------------------
    # Footer rendering
    # ------------------------------------------------------------------

    def _refresh_footer(self):
        # Left side: face-count badge — only meaningful when DONE
        if self._status == DONE and self._face_count > 0:
            self._face_lbl.setText(u"{0} △".format(_fmt_count(self._face_count)))
        else:
            self._face_lbl.setText(u"")

        # Right side: hint text varies by status
        if self._status == DONE:
            if self._gen_seconds is not None and self._gen_seconds >= 0.05:
                hint = u"Double-click to apply · {0:.1f}s".format(self._gen_seconds)
            else:
                hint = _FOOTER_TEXT[DONE]
            color = _FG_DIM
        elif self._status == RUNNING:
            hint = _FOOTER_TEXT[RUNNING]
            color = _ACCENT
        elif self._status == FAILED:
            hint = _FOOTER_TEXT[FAILED]
            color = _FG_ERR
        else:
            hint = _FOOTER_TEXT[QUEUED]
            color = _FG_FAINT
        self._hint_lbl.setText(hint)
        self._hint_lbl.setStyleSheet(
            "color: {0}; font-size: 10px;".format(color)
        )

    def _on_pulse(self):
        """Drive an indeterminate left-to-right shimmer while RUNNING."""
        self._pulse_value = (self._pulse_value + 4) % 100
        self._progress.set_value(self._pulse_value)

    # ------------------------------------------------------------------
    # Event filter: forward clicks/double-clicks on MeshViewer to panel
    # signals while letting the viewer still handle orbit/zoom.
    # ------------------------------------------------------------------

    def eventFilter(self, obj, event):
        if obj is self._viewer:
            et = event.type()
            if et == QtCore.QEvent.MouseButtonDblClick:
                if event.button() == QtCore.Qt.LeftButton:
                    self._skip_click_after_dbl = True
                    self.confirmed.emit(self._plugin_id)
                return True
            if et == QtCore.QEvent.MouseButtonRelease:
                if event.button() != QtCore.Qt.LeftButton:
                    return False
                if self._skip_click_after_dbl:
                    self._skip_click_after_dbl = False
                    return True
                # Orbit drag should not trigger preview.
                if getattr(self._viewer, "_did_drag", False):
                    self._viewer._did_drag = False
                    return False
                self.clicked.emit(self._plugin_id)
        return super(PluginPanel, self).eventFilter(obj, event)

    def mouseReleaseEvent(self, event):
        # Title/footer dblclick sets skip; clear it on any panel release so the
        # next viewer click is not swallowed.
        if self._skip_click_after_dbl:
            self._skip_click_after_dbl = False
        super(PluginPanel, self).mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        # Footer / title bar double-click (viewer uses eventFilter above).
        if event.button() == QtCore.Qt.LeftButton:
            self._skip_click_after_dbl = True
            self.confirmed.emit(self._plugin_id)
        super(PluginPanel, self).mouseDoubleClickEvent(event)

    # ------------------------------------------------------------------

    def _apply_border(self, selected):
        if selected:
            border = _BORDER_HOT
            bg     = _BG_SOFT
            border_w = 2
        else:
            border = _BORDER
            bg     = _BG
            border_w = 1
        self.setStyleSheet(
            "PluginPanel {{ border: {w}px solid {c}; border-radius: 6px;"
            " background: {bg}; }}".format(w=border_w, c=border, bg=bg)
        )

    def sizeHint(self):
        return QtCore.QSize(PANEL_MIN_W, PANEL_HEIGHT)


# ======================================================================
# ui/lod_view.py
# ======================================================================

"""
GeoPicker - LOD View
=====================
Scroll area containing all PluginPanel widgets in a FlowLayout.
One PluginPanel is created per plugin and reused across batch items.
"""

from PySide2 import QtCore, QtWidgets



class LodView(QtWidgets.QScrollArea):
    """
    Hosts N PluginPanel widgets (one per plugin) in a FlowLayout.
    Exposes signals forwarded from individual panels.
    """

    panel_clicked   = QtCore.Signal(str)   # plugin_id
    panel_confirmed = QtCore.Signal(str)   # plugin_id

    def __init__(self, parent=None):
        super(LodView, self).__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        # No background — defer to Maya's native palette.
        self.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.viewport().setStyleSheet("background: transparent;")

        self._container = QtWidgets.QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._flow = FlowLayout(h_spacing=12, v_spacing=12)
        self._container.setLayout(self._flow)
        self.setWidget(self._container)

        self._panels = {}   # plugin_id → PluginPanel

    # ------------------------------------------------------------------
    # Panel management
    # ------------------------------------------------------------------

    def build_panels(self, plugins):
        """
        Create (or recreate) one PluginPanel per plugin entry.
        plugins = [{"meta": dict, "module": module}, ...]
        """
        # Remove existing panels
        while self._flow.count():
            item = self._flow.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        self._panels.clear()

        for p in plugins:
            meta = p["meta"]
            pid  = meta["id"]
            panel = PluginPanel(
                plugin_id      = pid,
                plugin_name    = meta.get("name",    pid),
                plugin_version = meta.get("version", ""),
                parent         = self._container,
            )
            panel.clicked.connect(self._on_panel_clicked)
            panel.confirmed.connect(self.panel_confirmed)
            self._flow.addWidget(panel)
            self._panels[pid] = panel

        self._container.adjustSize()

    def reset_all(self, clear_selection=True):
        """Reset every panel to QUEUED state.

        clear_selection: when False, leaves each panel's PREVIEW highlight
        untouched.  Callers that just want to refresh status/mesh content
        (e.g. selection-change cache redraw) pass False so the user's
        active preview pick is not silently dropped.
        """
        for panel in self._panels.values():
            panel.set_status(QUEUED)
            if clear_selection:
                panel.set_selected(False)
            panel.reset()

    # ------------------------------------------------------------------
    # Task result handling
    # ------------------------------------------------------------------

    def on_task_done(self, task):
        """Called by dock after each GenerationTask completes."""
        panel = self._panels.get(task.plugin_id)
        if panel is None:
            return
        panel.set_status(task.status)
        if task.status == DONE and task.fbx_path:
            panel.load_fbx(task.fbx_path)
        elif task.status == FAILED:
            panel.set_error(task.error or u"Unknown error")

    def set_panel_selected(self, plugin_id):
        for pid, panel in self._panels.items():
            panel.set_selected(pid == plugin_id)
        if plugin_id is None:
            self._clear_maya_selection()

    def clear_panel_highlight(self):
        """Unhighlight plugin cards without touching Maya selection."""
        for panel in self._panels.values():
            panel.set_selected(False)

    @staticmethod
    def _clear_maya_selection():
        """No plugin card selected — keep Maya selection empty."""
        try:
            import maya.cmds as cmds
            cmds.select(clear=True)
        except Exception:
            pass

    def get_panel(self, plugin_id):
        """Return the PluginPanel for the given plugin_id, or None."""
        return self._panels.get(plugin_id)

    # ------------------------------------------------------------------
    # Signal forwarders
    # ------------------------------------------------------------------

    def _on_panel_clicked(self, plugin_id):
        self.set_panel_selected(plugin_id)
        self.panel_clicked.emit(plugin_id)


# ======================================================================
# ui/dock.py
# ======================================================================

"""
GeoPicker - Main Dock Panel
============================
workspaceControl docked to the Channel Box area.
Milestone B: selection watcher + generation queue + plugin panels.
"""

import os
import sys
import tempfile

import maya.cmds as cmds
from maya.app.general.mayaMixin import MayaQWidgetDockableMixin
from PySide2 import QtWidgets, QtCore, QtGui

# colour aliases already set above (theme section)

# Tool root: prefer geopicker.TOOL_ROOT (survives execfile without __file__)
try:
    from geopicker import TOOL_ROOT
except Exception:
    _dock_file = __file__
    if isinstance(_dock_file, bytes):
        _dock_file = _dock_file.decode(sys.getfilesystemencoding() or "mbcs")
    TOOL_ROOT = os.path.dirname(os.path.abspath(_dock_file))






# ======================================================================
# Mesh-progress strip — one coloured chip per mesh in the batch
# ======================================================================

class _ProgressStrip(QtWidgets.QWidget):
    """
    Renders a horizontal row of N small rounded chips, each representing
    one mesh in the current batch.  Status comes from outside via
    set_states(list_of_strings) where each string is one of:
        'pending'  — unstarted / pure queue
        'queued'   — generating in queue (light blue)
        'current'  — currently being reviewed by the user (cyan)
        'done'     — replacement applied
        'failed'   — generation failed
    """

    def __init__(self, parent=None):
        super(_ProgressStrip, self).__init__(parent)
        self._states = []
        self.setFixedHeight(6)
        self._chip_h = 4

    # ------------------------------------------------------------------

    def set_states(self, states):
        self._states = list(states)
        self.update()

    def clear(self):
        self._states = []
        self.update()

    # ------------------------------------------------------------------

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        p.setPen(QtCore.Qt.NoPen)

        n = len(self._states)
        if n == 0:
            p.end(); return

        w = self.width()
        # 4 px gap between chips, chips fill available width
        gap = 2
        total_gap = gap * (n - 1)
        chip_w = max(4, int((w - total_gap) / float(n)))
        x = 0
        y = (self.height() - self._chip_h) // 2

        colours = {
            "pending": _CHIP_PENDING,
            "queued":  _ACCENT,
            "current": _CHIP_CURRENT,
            "done":    _CHIP_DONE,
            "failed":  _CHIP_FAILED,
        }
        for st in self._states:
            colour = colours.get(st, _CHIP_PENDING)
            p.setBrush(QtGui.QColor(colour))
            p.drawRoundedRect(x, y, chip_w, self._chip_h, 1, 1)
            x += chip_w + gap
        p.end()


class GeoPickerDock(MayaQWidgetDockableMixin, QtWidgets.QWidget):

    TOOL_NAME = "GeoPicker"

    def workspace_control_name(self):
        return self.TOOL_NAME + "WorkspaceControl"

    def show(self, dockable=True, area="right", floating=False,
             allowedArea=None, retain=True):
        """
        Dock via MayaQWidgetDockableMixin, then pin beside Channel Box.
        tabToControl runs only while the control is still floating (once).
        """
        if allowedArea is None:
            allowedArea = "right"
        control_name = self.workspace_control_name()

        if cmds.workspaceControl(control_name, exists=True):
            if self._workspace_has_panel(control_name):
                self._ensure_docked_to_channel_box(control_name)
                return
            try:
                cmds.deleteUI(control_name)
            except Exception:
                pass

        super(GeoPickerDock, self).show(
            dockable=True,
            area=area,
            floating=False,
            allowedArea=allowedArea,
            retain=retain,
        )

        if cmds.workspaceControl(control_name, exists=True):
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    label="GeoPicker",
                )
            except Exception:
                pass
            self._process_ui_events()
            self._ensure_docked_to_channel_box(control_name)
            self._process_ui_events()
            if self._is_floating(control_name):
                self._ensure_docked_to_channel_box(control_name)

    @staticmethod
    def _process_ui_events():
        try:
            from PySide2 import QtWidgets
            app = QtWidgets.QApplication.instance()
            if app:
                app.processEvents()
        except Exception:
            pass

    @staticmethod
    def _is_floating(control_name):
        try:
            return bool(cmds.workspaceControl(control_name, q=True, floating=True))
        except Exception:
            return True

    @staticmethod
    def _ensure_docked_to_channel_box(control_name):
        """
        Pin panel to the right column (Attribute Editor / Channel Box stack).
        Only runs placement while floating==True (avoids panel spam).
        """
        if not cmds.workspaceControl(control_name, exists=True):
            return

        if not GeoPickerDock._is_floating(control_name):
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    visible=True,
                    restore=True,
                )
            except Exception:
                pass
            return

        try:
            cmds.workspaceControl(
                control_name,
                edit=True,
                floating=False,
                visible=True,
                restore=True,
            )
        except Exception:
            pass

        # Same vertical stack as Channel Box in Maya 2020 (AE tab works reliably).
        for target in ("AttributeEditor", "ChannelBox"):
            if not cmds.workspaceControl(target, exists=True):
                continue
            try:
                cmds.workspaceControl(
                    control_name,
                    edit=True,
                    tabToControl=[target, -1],
                )
                if not GeoPickerDock._is_floating(control_name):
                    return
            except Exception:
                pass

        try:
            cmds.workspaceControl(
                control_name,
                edit=True,
                dockToMainWindow=["right", 1],
            )
        except Exception:
            pass

    def _workspace_has_panel(self, control_name):
        try:
            import maya.OpenMayaUI as omui
            from shiboken2 import wrapInstance
            from PySide2.QtWidgets import QWidget
            ptr = omui.MQtUtil.findControl(control_name)
            if not ptr:
                return False
            host = wrapInstance(int(ptr), QWidget)
            if not host:
                return False
            if host is self:
                return True
            for child in host.findChildren(QWidget):
                if child is self:
                    return True
        except Exception:
            pass
        return False

    def __init__(self, parent=None):
        super(GeoPickerDock, self).__init__(parent=parent)
        self.setObjectName(self.TOOL_NAME)
        self.setWindowTitle("GeoPicker")
        self.setMinimumWidth(420)
        # No custom background — let Maya's native palette show through so
        # the tool blends with the rest of the UI.  We only set the text
        # colour as a default.
        self.setStyleSheet("color: {0};".format(_FG_MAIN))

        self._plugins        = []
        self._batch_list     = []       # watcher's current scene mesh list (mutable)
        self._current_idx    = 0        # display position in _batch_list (not used for processing)
        self._lod_manager    = None
        self._watcher        = None
        self._preview_mgr    = None
        self._replace_mgr    = None
        self._suppress_watcher   = False  # suppress watcher callbacks during internal ops
        self._suppress_by_deferred = False  # deferred restore pending; block outer finally
        self._user_sel       = []        # last known user Maya selection (restored after ops)
        self._replaced_nodes = set()     # long_names of nodes created by Replace (ignored by watcher)

        # Shared work directory — created once, never deleted on close.
        # FBX files and cache_index.json persist here across Maya sessions.
        self._work_dir = os.path.join(tempfile.gettempdir(), "GeoPicker_work")
        if not os.path.isdir(self._work_dir):
            try:
                os.makedirs(self._work_dir)
            except Exception:
                pass

        # Persistent LOD cache (loaded from disk at startup)
        self._cache_mgr = CacheManager(self._work_dir)

        # Processing queue — set at generation time, never reordered by the watcher.
        # _gen_batch[_gen_batch_pos] is always the item currently being reviewed.
        # long_name entries are updated in-place after a replacement.
        self._gen_batch      = []       # [{"long_name": str, "short_name": str}, ...]
        self._gen_batch_pos  = 0        # current queue position

        # Non-blocking generation task queue ([(task, fn), ...]).
        # Populated in _on_generate; drained one item per evalDeferred tick.
        self._gen_task_queue  = []
        self._gen_cancelled   = False   # set True in closeEvent to abort chain

        # The Maya selection active when the user clicked "Generate".
        # Usually the top-level group (e.g. |TestGroup).  Used as the
        # Maya selection captured when the user clicked Generate.

        # Deferred auto-navigation target (-1 = none pending)
        self._pending_nav_pos = -1
        self._last_replace_node = None
        self._confirm_busy = False
        self._block_preview_click = False
        # After last-item replace finishes, ignore further panel preview clicks
        # (stray Qt Release / accidental click must not reload |_GeoPicker_Preview).
        self._queue_finished = False

        # Global simplification percentage (applied to all plugins)
        self._percentage     = 10.0

        # Debounce timer: auto-regenerate current item after slider settles
        self._regen_timer = QtCore.QTimer(self)
        self._regen_timer.setSingleShot(True)
        self._regen_timer.timeout.connect(self._regen_current_item)

        self._build_ui()
        self._load_plugins()
        self._start_watcher()
        self._init_managers()

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def closeEvent(self, event):
        self._regen_timer.stop()
        # Abort any in-flight non-blocking generation chain
        self._gen_cancelled = True
        self._gen_task_queue = []
        # Stop selection watcher
        self._stop_watcher()
        # Clear preview reference
        if self._preview_mgr is not None:
            try:
                self._preview_mgr.destroy(restore_source=True)
            except Exception:
                pass
        # Call cleanup on every loaded plugin module
        for p in self._plugins:
            module = p.get("module")
            if module and hasattr(module, "cleanup"):
                try:
                    module.cleanup(self._work_dir)
                except Exception:
                    pass
        # Save cache index to disk so results persist across Maya sessions.
        try:
            self._cache_mgr.save()
        except Exception:
            pass
        # Remove intermediate files (OBJ, hipnc, temp scripts) but keep
        # FBX outputs and cache_index.json so the cache stays valid.
        try:
            if os.path.isdir(self._work_dir):
                keep_exts = {".fbx", ".json"}
                for fname in os.listdir(self._work_dir):
                    if os.path.splitext(fname)[1].lower() not in keep_exts:
                        try:
                            os.remove(os.path.join(self._work_dir, fname))
                        except Exception:
                            pass
        except Exception:
            pass
        super(GeoPickerDock, self).closeEvent(event)

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 4)
        root.setSpacing(4)

        # Header: selection + actions + keep-% (compact single row)
        header_card = QtWidgets.QFrame()
        header_card.setObjectName("HeaderCard")
        header_card.setStyleSheet(
            "QFrame#HeaderCard {{ background: {bg}; border-radius: 6px;"
            " border: 1px solid {sep}; }}".format(bg=_BG_HEADER, sep=_SEP)
        )
        header_card.setFixedHeight(36)
        hdr = QtWidgets.QHBoxLayout(header_card)
        hdr.setContentsMargins(10, 2, 6, 2)
        hdr.setSpacing(6)

        self._model_label = QtWidgets.QLabel(u"No selection")
        self._model_label.setStyleSheet(
            "font-weight: 600; font-size: 12px; color: {0};".format(_FG_MAIN)
        )
        self._model_label.setMaximumWidth(160)
        hdr.addWidget(self._model_label)

        self._stats_label = QtWidgets.QLabel(u"")
        self._stats_label.setStyleSheet(
            "color: {0}; font-size: 11px;".format(_FG_DIM)
        )
        hdr.addWidget(self._stats_label)

        hdr.addStretch()

        self._generate_btn = QtWidgets.QPushButton(u"Generate")
        self._generate_btn.setEnabled(False)
        self._generate_btn.setFixedHeight(26)
        self._generate_btn.setFixedWidth(70)
        self._generate_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._generate_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{a}; color:white; border:none; border-radius:4px;"
            "  font-weight:600; font-size:11px;"
            "}}"
            "QPushButton:hover {{ background:{ah}; }}"
            "QPushButton:disabled {{ background:{bg}; color:{f}; }}".format(
                a=_ACCENT, ah=_ACCENT_HOVER, bg=_BG_BTN, f=_FG_FAINT
            )
        )
        self._generate_btn.clicked.connect(self._on_generate)
        hdr.addWidget(self._generate_btn)

        self._cleanup_btn = QtWidgets.QPushButton(u"Clean")
        self._cleanup_btn.setFixedHeight(26)
        self._cleanup_btn.setFixedWidth(52)
        self._cleanup_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._cleanup_btn.setToolTip(
            u"Clear FBX cache, _GeoPicker_Originals, and plugin temp files"
        )
        self._cleanup_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{bg}; color:{fg}; border:1px solid {bd};"
            "  border-radius:4px; font-size:11px;"
            "}}"
            "QPushButton:hover {{ background:{bh}; }}".format(
                bg=_BG_BTN, bh=_BG_BTN_HOVER, fg=_FG_MAIN, bd=_SEP
            )
        )
        self._cleanup_btn.clicked.connect(self._on_cleanup)
        hdr.addWidget(self._cleanup_btn)

        # Keep-% at end of header (no slider)
        keep_lbl = QtWidgets.QLabel(u"Keep")
        keep_lbl.setStyleSheet("color: {0}; font-size: 11px;".format(_FG_DIM))
        hdr.addWidget(keep_lbl)

        self._ratio_spin = QtWidgets.QSpinBox()
        self._ratio_spin.setRange(1, 100)
        self._ratio_spin.setValue(10)
        self._ratio_spin.setSuffix(u"%")
        self._ratio_spin.setFixedWidth(62)
        self._ratio_spin.setFixedHeight(24)
        self._ratio_spin.setToolTip(
            u"Face keep percentage (1–100). Changing regenerates the current item."
        )
        self._ratio_spin.setStyleSheet(
            "QSpinBox {{"
            "  background:{bg}; color:{fg}; border:1px solid {bd};"
            "  border-radius:3px; padding: 0 2px; font-size:11px;"
            "}}"
            "QSpinBox::up-button, QSpinBox::down-button {{ width: 14px; }}".format(
                bg=_BG_FIELD, fg=_FG_MAIN, bd=_SEP
            )
        )
        self._ratio_spin.valueChanged.connect(self._on_ratio_changed)
        hdr.addWidget(self._ratio_spin)

        root.addWidget(header_card)

        # Mesh-progress strip (minimal height)
        strip_row = QtWidgets.QHBoxLayout()
        strip_row.setContentsMargins(2, 0, 2, 0)
        strip_row.setSpacing(4)

        self._progress_strip = _ProgressStrip()
        strip_row.addWidget(self._progress_strip, 1)

        self._counter_label = QtWidgets.QLabel(u"")
        self._counter_label.setStyleSheet(
            "color: {0}; font-size: 9px; min-width: 28px;".format(_FG_DIM)
        )
        self._counter_label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        strip_row.addWidget(self._counter_label)

        root.addLayout(strip_row)

        # Plugin panels
        self._lod_view = LodView(self)
        self._lod_view.panel_clicked.connect(self._on_panel_clicked)
        self._lod_view.panel_confirmed.connect(self._on_panel_confirmed)
        root.addWidget(self._lod_view, 1)

        # Footer
        footer = QtWidgets.QHBoxLayout()
        footer.setContentsMargins(2, 0, 2, 0)
        footer.setSpacing(4)
        try:
            import geopicker as _gp_mod
            _build = getattr(_gp_mod, "BUILD_ID", "dev")
        except Exception:
            _build = "dev"
        ftr_left = QtWidgets.QLabel(u"GeoPicker " + _build)
        ftr_left.setStyleSheet("color: {0}; font-size: 10px;".format(_FG_FAINT))
        footer.addWidget(ftr_left)
        footer.addStretch()
        root.addLayout(footer)

    # ------------------------------------------------------------------
    # Plugin loading
    # ------------------------------------------------------------------

    def _load_plugins(self):
        plugin_dir = os.path.join(TOOL_ROOT, "plugins")
        try:
            from geopicker import load_plugins
            self._plugins = load_plugins(plugin_dir)
        except Exception as e:
            cmds.warning("[GeoPicker] Plugin loader error: {0}".format(e))
            self._plugins = []

        if self._plugins:
            self._lod_view.build_panels(self._plugins)
        else:
            cmds.warning(u"[GeoPicker] No plugins found — check the plugins/ folder")

    # ------------------------------------------------------------------
    # Manager init
    # ------------------------------------------------------------------

    def _init_managers(self):
        try:
            from geopicker import PreviewManager
            self._preview_mgr = PreviewManager()
        except Exception as e:
            cmds.warning("[GeoPicker] PreviewManager init error: {0}".format(e))

        try:
            from geopicker import ReplaceManager
            self._replace_mgr = ReplaceManager(self._preview_mgr)
        except Exception as e:
            cmds.warning("[GeoPicker] ReplaceManager init error: {0}".format(e))

    # ------------------------------------------------------------------
    # Selection watcher
    # ------------------------------------------------------------------

    def _start_watcher(self):
        try:
            from geopicker import SelectionWatcher
            self._watcher = SelectionWatcher(self._on_selection_changed)
            self._watcher.start()
            self._watcher.refresh()
        except Exception as e:
            cmds.warning("[GeoPicker] SelectionWatcher error: {0}".format(e))

    def _stop_watcher(self):
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None

    def _on_selection_changed(self, batch_list, msg):
        # Ignore callbacks that fire during preview clear / replace / navigation —
        # those operations manipulate Maya scene nodes and can trigger selection
        # changes that would incorrectly reset batch_list and current_idx.
        if self._suppress_watcher:
            return

        # Ignore selections that are entirely GeoPicker-replaced nodes (_new meshes).
        # The watcher already filters _GeoPickerPreview / _GeoPicker_ nodes;
        # this handles the permanently imported replacement meshes.
        if msg and batch_list and self._replaced_nodes:
            try:
                raw_sel = cmds.ls(selection=True, long=True) or []
                if raw_sel and all(n in self._replaced_nodes for n in raw_sel):
                    return
            except Exception:
                pass

        # Guard against "Internal C++ object already deleted" when the dock
        # is in the process of being closed but a deferred scriptJob fires.
        try:
            # Snapshot before overwrite — old/new compare needs the previous list.
            old_batch = list(self._batch_list or [])
            self._batch_list = batch_list

            # _current_idx tracks position in _batch_list for fallback display.
            # When _gen_batch is active, _gen_batch_pos is the authoritative
            # processing position — don't let the watcher touch it.
            if not self._gen_batch:
                old_nodes = set(b["long_name"] for b in old_batch)
                new_nodes = set(b["long_name"] for b in batch_list)
                if old_nodes != new_nodes:
                    self._current_idx = 0
                    self._gen_batch = []
                    self._gen_batch_pos = 0
                    self._queue_finished = False
                else:
                    if 0 <= self._current_idx < len(batch_list):
                        pass  # idx still valid
                    elif batch_list:
                        self._current_idx = 0
                # Clamp
                if batch_list:
                    self._current_idx = min(self._current_idx, len(batch_list) - 1)

            # Remember the live Maya selection — only for genuine user selections.
            # When msg="" the watcher returned the existing batch unchanged because
            # only GeoPicker-internal nodes (preview ref, originals group) are
            # selected; updating _user_sel in that case would overwrite the real
            # user selection (TestGroup) with an internal node path that will be
            # gone before deferred navigation runs.
            if batch_list and msg:
                self._user_sel = cmds.ls(selection=True, long=True) or []

            has_sel    = len(batch_list) > 0
            has_plugin = len(self._plugins) > 0

            self._generate_btn.setEnabled(has_sel and has_plugin)

            # Empty msg: internal GeoPicker selection; keep batch, leave header alone.
            # Visible state is carried by model/stats labels and the progress strip.

            # Auto-navigate: when exactly one mesh is selected and it exists
            # in the current processing queue, jump to that item's results.
            # Only applies when a queue is active and the selection was a
            # genuine user action (msg != "").
            # The actual navigation is deferred because _show_current_results()
            # temporarily imports FBX data (via load_fbx_mesh) which changes
            # Maya's selection and could cause re-entrant watcher callbacks.
            if msg and self._gen_batch and len(batch_list) == 1:
                selected_node = batch_list[0]["long_name"]
                for i, item in enumerate(self._gen_batch):
                    if item["long_name"] == selected_node:
                        if i != self._gen_batch_pos:
                            self._pending_nav_pos = i
                            cmds.evalDeferred(self._do_deferred_nav)
                        break

            # When not actively generating, show cached LOD results for the
            # current selection.  load_fbx temporarily imports Maya nodes, so
            # we suppress the watcher and schedule a deferred selection restore
            # (same pattern as _advance_queue) to keep the user's selection intact.
            if msg and batch_list and not self._gen_batch:
                self._suppress_watcher = True
                self._suppress_by_deferred = True
                try:
                    self._show_from_cache()
                except Exception:
                    self._suppress_by_deferred = False
                    self._suppress_watcher = False
                else:
                    cmds.evalDeferred(
                        self._deferred_restore_and_release, lowestPriority=True
                    )

            self._refresh_header()
        except RuntimeError:
            # Widget was deleted while this deferred callback was queued.
            pass

    # ------------------------------------------------------------------
    # Keep percentage
    # ------------------------------------------------------------------

    def _on_ratio_changed(self, value):
        """Update global percentage and auto-regenerate current item after debounce."""
        self._percentage = float(value)
        if self._lod_manager is not None and self._batch_list:
            self._regen_timer.start(800)

    def _regen_current_item(self):
        """Re-generate all plugin panels for the current queue item with the new percentage."""
        if self._lod_manager is None or not self._gen_batch:
            return
        if self._gen_batch_pos >= len(self._gen_batch):
            return
        main_batch = self._lod_manager.batch
        if not main_batch:
            return

        # Don't snapshot/restore the selection here — load_fbx_mesh and the
        # plugin generators preserve it on their own.
        self._stop_watcher()

        current_item = self._gen_batch[self._gen_batch_pos]
        target_name = current_item["long_name"]  # used to match main_batch entry by name
        work_dir = self._lod_manager._work_dir
        n_plugins = len(self._plugins)

        try:
            self._lod_view.reset_all()
        except Exception:
            pass
        try:
            self._generate_btn.setEnabled(False)
        except RuntimeError:
            pass

        from geopicker import LodManager

        _done = [0]

        def on_task(task):
            _done[0] += 1
            panel = self._lod_view.get_panel(task.plugin_id)
            if panel:
                panel.set_status(task.status)
                if task.status == "done" and task.fbx_path:
                    panel.load_fbx(task.fbx_path)
                elif task.status == "failed":
                    panel.set_error(task.error or u"Failed")
            try:
                QtWidgets.QApplication.processEvents()
            except Exception:
                pass

        options = {"percentage": self._percentage}
        mini_mgr = LodManager(work_dir, task_done_cb=on_task, all_done_cb=None)
        mini_mgr.build([current_item], self._plugins, options=options)

        try:
            mini_mgr.run()
        finally:
            # Copy task results back into the matching main_batch entry.
            # Match by source_node name rather than by index because _batch_list
            # and main_batch may have diverged in ordering after a replace+watcher cycle.
            mini_batch = mini_mgr.batch
            if mini_batch:
                main_idx = None
                for i, e in enumerate(main_batch):
                    if e.get("source_node") == target_name:
                        main_idx = i
                        break
                if main_idx is not None:
                    main_batch[main_idx]["tasks"] = mini_batch[0]["tasks"]

            # Selection is preserved by load_fbx_mesh / replace_manager;
            # nothing to do here.
            self._start_watcher()

        n_failed = sum(1 for t in mini_mgr.all_tasks if t.status == "failed")
        try:
            self._generate_btn.setEnabled(bool(self._batch_list and self._plugins))
            if n_failed:
                cmds.warning(
                    u"[GeoPicker] Regen finished, {0} failed".format(n_failed)
                )
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Header navigation
    # ------------------------------------------------------------------

    def _refresh_header(self):
        # Decide which list / position to use as the authoritative source.
        if self._gen_batch:
            batch = self._gen_batch
            pos   = min(self._gen_batch_pos, len(batch) - 1) if batch else 0
        else:
            batch = self._batch_list
            pos   = min(self._current_idx, len(batch) - 1) if batch else 0

        n = len(batch)

        # ---- Model name + stats ----
        if n == 0:
            self._model_label.setText(u"No selection")
            self._stats_label.setText(u"")
            self._counter_label.setText(u"")
            self._progress_strip.clear()
            return

        item = batch[pos]
        name = item["short_name"]
        if len(name) > 22:
            name = name[:20] + u"…"
        self._model_label.setText(name)


        # ---- Progress strip states ----
        states = []
        for i in range(n):
            if self._gen_batch:
                # During / after generation, look up the task results.
                node_name = batch[i]["long_name"]
                st = self._chip_state_for(node_name)
                # Mark the currently-reviewed mesh in cyan
                if i == pos and st in ("done", "queued", "pending"):
                    st = "current"
                states.append(st)
            else:
                states.append("current" if i == pos else "pending")
        self._progress_strip.set_states(states)



    def _chip_state_for(self, node_name):
        """Map a queue node to a progress-strip chip state."""
        if self._lod_manager is None:
            return "pending"
        # Find the matching entry in lod_manager batch
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == node_name:
                entry = e
                break
        if entry is None:
            return "pending"
        statuses = [t.status for t in entry.get("tasks", {}).values()]
        if not statuses:
            return "pending"
        if any(s == "failed" for s in statuses):
            return "failed"
        if all(s == "done" for s in statuses):
            return "done"
        if any(s == "running" for s in statuses):
            return "queued"
        if all(s == "queued" for s in statuses):
            return "pending"
        return "queued"



    def _clear_preview_and_selection(self):
        """Hide preview for queue navigation; restore source visibility."""
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.hide()
                except Exception:
                    pass
            self._lod_view.set_panel_selected(None)
        finally:
            self._suppress_watcher = _prev  # restore, not unconditionally False

    def _collect_replaced_nodes_for_batch(self):
        """Gather all *_new nodes belonging to the active processing queue."""
        nodes = []
        seen = set()

        def _add(n):
            if not n or n in seen:
                return
            if not cmds.objExists(n):
                return
            seen.add(n)
            nodes.append(n)

        if self._last_replace_node:
            _add(self._last_replace_node)

        for entry in self._gen_batch or []:
            ln = entry.get("long_name") or ""
            short = entry.get("short_name") or ""
            if ln.endswith("_new"):
                _add(ln)
                continue
            if short:
                base = short.split(":")[-1]
                if not base.endswith("_new"):
                    base = base + "_new"
                parent = "|".join(ln.split("|")[:-1]) if "|" in ln else ""
                if parent:
                    _add(parent + "|" + base)
                for hit in cmds.ls("*{0}".format(base), long=True) or []:
                    if hit.split("|")[-1] == base:
                        _add(hit)

        return nodes

    def _finish_batch_queue(self):
        """
        Last queue item replaced: delete preview entirely and show *_new mesh.
        """
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.destroy()
                except Exception:
                    pass
            self._lod_view.set_panel_selected(None)
            nodes = self._collect_replaced_nodes_for_batch()
            for n in nodes:
                try:
                    from geopicker import ReplaceManager
                    ReplaceManager._ensure_node_visible(n)
                except Exception:
                    pass
            if nodes:
                pick = self._last_replace_node
                if not pick or not cmds.objExists(pick):
                    pick = nodes[-1]
                try:
                    cmds.select(pick, replace=True, noExpand=True)
                except Exception:
                    pass
            self._last_replace_node = None
            self._queue_finished = True
        finally:
            self._suppress_watcher = _prev

    def _show_current_results(self):
        """Refresh plugin panels to show results for the current queue item.

        Uses _gen_batch[_gen_batch_pos] as the current item and matches the
        lod_manager.batch entry by source_node name.
        When no active generation queue exists, falls back to cache display.
        """
        if not self._lod_manager or not self._gen_batch:
            self._show_from_cache()
            return
        if self._gen_batch_pos >= len(self._gen_batch):
            return
        target = self._gen_batch[self._gen_batch_pos]["long_name"]
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == target:
                entry = e
                break
        if entry is None:
            return
        for pid, task in entry["tasks"].items():
            panel = self._lod_view.get_panel(pid)
            if panel is None:
                continue
            panel.set_status(task.status)
            if task.status == "done" and task.fbx_path:
                panel.load_fbx(task.fbx_path)
            elif task.status == "failed":
                panel.set_error(task.error or u"Unknown error")

    # ------------------------------------------------------------------
    # Generation
    # ------------------------------------------------------------------

    def _on_generate(self):
        if not self._batch_list or not self._plugins:
            return

        # Capture current selection, but exclude GeoPicker internal nodes
        # (preview references, Originals group) that may be selected after a
        # panel click.  Fall back to _user_sel when the raw snapshot is empty
        # after filtering.
        raw_sel   = cmds.ls(selection=True, long=True) or []
        saved_sel = [n for n in raw_sel
                     if "_GeoPickerPreview" not in n
                     and "_GeoPicker_" not in n]
        if not saved_sel:
            saved_sel = [n for n in self._user_sel
                         if "_GeoPickerPreview" not in n
                         and "_GeoPicker_" not in n]

        # Pause the watcher for the entire duration of generation.
        self._stop_watcher()

        from geopicker import LodManager
        self._lod_manager = LodManager(
            self._work_dir,
            task_done_cb = self._on_task_done,
            all_done_cb  = None,
        )
        options = {"percentage": self._percentage}
        self._lod_manager.build(self._batch_list, self._plugins, options=options)

        # Freeze the processing queue at generation time in DAG order.
        # This list is never reordered by the watcher; only long_name is
        # patched in-place after a replacement.
        self._gen_batch     = [dict(b) for b in self._batch_list]
        self._gen_batch_pos = 0
        self._queue_finished = False

        # Reset UI
        self._lod_view.reset_all()
        self._generate_btn.setEnabled(False)
        self._refresh_header()

        # Non-blocking parallel: export/prepare on main thread, then mayapy /
        # hython workers; poll via evalDeferred until finished.
        self._gen_cancelled = False
        self._lod_manager.start()
        for _t in self._lod_manager.all_tasks:
            if _t.status == "running":
                try:
                    self._on_task_done(_t)
                except Exception:
                    pass
        cmds.evalDeferred(self._poll_gen_tasks)

    def _poll_gen_tasks(self):
        """Deferred: collect finished workers and keep UI responsive."""
        if self._gen_cancelled or self._lod_manager is None:
            self._start_watcher()
            return

        # Notify newly-running tasks so panels show progress.
        for _t in self._lod_manager.all_tasks:
            if _t.status == "running" and _t.source_node:
                try:
                    if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
                        current_node = self._gen_batch[self._gen_batch_pos]["long_name"]
                        if _t.source_node == current_node:
                            self._lod_view.on_task_done(_t)
                except Exception:
                    pass

        done = False
        try:
            done = self._lod_manager.poll()
        except Exception as e:
            cmds.warning("[GeoPicker] poll failed: {0}".format(e))
            done = True

        if done:
            if not self._gen_cancelled:
                self._on_all_done()
            self._start_watcher()
            return

        cmds.evalDeferred(self._poll_gen_tasks)

    def _on_task_done(self, task):
        """Called after each task; update progress and panels."""
        if self._lod_manager is None:
            return

        # Persist result in the cache so it survives this generation session.
        if task.status == "done" and task.fbx_path:
            self._cache_mgr.set(task.source_node, task.plugin_id, task.fbx_path)

        # Update panels immediately when the completed task belongs to the
        # currently displayed queue item.  Tasks for non-current items are
        # stored in lod_manager.batch and loaded by _show_current_results()
        # when the user navigates to that item.
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            current_node = self._gen_batch[self._gen_batch_pos]["long_name"]
            if task.source_node == current_node:
                self._lod_view.on_task_done(task)

        # Update the chip strip so artists can watch progress per-mesh.
        try:
            self._refresh_header()
        except Exception:
            pass

    def _on_all_done(self):
        total  = self._lod_manager.total_count if self._lod_manager else 0
        failed = sum(
            1 for t in (self._lod_manager.all_tasks if self._lod_manager else [])
            if t.status == "failed"
        )
        # Persist cache to disk so results survive Maya restarts.
        try:
            self._cache_mgr.save()
        except Exception:
            pass
        # Keep _gen_batch so the artist can review/replace and auto-advance
        # through the batch after generation finishes (Release 1 workflow).
        try:
            if failed:
                cmds.warning(
                    u"[GeoPicker] Generation finished, {0} failed".format(failed)
                )
            self._generate_btn.setEnabled(bool(self._batch_list and self._plugins))
            self._refresh_header()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Panel events
    # ------------------------------------------------------------------

    def _flush_pending_queue_nav(self):
        """Apply deferred queue jump before preview so FBX matches selection."""
        if self._pending_nav_pos >= 0:
            self._do_deferred_nav()

    def _on_panel_clicked(self, plugin_id):
        """Single click: load FBX preview into Maya main viewport (cyan, non-selectable)."""
        if self._block_preview_click or self._confirm_busy or self._queue_finished:
            try:
                # Unhighlight only — do not clear Maya selection (finish may
                # have selected the final *_new mesh).
                self._lod_view.clear_panel_highlight()
            except Exception:
                pass
            return
        self._flush_pending_queue_nav()
        if self._preview_mgr is None:
            cmds.warning(u"[GeoPicker] PreviewManager not initialized")
            return

        fbx_path    = self._fbx_for_current(plugin_id)
        source_node = self._source_node_for_current()

        if fbx_path is None:
            cmds.warning(u"[GeoPicker] No result for this plugin yet")
            return

        if source_node is None:
            cmds.warning(u"[GeoPicker] Source node not found")
            return

        # Suppress watcher during reference load; preview manager selects
        # |_GeoPicker_Preview when done so wireframe is visible in the viewport.
        self._suppress_watcher = True
        try:
            self._preview_mgr.preview(fbx_path, source_node)
        except Exception as e:
            import traceback
            cmds.warning(u"[GeoPicker] Preview error: {0}".format(e))
            cmds.warning(traceback.format_exc())
        finally:
            self._suppress_watcher = False

    def _queue_length(self):
        if self._gen_batch:
            return len(self._gen_batch)
        if self._batch_list:
            return len(self._batch_list)
        return 0

    def _queue_position(self):
        if self._gen_batch:
            return self._gen_batch_pos
        return self._current_idx

    def _is_last_queue_item(self):
        n = self._queue_length()
        if n <= 0:
            return True
        return self._queue_position() >= n - 1

    def _on_panel_confirmed(self, plugin_id):
        """Double click: replace original mesh with chosen LOD, advance queue."""
        if self._confirm_busy or self._queue_finished:
            return
        if self._replace_mgr is None:
            cmds.warning(u"[GeoPicker] ReplaceManager not initialized")
            return

        fbx_path    = self._fbx_for_current(plugin_id)
        source_node = self._source_node_for_current()

        if fbx_path is None:
            cmds.warning(u"[GeoPicker] No result for this plugin yet")
            return
        if source_node is None:
            cmds.warning(u"[GeoPicker] Source node not found")
            return

        short = source_node.split("|")[-1]
        # Only skip replace when THIS session already replaced that node.
        # Do NOT key off the "_new" name alone — artists' originals may
        # already end with "_new", and those must still go through replace().
        already_replaced = (
            source_node in self._replaced_nodes
            or any(
                source_node == n or source_node.endswith("|" + n.split("|")[-1])
                for n in self._replaced_nodes
            )
        )
        if already_replaced:
            self._last_replace_node = source_node
            self._block_preview_click = True
            self._suppress_watcher = True
            try:
                if self._preview_mgr is not None:
                    self._preview_mgr.destroy()
                if self._is_last_queue_item():
                    self._finish_batch_queue()
                else:
                    self._advance_queue()
            finally:
                self._block_preview_click = False
                if not self._suppress_by_deferred:
                    self._suppress_watcher = False
            return

        self._confirm_busy = True
        self._block_preview_click = True
        self._suppress_watcher = True
        is_last = self._is_last_queue_item()
        hold_busy_for_deferred = False
        try:
            try:
                new_node = self._replace_mgr.replace(fbx_path, source_node)
            except Exception as e:
                cmds.warning(u"[GeoPicker] Replace error: {0}".format(e))
                return

            if not new_node:
                return

            self._last_replace_node = new_node
            if self._preview_mgr is not None:
                self._preview_mgr.destroy()

            # Keep the replaced mesh selected so the viewport shows wireframe
            # (preview cyan is gone; without selection it looks like "no change").
            try:
                if cmds.objExists(new_node):
                    from geopicker import ReplaceManager
                    ReplaceManager._ensure_node_visible(new_node)
                    cmds.select(new_node, replace=True, noExpand=True)
            except Exception:
                pass

            face_info = u""
            try:
                shapes = cmds.listRelatives(
                    new_node, shapes=True, type="mesh", fullPath=True
                ) or []
                fc = 0
                for s in shapes:
                    fc += int(cmds.polyEvaluate(s, face=True) or 0)
                if fc:
                    face_info = u" ({0} faces)".format(fc)
            except Exception:
                pass


            self._replaced_nodes.add(new_node)

            if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
                self._gen_batch[self._gen_batch_pos]["long_name"]  = new_node
                self._gen_batch[self._gen_batch_pos]["short_name"] = new_node.split("|")[-1]
            if self._lod_manager:
                for entry in self._lod_manager.batch:
                    if entry.get("source_node") == source_node:
                        entry["source_node"] = new_node
                        break

            if is_last:
                # Lock immediately so stray dblclick/click cannot re-enter before
                # deferred finish runs.
                self._queue_finished = True
                hold_busy_for_deferred = True

                def _deferred_last_finish():
                    try:
                        self._finish_batch_queue()
                    finally:
                        self._confirm_busy = False
                        self._block_preview_click = False
                        self._deferred_restore_and_release()

                self._suppress_by_deferred = True
                cmds.evalDeferred(_deferred_last_finish, lowestPriority=True)
            else:
                self._advance_queue()
                self._block_preview_click = False
                # Advance refreshes panels; re-select replaced mesh for wireframe.
                try:
                    if new_node and cmds.objExists(new_node):
                        cmds.select(new_node, replace=True, noExpand=True)
                except Exception:
                    pass

        finally:
            if not hold_busy_for_deferred:
                self._confirm_busy = False
            if self._suppress_watcher and not self._suppress_by_deferred:
                self._suppress_watcher = False
            if not self._suppress_by_deferred:
                self._block_preview_click = False

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _fbx_for_current(self, plugin_id):
        """
        Return the FBX path for the given plugin_id and current queue item,
        or None if no result is available yet.

        Uses _gen_batch[_gen_batch_pos] as the authoritative current item so
        that the FBX lookup is never confused by the watcher rebuilding
        _batch_list in a different order after each replacement.
        When no active generation queue, falls back to the disk cache.
        """
        node = self._source_node_for_current()
        if node is None:
            return None
        if self._lod_manager is None or not self._gen_batch:
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        if self._gen_batch_pos >= len(self._gen_batch):
            return None
        target = self._gen_batch[self._gen_batch_pos]["long_name"]
        entry = None
        batch = self._lod_manager.batch
        if self._gen_batch_pos < len(batch):
            entry = batch[self._gen_batch_pos]
            if entry.get("source_node") != target:
                entry = None
        if entry is None:
            for e in batch:
                if e.get("source_node") == target:
                    entry = e
                    break
        if entry is None:
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        task = entry["tasks"].get(plugin_id)
        if task is None or task.status != "done":
            return self._cache_mgr.resolve_fbx(node, plugin_id)
        if task.fbx_path and os.path.isfile(task.fbx_path):
            return task.fbx_path
        return self._cache_mgr.resolve_fbx(node, plugin_id)

    def _source_node_for_current(self):
        """Return the long_name of the current queue item's source node."""
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            return self._gen_batch[self._gen_batch_pos].get("long_name")
        # Fallback to watcher's batch_list when no active generation queue
        if self._batch_list and 0 <= self._current_idx < len(self._batch_list):
            return self._batch_list[self._current_idx].get("long_name")
        return None

    def _do_deferred_nav(self):
        """Deferred: navigate to the pending queue position.

        Called via evalDeferred from _on_selection_changed so that the
        navigation (which temporarily imports FBX via load_fbx_mesh) happens
        after the current watcher callback finishes — avoiding re-entrant
        Maya selection changes.
        """
        pos = self._pending_nav_pos
        self._pending_nav_pos = -1
        if pos < 0 or not self._gen_batch or pos >= len(self._gen_batch):
            return
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            self._gen_batch_pos = pos
            self._show_current_results()
            self._refresh_header()
        except RuntimeError:
            pass
        finally:
            self._suppress_watcher = False

    def _deferred_restore_and_release(self):
        """Low-priority deferred callback: release suppress after queue advance."""
        self._suppress_by_deferred = False
        self._suppress_watcher = False

    def _advance_queue(self):
        """Move to the next queue item, or signal completion when finished."""
        if self._gen_batch:
            next_pos = self._gen_batch_pos + 1
            if next_pos < len(self._gen_batch):
                self._suppress_watcher = True
                try:
                    # Unhighlight cards only — do not clear Maya selection.
                    # After replace we want the new *_new mesh to stay selected
                    # so the viewport keeps showing wireframe.
                    self._lod_view.clear_panel_highlight()
                    self._gen_batch_pos = next_pos
                    self._refresh_header()
                    self._show_current_results()
                finally:
                    self._suppress_by_deferred = True
                    cmds.evalDeferred(
                        self._deferred_restore_and_release,
                        lowestPriority=True,
                    )
                return
        elif self._batch_list:
            next_idx = self._current_idx + 1
            if next_idx < len(self._batch_list):
                self._suppress_watcher = True
                try:
                    # Unhighlight cards only — keep Maya selection for feedback.
                    self._lod_view.clear_panel_highlight()
                    self._current_idx = next_idx
                    self._refresh_header()
                    self._show_from_cache()
                finally:
                    self._suppress_by_deferred = True
                    cmds.evalDeferred(
                        self._deferred_restore_and_release,
                        lowestPriority=True,
                    )
                return

        if not self._confirm_busy:
            self._finish_batch_queue()
            self._suppress_by_deferred = True
            cmds.evalDeferred(
                self._deferred_restore_and_release, lowestPriority=True
            )

    def _show_from_cache(self):
        """Display cached LOD results for the current batch_list item.

        Preserves the panel highlight across redraws (clear_selection=False)
        so a watcher-triggered cache redraw never silently deselects the
        panel the user just clicked.
        """
        if not self._batch_list or not self._plugins:
            self._lod_view.reset_all(clear_selection=False)
            return
        idx = min(self._current_idx, len(self._batch_list) - 1)
        item = self._batch_list[idx]
        node = item["long_name"]
        self._lod_view.reset_all(clear_selection=False)
        for p in self._plugins:
            pid = p["meta"]["id"]
            fbx_path = self._cache_mgr.get(node, pid)
            panel = self._lod_view.get_panel(pid)
            if panel is None:
                continue
            if fbx_path:
                panel.set_status("done")
                panel.load_fbx(fbx_path)

    def _on_cleanup(self):
        """
        Full cleanup:
          - unload preview slot
          - delete |_GeoPicker_Originals (and children)
          - clear FBX disk cache + plugin temp files in work_dir
          - reset panels / queue UI state
        Does not delete permanent *_new replacement meshes.
        """
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            # Preview reference / DAG
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.destroy(restore_source=True)
                except Exception:
                    pass

            # Hidden originals group from replace
            for name in ("|_GeoPicker_Originals", "_GeoPicker_Originals"):
                if not cmds.objExists(name):
                    continue
                try:
                    cmds.delete(name)
                except Exception as e:
                    cmds.warning(
                        u"[GeoPicker] Failed to clean Originals: {0}".format(e)
                    )

            # Disk cache index + cached FBX paths
            try:
                self._cache_mgr.clear()
            except Exception:
                pass

            # Per-plugin cleanup hooks (polyreduce / houdini temps)
            for p in self._plugins:
                module = p.get("module")
                if module and hasattr(module, "cleanup"):
                    try:
                        module.cleanup(self._work_dir)
                    except Exception:
                        pass

            # Sweep entire work_dir (FBX, OBJ, MTL, py, json, …)
            try:
                if os.path.isdir(self._work_dir):
                    for fname in os.listdir(self._work_dir):
                        fpath = os.path.join(self._work_dir, fname)
                        if not os.path.isfile(fpath):
                            continue
                        try:
                            os.remove(fpath)
                        except Exception:
                            pass
            except Exception:
                pass

            # Reset queue / UI so we don't point at deleted cache
            self._gen_batch = []
            self._gen_batch_pos = 0
            self._queue_finished = False
            self._last_replace_node = None
            self._replaced_nodes = set()
            self._gen_cancelled = True
            self._gen_task_queue = []
            self._lod_view.reset_all()
            try:
                self._progress_strip.clear()
            except Exception:
                pass
        finally:
            self._suppress_watcher = _prev

