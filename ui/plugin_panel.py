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
_BG         = "#2b2b2b"
_BG_PANEL   = "#333333"
_SEP        = "#444444"
_FG_MAIN    = "#dddddd"
_FG_DIM     = "#888888"
_FG_OK      = "#80c080"
_FG_WARN    = "#e09050"
_FG_ERR     = "#e06060"
_ACCENT     = "#4a90d9"

PANEL_HEIGHT = 200
PANEL_MIN_W  = 200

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
        self.setMinimumSize(PANEL_MIN_W, PANEL_HEIGHT)
        self.setFixedHeight(PANEL_HEIGHT)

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

        # Background
        painter.fillRect(0, 0, w, h, QtGui.QColor(43, 43, 43))

        if self._face_count == 0 or self._positions is None:
            painter.setPen(QtGui.QColor(100, 100, 100))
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
        wire_pen = QtGui.QPen(QtGui.QColor(50, 50, 55))
        wire_pen.setWidth(0)
        no_pen   = QtCore.Qt.NoPen
        no_brush = QtCore.Qt.NoBrush

        for avg_vz, verts, intensity in faces:
            ir = int(140 * intensity)
            ig = int(140 * intensity)
            ib = int(148 * intensity)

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

        # ---- Stats overlay (face / vertex count, bottom-left corner) ----
        if self._face_count > 0:
            n_v   = len(self._positions) // 3 if self._positions else 0
            stats = u"{0}f  {1}v".format(self._face_count, n_v)
            font  = QtGui.QFont("Courier", 7)
            painter.setFont(font)
            # Draw text with a subtle drop-shadow for legibility on any background,
            # without an opaque rectangle that obscures the geometry.
            painter.setPen(QtGui.QColor(0, 0, 0, 160))
            painter.drawText(7, h - 3, stats)
            painter.setPen(QtGui.QColor(200, 200, 200))
            painter.drawText(6, h - 4, stats)

        painter.end()

    # ------------------------------------------------------------------
    # Mouse: orbit + zoom
    # ------------------------------------------------------------------

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._last_pos = event.pos()
        event.accept()

    def mouseMoveEvent(self, event):
        if self._last_pos is None:
            event.ignore()
            return
        dx = event.x() - self._last_pos.x()
        dy = event.y() - self._last_pos.y()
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
# Status badge widget
# ======================================================================

_STATUS_STYLES = {
    QUEUED:  (u"排队中", "#555555", "#aaaaaa"),
    RUNNING: (u"生成中", "#4a5a1e", "#c8d870"),
    DONE:    (u"完成",   "#1e4a1e", "#80c080"),
    FAILED:  (u"失败",   "#5a1e1e", "#e06060"),
}


class _Badge(QtWidgets.QLabel):
    def set_status(self, status):
        text, bg, fg = _STATUS_STYLES.get(status, ("?", "#333", "#ccc"))
        self.setText(text)
        self.setStyleSheet(
            "background: {bg}; color: {fg}; border-radius: 3px;"
            " padding: 1px 7px; font-size: 10px;".format(bg=bg, fg=fg)
        )


# ======================================================================
# Plugin Panel (outer container)
# ======================================================================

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
        self._plugin_id   = plugin_id
        self._plugin_name = plugin_name
        self._selected    = False

        self.setMinimumWidth(PANEL_MIN_W)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Preferred,
            QtWidgets.QSizePolicy.Fixed,
        )
        self._build_ui(plugin_name, plugin_version)
        self._viewer.installEventFilter(self)
        self._apply_border(False)

    # ------------------------------------------------------------------

    def _build_ui(self, name, version):
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ---- Title bar ----
        title_bar = QtWidgets.QWidget()
        title_bar.setFixedHeight(24)
        title_bar.setStyleSheet(
            "background: {0}; border-radius: 4px 4px 0 0;".format(_BG_PANEL)
        )
        tb_layout = QtWidgets.QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(8, 2, 8, 2)
        tb_layout.setSpacing(6)

        name_lbl = QtWidgets.QLabel(name)
        name_lbl.setStyleSheet(
            "color: {0}; font-size: 11px;".format(_FG_MAIN)
        )
        tb_layout.addWidget(name_lbl)

        if version:
            ver_lbl = QtWidgets.QLabel("v{0}".format(version))
            ver_lbl.setStyleSheet(
                "color: {0}; font-size: 10px;".format(_FG_DIM)
            )
            tb_layout.addWidget(ver_lbl)

        tb_layout.addStretch()

        self._badge = _Badge()
        self._badge.set_status(QUEUED)
        tb_layout.addWidget(self._badge)

        root.addWidget(title_bar)

        # ---- 3-D viewer ----
        self._viewer = MeshViewer(self)
        root.addWidget(self._viewer)

        # ---- Error label (hidden by default) ----
        self._err_label = QtWidgets.QLabel("")
        self._err_label.setWordWrap(True)
        self._err_label.setVisible(False)
        self._err_label.setStyleSheet(
            "color: {0}; font-size: 10px; padding: 4px;".format(_FG_ERR)
        )
        root.addWidget(self._err_label)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    _PLACEHOLDERS = {
        QUEUED:  u"等待生成",
        RUNNING: u"生成中…",
        DONE:    u"无网格数据",
        FAILED:  u"生成失败",
    }

    def set_status(self, status):
        self._badge.set_status(status)
        placeholder = self._PLACEHOLDERS.get(status, u"等待生成")
        self._viewer.set_placeholder(placeholder)

    def load_fbx(self, fbx_path):
        """Load an FBX file into the 3-D viewer."""
        pos, nrm, faces, _ = load_fbx_mesh(fbx_path)
        if pos is None:
            self._err_label.setText(u"FBX 加载失败: {0}".format(fbx_path))
            self._err_label.setVisible(True)
        else:
            self._err_label.setVisible(False)
            self._viewer.load_mesh(pos, nrm, faces, None)

    def set_error(self, msg):
        self._badge.set_status(FAILED)
        self._err_label.setText(msg)
        self._err_label.setVisible(True)
        self._viewer.clear_mesh()

    def set_selected(self, selected):
        self._selected = selected
        self._apply_border(selected)

    def reset(self):
        """Reset panel to empty queued state."""
        self._viewer.clear_mesh()
        self._err_label.setVisible(False)

    # ------------------------------------------------------------------
    # Mouse: single-click anywhere -> clicked
    #        double-click anywhere -> confirmed
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Event filter: forward clicks/double-clicks on MeshViewer to panel
    # signals while letting the viewer still handle orbit/zoom.
    # ------------------------------------------------------------------

    def eventFilter(self, obj, event):
        if obj is self._viewer:
            et = event.type()
            if et == QtCore.QEvent.MouseButtonRelease:
                self.clicked.emit(self._plugin_id)
            elif et == QtCore.QEvent.MouseButtonDblClick:
                self.confirmed.emit(self._plugin_id)
        return super(PluginPanel, self).eventFilter(obj, event)

    def mouseDoubleClickEvent(self, event):
        self.confirmed.emit(self._plugin_id)
        super(PluginPanel, self).mouseDoubleClickEvent(event)

    # ------------------------------------------------------------------

    def _apply_border(self, selected):
        color = _ACCENT if selected else _SEP
        self.setStyleSheet(
            "PluginPanel {{ border: 2px solid {c}; border-radius: 5px;"
            " background: {bg}; }}".format(c=color, bg=_BG)
        )

    def sizeHint(self):
        # Use PANEL_MIN_W as the reliable width; actual viewer width
        # may not be initialized until first paint.
        return QtCore.QSize(PANEL_MIN_W, PANEL_HEIGHT)
