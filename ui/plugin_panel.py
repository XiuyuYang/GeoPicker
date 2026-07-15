# -*- coding: utf-8 -*-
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

from core.lod_manager import QUEUED, RUNNING, DONE, FAILED

# ---- colour palette ----
# We layer subtle alpha tints over Maya's own panel colour rather than
# painting an opaque dark background, so the tool blends with native UI.
_BG          = "rgba(0,0,0,40)"          # inner card body
_BG_SOFT     = "rgba(59,138,255,28)"     # selected card body
_VIEWER_BG_OPAQUE = QtGui.QColor(58, 58, 58)        # MeshViewer fallback
_VIEWER_BG_HOT    = QtGui.QColor(46, 70, 110)       # MeshViewer when selected
_BORDER      = "rgba(255,255,255,30)"
_BORDER_HOT  = "#3b8aff"
_FG_MAIN     = "#dcdcdc"
_FG_DIM      = "#9aa0a8"
_FG_FAINT    = "#6b7079"
_FG_OK       = "#7bcf99"
_FG_WARN     = "#e0a262"
_FG_ERR      = "#e06b6b"
_ACCENT      = "#3b8aff"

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
        (positions, normals, face_polys, None)

        positions  : array('f') -- flat [x0,y0,z0, x1,y1,z1, ...]
        normals    : array('f') -- flat [nx0,ny0,nz0, ...]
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
        all_nrm   = []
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

                # Per-vertex averaged normals (world space)
                for vi in range(fn.numVertices):
                    try:
                        n = fn.getVertexNormal(vi, True, _om.MSpace.kWorld)
                        all_nrm.extend([n.x, n.y, n.z])
                    except Exception:
                        all_nrm.extend([0.0, 1.0, 0.0])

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
        normals   = array.array('f', all_nrm)

        return positions, normals, all_faces, None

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
        self._normals    = None   # array('f') flat nx,ny,nz per vertex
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
        self._placeholder = u"等待生成"

        # Mouse drag
        self._last_pos = None
        self._press_pos = None
        self._did_drag = False

        self.setFocusPolicy(QtCore.Qt.StrongFocus)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load_mesh(self, positions, normals, face_polys, edge_idx):
        """
        Store mesh arrays and refresh view.
        face_polys : list of tuples of int (tri / quad / N-gon vertex indices).
        edge_idx   : accepted for API compatibility, not used.
        """
        self._positions  = positions
        self._normals    = normals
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
        painter.fillRect(0, 0, w, h, _VIEWER_BG_OPAQUE)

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
    QUEUED:  u"队列等待",
    RUNNING: u"处理中",
    DONE:    u"双击应用",
    FAILED:  u"失败",
}


def _fmt_count(n):
    """Format integer with thousands separator, Python 2/3 compatible."""
    try:
        return u"{0:,}".format(int(n))
    except Exception:
        return unicode(n) if str is bytes else str(n)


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

        # Internal pulse timer that drives the indeterminate "处理中" bar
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
        QUEUED:  u"等待生成",
        RUNNING: u"处理中",
        DONE:    u"无网格数据",
        FAILED:  u"生成失败",
    }

    def set_status(self, status):
        import time as _time
        self._status = status
        # Badge shown whenever this panel is the active preview, regardless
        # of status — RUNNING + selected is a legitimate state when the user
        # selects the panel mid-generation.
        self._badge.setVisible(self._selected)
        self._viewer.set_placeholder(self._PLACEHOLDERS.get(status, u"等待生成"))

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
        pos, nrm, faces, _ = load_fbx_mesh(fbx_path)
        if pos is None:
            self._err_label.setText(u"FBX 加载失败: {0}".format(fbx_path))
            self._err_label.setVisible(True)
            self._face_count = 0
        else:
            self._err_label.setVisible(False)
            self._viewer.load_mesh(pos, nrm, faces, None)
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
                hint = u"双击应用 · {0:.1f}s".format(self._gen_seconds)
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
