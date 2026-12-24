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

CHIP_PENDING = "#2affffff"
CHIP_QUEUED = "#d6a24a"
CHIP_CURRENT = ACCENT
CHIP_DONE = "#5fa372"
CHIP_KEPT = "#7c93aa"
CHIP_FAILED = "#c45656"

VIEWER_BG = "#2a2d33"
BORDER = "rgba(255,255,255,18)"
BORDER_HOT = ACCENT


def fmt_count(n):
    """Format integer with thousands separator (Py2/Py3 compatible)."""
    try:
        return u"{0:,}".format(int(n))
    except Exception:
        return u"{0}".format(n)


def clear_maya_selection_no_undo():
    """Clear Maya selection without polluting the undo stack."""
    try:
        import maya.cmds as cmds
    except Exception:
        return
    prev = None
    try:
        prev = bool(cmds.undoInfo(query=True, stateWithoutFlush=True))
    except Exception:
        prev = None
    try:
        if prev is not None:
            cmds.undoInfo(stateWithoutFlush=False)
        cmds.select(clear=True)
    except Exception:
        pass
    finally:
        if prev is not None:
            try:
                cmds.undoInfo(stateWithoutFlush=prev)
            except Exception:
                pass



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
_CHIP_QUEUED = CHIP_QUEUED
_CHIP_DONE = CHIP_DONE
_CHIP_KEPT = CHIP_KEPT
_CHIP_FAILED = CHIP_FAILED
_CHIP_PENDING = CHIP_PENDING
_fmt_count = fmt_count

# status constants from lod_manager (same process via geopicker)
from geopicker import (
    QUEUED, RUNNING, DONE, FAILED, CacheManager, default_work_dir,
)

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
        self.setContentsMargins(2, 2, 2, 2)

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
            size = size.expandedTo(
                QtCore.QSize(self._min_width(item), item.sizeHint().height())
            )
        m = self.contentsMargins()
        size += QtCore.QSize(m.left() + m.right(), m.top() + m.bottom())
        return size

    # ------------------------------------------------------------------
    # Layout logic
    # ------------------------------------------------------------------

    @staticmethod
    def _min_width(item):
        widget = item.widget()
        if widget is not None:
            return max(widget.minimumSize().width(), item.sizeHint().width())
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

PANEL_HEIGHT = 208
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

_FBX_MESH_CACHE = {}


def _clear_fbx_mesh_cache():
    _FBX_MESH_CACHE.clear()


def _suspend_preview_references():
    """Unload loaded GeoPicker preview refs so FBX imports don't collide on root name."""
    import maya.cmds as _cmds
    suspended = []
    try:
        from geopicker import PreviewManager
        pm = PreviewManager()
        for ref_node in pm._collect_preview_reference_nodes():
            if not ref_node or not _cmds.objExists(ref_node):
                continue
            try:
                if not _cmds.referenceQuery(ref_node, isLoaded=True):
                    continue
            except Exception:
                continue
            vis_states = []
            try:
                nodes = _cmds.referenceQuery(
                    ref_node, nodes=True, dagPath=True
                ) or []
            except Exception:
                nodes = []
            for node in nodes:
                if not node or not _cmds.objExists(node):
                    continue
                try:
                    if _cmds.nodeType(node) != "transform":
                        continue
                    attr = node + ".visibility"
                    vis_states.append((node, bool(_cmds.getAttr(attr))))
                except Exception:
                    continue
            try:
                _cmds.file(unloadReference=ref_node)
                suspended.append((ref_node, vis_states))
            except Exception:
                pass
    except Exception:
        pass
    return suspended


def _resume_preview_references(suspended):
    import maya.cmds as _cmds
    for entry in suspended or []:
        ref_node, vis_states = entry
        if not ref_node or not _cmds.objExists(ref_node):
            continue
        try:
            loaded = _cmds.referenceQuery(ref_node, isLoaded=True)
        except Exception:
            loaded = False
        if not loaded:
            try:
                _cmds.file(loadReference=ref_node, ignoreVersion=True, prompt=False)
            except Exception:
                try:
                    _cmds.file(loadReference=ref_node)
                except Exception:
                    continue
        for node, visible in vis_states:
            if not _cmds.objExists(node):
                continue
            try:
                attr = node + ".visibility"
                if bool(_cmds.getAttr(attr)) != visible:
                    _cmds.setAttr(attr, visible)
            except Exception:
                pass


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

    try:
        cache_key = os.path.normcase(os.path.realpath(os.path.abspath(fbx_path)))
    except Exception:
        cache_key = os.path.normcase(os.path.abspath(fbx_path))
    file_sig = None
    try:
        st = os.stat(fbx_path)
        file_sig = (getattr(st, "st_mtime_ns", st.st_mtime), st.st_size)
    except Exception:
        file_sig = None
    cached = _FBX_MESH_CACHE.get(cache_key)
    if cached and file_sig and cached[0] == file_sig:
        return cached[1], None, cached[2], None

    # Prefer the lightweight sidecar written by generation workers: reading
    # it never touches the Maya scene, so panel refreshes keep the undo queue.
    if file_sig:
        try:
            from geopicker import read_fbx_mesh_cache
            disk_cached = read_fbx_mesh_cache(fbx_path)
        except Exception:
            disk_cached = None
        if disk_cached and disk_cached[0] is not None and disk_cached[1]:
            positions, all_faces = disk_cached
            _FBX_MESH_CACHE[cache_key] = (file_sig, positions, all_faces)
            return positions, None, all_faces, None

    new_nodes = []
    ns = ""
    suspended_refs = []
    # Snapshot the user's current selection so we can restore it after the
    # FBX import side-effects.  cmds.file(i=True) silently selects the imported
    # nodes which would otherwise hijack the user's Maya selection.
    saved_sel = _cmds.ls(selection=True, long=True) or []
    try:
        # A loaded GeoPicker preview reference occupies |_GeoPicker_Preview.
        # Maya's FBX importer then silently creates nothing for an FBX whose
        # root has the same name, so unload preview refs for the import and
        # reload them before restoring the selection.
        suspended_refs = _suspend_preview_references()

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
        if file_sig:
            _FBX_MESH_CACHE[cache_key] = (file_sig, positions, all_faces)
            try:
                from geopicker import write_fbx_mesh_cache
                write_fbx_mesh_cache(fbx_path, positions, all_faces)
            except Exception:
                pass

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

        if suspended_refs:
            _resume_preview_references(suspended_refs)

        # ---- Restore user selection ----
        # cmds.file(i=True) and cmds.delete() both touch Maya's active
        # selection.  Restore exactly what the user had before this call.
        try:
            existing = [n for n in saved_sel if _cmds.objExists(n)]
            current = _cmds.ls(selection=True, long=True) or []
            if existing:
                if current != existing:
                    _cmds.select(existing, replace=True, noExpand=True)
            elif current:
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
        # Viewer fills the area between title and progress bar (caller
        # controls exact height); we just enforce a sane minimum.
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
            intensity = 0.42 + 0.58 * max(d_fwd, d_bck)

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

        # Neutral clay grey reads clearly against the dark viewer background.
        for avg_vz, verts, intensity in faces:
            v = max(0, min(255, int(210 * intensity)))
            ir = v
            ig = v
            ib = v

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

        # The face count is rendered in the panel title bar rather than as
        # an overlay, so the viewer stays clean.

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
    """A 3px horizontal progress strip at the bottom of the panel."""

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
    retry_requested = QtCore.Signal(str)

    def __init__(self, plugin_id, plugin_name, plugin_version="", parent=None,
                 plugin_description=""):
        super(PluginPanel, self).__init__(parent)
        self._plugin_id     = plugin_id
        self._plugin_name   = plugin_name
        self._plugin_description = plugin_description
        self._selected      = False
        self._status        = QUEUED
        self._face_count    = 0       # cached for title bar display

        self.setMinimumWidth(PANEL_MIN_W)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Preferred,
            QtWidgets.QSizePolicy.Fixed,
        )
        self.setFixedHeight(PANEL_HEIGHT)
        self._build_ui(plugin_name, plugin_version)
        if plugin_description:
            self.setToolTip(plugin_description)
            self._name_lbl.setToolTip(plugin_description)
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

        self._retry_btn = QtWidgets.QPushButton(u"Retry")
        self._retry_btn.setFixedHeight(16)
        self._retry_btn.setFixedWidth(40)
        self._retry_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._retry_btn.setToolTip(u"Regenerate this plugin result")
        self._retry_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{a}; color:white; border:none; border-radius:3px;"
            "  font-size:9px; padding:0;"
            "}}"
            "QPushButton:hover {{ background:{ah}; }}".format(
                a=_ACCENT, ah=_ACCENT_HOVER
            )
        )
        self._retry_btn.clicked.connect(self._on_retry_clicked)
        self._retry_btn.hide()
        tb_layout.addWidget(self._retry_btn)

        self._face_lbl = QtWidgets.QLabel("")
        self._face_lbl.setAlignment(
            QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter
        )
        self._face_lbl.setStyleSheet(
            "color: {0}; font-size: 11px; font-weight: 600;".format(_FG_MAIN)
        )
        tb_layout.addWidget(self._face_lbl)

        root.addWidget(title_bar)

        # ---- 3-D viewer ----
        self._viewer = MeshViewer(self)
        root.addWidget(self._viewer, 1)

        # ---- Error label (shown when a task fails) ----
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
        self._status = status
        # Badge shown whenever this panel is the active preview, regardless
        # of status — RUNNING + selected is a legitimate state when the user
        # selects the panel mid-generation.
        self._badge.setVisible(self._selected)
        self._viewer.set_placeholder(self._PLACEHOLDERS.get(status, u"Waiting"))
        if hasattr(self, "_retry_btn"):
            self._retry_btn.setVisible(status == FAILED)

        if status == RUNNING:
            self._pulse_value = 0
            self._progress.setVisible(True)
            self._pulse_timer.start()
        else:
            self._pulse_timer.stop()
            self._progress.setVisible(False)

        self._refresh_face_label()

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
        self._refresh_face_label()

    def set_error(self, msg):
        self._status = FAILED
        self._pulse_timer.stop()
        self._progress.setVisible(False)
        self._retry_btn.setVisible(True)
        self._err_label.setText(msg)
        self._err_label.setVisible(True)
        self._viewer.clear_mesh()
        self._face_count = 0
        self._refresh_face_label()

    def _on_retry_clicked(self):
        self.retry_requested.emit(self._plugin_id)

    def set_selected(self, selected):
        self._selected = selected
        self._badge.setVisible(selected)
        self._apply_border(selected)

    def reset(self):
        """Reset panel to empty queued state."""
        self._viewer.clear_mesh()
        self._err_label.setVisible(False)
        self._retry_btn.setVisible(False)
        self._face_count = 0
        self._pulse_timer.stop()
        self._progress.setVisible(False)
        self._status = QUEUED
        self._refresh_face_label()

    # ------------------------------------------------------------------
    # Title bar rendering
    # ------------------------------------------------------------------

    def _refresh_face_label(self):
        if self._status == DONE and self._face_count > 0:
            self._face_lbl.setText(
                u"{0} △".format(_fmt_count(self._face_count))
            )
        else:
            self._face_lbl.setText(u"")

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
        # Title-bar dblclick sets skip; clear it on any panel release so the
        # next viewer click is not swallowed.
        if self._skip_click_after_dbl:
            self._skip_click_after_dbl = False
        super(PluginPanel, self).mouseReleaseEvent(event)

    def reset_click_guard(self):
        self._skip_click_after_dbl = False

    def mouseDoubleClickEvent(self, event):
        # Footer / title bar double-click (viewer uses eventFilter above).
        if event.button() == QtCore.Qt.LeftButton:
            self._skip_click_after_dbl = True
            self.confirmed.emit(self._plugin_id)
        super(PluginPanel, self).mouseDoubleClickEvent(event)

    # ------------------------------------------------------------------

    def _apply_border(self, selected):
        # Keep the border width identical in both states so selection never
        # changes the panel's content rect or triggers reflow.
        border = _BORDER_HOT if selected else _BORDER
        bg = _BG_SOFT if selected else _BG
        self.setStyleSheet(
            "PluginPanel {{ border: 1px solid {c}; border-radius: 6px;"
            " background: {bg}; }}".format(c=border, bg=bg)
        )

    def sizeHint(self):
        return QtCore.QSize(PANEL_MIN_W, PANEL_HEIGHT)

    def minimumSizeHint(self):
        return QtCore.QSize(PANEL_MIN_W, PANEL_HEIGHT)


class _ActionArea(QtWidgets.QWidget):
    """One half of the final panel: a quiet icon + label click target."""

    clicked = QtCore.Signal(str)
    confirmed = QtCore.Signal(str)

    def __init__(self, action, label, hint, parent=None):
        super(_ActionArea, self).__init__(parent)
        self._action = action
        self._label = label
        self._hint = hint
        self._hover = False
        self._selected = False
        self._skip_click_after_dbl = False
        self.setMouseTracking(True)
        self.setCursor(QtCore.Qt.PointingHandCursor)

    def set_selected(self, selected):
        selected = bool(selected)
        if self._selected != selected:
            self._selected = selected
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super(_ActionArea, self).enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super(_ActionArea, self).leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            if self._skip_click_after_dbl:
                self._skip_click_after_dbl = False
            else:
                self.clicked.emit(self._action)
            event.accept()
            return
        super(_ActionArea, self).mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            self._skip_click_after_dbl = True
            self.confirmed.emit(self._action)
            event.accept()
            return
        super(_ActionArea, self).mouseDoubleClickEvent(event)

    def reset_click_guard(self):
        self._skip_click_after_dbl = False

    def _icon_color(self):
        active = self._hover or self._selected
        if self._action == "delete":
            if active:
                return QtGui.QColor(196, 118, 118, 175)
            return QtGui.QColor(146, 154, 164, 82)
        if active:
            return QtGui.QColor(123, 207, 153, 195)
        return QtGui.QColor(146, 154, 164, 82)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        w = self.width()
        h = self.height()
        if w <= 0 or h <= 0:
            p.end()
            return

        rect = self.rect().adjusted(3, 3, -3, -3)
        active = self._hover or self._selected
        if self._selected:
            p.setPen(QtGui.QPen(QtGui.QColor(_ACCENT), 1.0))
            p.setBrush(QtGui.QColor(59, 138, 255, 26))
            p.drawRoundedRect(QtCore.QRectF(rect), 5.0, 5.0)
        elif self._hover:
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(255, 255, 255, 12))
            p.drawRoundedRect(QtCore.QRectF(rect), 5.0, 5.0)

        cx = w / 2.0
        cy = h * 0.39
        radius = max(14.0, min(w, h) * 0.20)
        colour = self._icon_color()
        pen = QtGui.QPen(colour)
        pen.setWidthF(max(3.0, radius * 0.17))
        pen.setCapStyle(QtCore.Qt.RoundCap)
        pen.setJoinStyle(QtCore.Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawEllipse(QtCore.QPointF(cx, cy), radius, radius)
        if self._action == "delete":
            off = radius * 0.66
            p.drawLine(
                QtCore.QPointF(cx - off, cy - off),
                QtCore.QPointF(cx + off, cy + off),
            )
        else:
            check = QtGui.QPolygonF([
                QtCore.QPointF(cx - radius * 0.42, cy + radius * 0.02),
                QtCore.QPointF(cx - radius * 0.10, cy + radius * 0.34),
                QtCore.QPointF(cx + radius * 0.46, cy - radius * 0.34),
            ])
            p.drawPolyline(check)

        label_font = QtGui.QFont(self.font())
        label_font.setPixelSize(11)
        label_font.setBold(self._selected)
        p.setFont(label_font)
        if self._selected or self._hover:
            p.setPen(QtGui.QColor(_FG_MAIN))
        else:
            p.setPen(QtGui.QColor(_FG_DIM))
        label_top = int(h * 0.63)
        p.drawText(
            QtCore.QRectF(0.0, float(label_top), float(w), 18.0),
            QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter,
            self._label,
        )

        hint_font = QtGui.QFont(self.font())
        hint_font.setPixelSize(9)
        p.setFont(hint_font)
        p.setPen(QtGui.QColor(_FG_FAINT))
        p.drawText(
            QtCore.QRectF(0.0, float(label_top + 17), float(w), 15.0),
            QtCore.Qt.AlignHCenter | QtCore.Qt.AlignVCenter,
            self._hint,
        )
        p.end()


class DeletePanel(QtWidgets.QFrame):
    """Same-size final panel offering Delete Model / Keep Model."""

    clicked = QtCore.Signal(str)
    confirmed = QtCore.Signal(str)

    def __init__(self, parent=None):
        super(DeletePanel, self).__init__(parent)
        self._selected = False
        self._action = None
        self.setMinimumWidth(PANEL_MIN_W)
        self.setSizePolicy(
            QtWidgets.QSizePolicy.Preferred,
            QtWidgets.QSizePolicy.Fixed,
        )
        self.setFixedHeight(PANEL_HEIGHT)
        self.setToolTip(
            u"Double-click Delete to remove the model, or Keep to skip "
            u"simplification"
        )

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(1, 1, 1, 1)
        root.setSpacing(0)

        title_bar = QtWidgets.QWidget()
        title_bar.setFixedHeight(28)
        title_bar.setStyleSheet("background: transparent;")
        tb_layout = QtWidgets.QHBoxLayout(title_bar)
        tb_layout.setContentsMargins(12, 4, 10, 2)
        tb_layout.setSpacing(6)

        self._title_lbl = QtWidgets.QLabel(u"Delete / Keep")
        self._title_lbl.setStyleSheet(
            "color: {0}; font-size: 11px;".format(_FG_FAINT)
        )
        self._title_lbl.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        tb_layout.addWidget(self._title_lbl)
        tb_layout.addStretch()
        root.addWidget(title_bar)

        body = QtWidgets.QHBoxLayout()
        body.setContentsMargins(2, 0, 2, 4)
        body.setSpacing(0)
        self._areas = {}
        specs = (
            ("delete", u"Delete", u"Remove model"),
            ("keep", u"Keep", u"Skip simplify"),
        )
        for idx, (action, label, hint) in enumerate(specs):
            if idx:
                sep = QtWidgets.QFrame()
                sep.setFrameShape(QtWidgets.QFrame.VLine)
                sep.setFrameShadow(QtWidgets.QFrame.Plain)
                sep.setFixedWidth(1)
                sep.setStyleSheet(
                    "color: {0}; background: {0};".format(_SEP)
                )
                body.addWidget(sep)
            area = _ActionArea(action, label, hint, self)
            area.clicked.connect(self._on_area_clicked)
            area.confirmed.connect(self._on_area_confirmed)
            body.addWidget(area, 1)
            self._areas[action] = area
        root.addLayout(body, 1)

        self._apply_border(False)

    def set_selected(self, selected):
        if selected:
            self.set_action_selected(self._action or "delete")
        else:
            self.set_action_selected(None)

    def set_action_selected(self, action):
        if action not in ("delete", "keep"):
            action = None
        self._action = action
        self._selected = action is not None
        for kind, area in self._areas.items():
            area.set_selected(kind == action)
        self._apply_border(self._selected)

    def selected_action(self):
        return self._action

    def _on_area_clicked(self, action):
        self.set_action_selected(action)
        self.clicked.emit(action)

    def _on_area_confirmed(self, action):
        self.confirmed.emit(action)

    def _apply_border(self, selected):
        border = _BORDER_HOT if selected else _BORDER
        bg = _BG_SOFT if selected else _BG
        self.setStyleSheet(
            "DeletePanel {{ border: 1px solid {c}; border-radius: 6px;"
            " background: {bg}; }}".format(c=border, bg=bg)
        )

    def sizeHint(self):
        return QtCore.QSize(PANEL_MIN_W, PANEL_HEIGHT)

    def minimumSizeHint(self):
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
    panel_retried   = QtCore.Signal(str)   # plugin_id
    delete_clicked   = QtCore.Signal()
    delete_confirmed = QtCore.Signal()
    keep_clicked     = QtCore.Signal()
    keep_confirmed   = QtCore.Signal()

    def __init__(self, parent=None):
        super(LodView, self).__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        # No background — defer to Maya's native palette.
        self.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self.viewport().setStyleSheet("background: transparent;")

        self._container = QtWidgets.QWidget()
        self._container.setStyleSheet("background: transparent;")
        self._flow = FlowLayout(h_spacing=6, v_spacing=6)
        self._container.setLayout(self._flow)
        self.setWidget(self._container)

        self._panels = {}   # plugin_id → PluginPanel
        self._delete_panel = None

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
        self._delete_panel = None

        for p in plugins:
            meta = p["meta"]
            pid  = meta["id"]
            panel = PluginPanel(
                plugin_id      = pid,
                plugin_name    = meta.get("name",    pid),
                plugin_version = meta.get("version", ""),
                parent         = self._container,
                plugin_description = meta.get("description", ""),
            )
            panel.clicked.connect(self._on_panel_clicked)
            panel.confirmed.connect(self.panel_confirmed)
            panel.retry_requested.connect(self.panel_retried)
            self._flow.addWidget(panel)
            self._panels[pid] = panel

        self._delete_panel = DeletePanel(self._container)
        self._delete_panel.clicked.connect(self._on_action_panel_clicked)
        self._delete_panel.confirmed.connect(self._on_action_panel_confirmed)
        self._flow.addWidget(self._delete_panel)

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
        if clear_selection and self._delete_panel is not None:
            self._delete_panel.set_action_selected(None)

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
        if self._delete_panel is not None:
            self._delete_panel.set_action_selected(None)

    def set_action_panel_selected(self, action):
        if self._delete_panel is not None:
            self._delete_panel.set_action_selected(action)

    def set_delete_panel_selected(self, selected, action="delete"):
        if self._delete_panel is not None:
            if selected:
                self._delete_panel.set_action_selected(action or "delete")
            else:
                self._delete_panel.set_action_selected(None)

    def clear_panel_highlight(self):
        """Unhighlight plugin cards without touching Maya selection."""
        for panel in self._panels.values():
            panel.set_selected(False)
        if self._delete_panel is not None:
            self._delete_panel.set_action_selected(None)

    def reset_click_guards(self):
        """Clear stale double-click skip flags when re-entering the LOD view."""
        for panel in self._panels.values():
            if hasattr(panel, "reset_click_guard"):
                panel.reset_click_guard()
        if self._delete_panel is not None:
            for area in getattr(self._delete_panel, "_areas", {}).values():
                if hasattr(area, "reset_click_guard"):
                    area.reset_click_guard()

    @staticmethod
    def _clear_maya_selection():
        """No plugin card selected — keep Maya selection empty."""
        try:
            clear_maya_selection_no_undo()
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

    def _on_action_panel_clicked(self, action):
        self.set_panel_selected(None)
        self.set_action_panel_selected(action)
        if action == "keep":
            self.keep_clicked.emit()
        else:
            self.delete_clicked.emit()

    def _on_action_panel_confirmed(self, action):
        if action == "keep":
            self.keep_confirmed.emit()
        else:
            self.delete_confirmed.emit()

    def _on_delete_panel_clicked(self):
        self._on_action_panel_clicked("delete")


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
        _dock_file = _dock_file.decode(
            sys.getfilesystemencoding() or "utf-8", "replace"
        )
    TOOL_ROOT = os.path.dirname(os.path.abspath(_dock_file))






# ======================================================================
# Mesh-progress strip — one coloured chip per mesh in the batch
# ======================================================================

class _ProgressStrip(QtWidgets.QWidget):
    """
    Renders a horizontal row of N small rounded chips, each representing
    one mesh in the current batch.  Status comes from outside via
    set_states(list_of_strings, current_index=...) where each string is one of:
        'pending'  — unstarted / pure queue (grey)
        'queued'   — generating in queue (amber)
        'done'     — replacement applied (green)
        'failed'   — generation failed (red)
    current_index marks the selected model with a blue ring; clicking or
    dragging across the chips emits navigate_requested(index).
    """

    navigate_requested = QtCore.Signal(int)

    def __init__(self, parent=None):
        super(_ProgressStrip, self).__init__(parent)
        self._states = []
        self._current_index = -1
        self._dragging = False
        self._last_emit = -1
        self._chip_h = 5
        self.setFixedHeight(14)
        self.setCursor(QtCore.Qt.PointingHandCursor)

    # ------------------------------------------------------------------

    def set_states(self, states, current_index=-1):
        self._states = list(states)
        try:
            self._current_index = int(current_index)
        except Exception:
            self._current_index = -1
        self.update()

    def clear(self):
        self._states = []
        self._current_index = -1
        self._dragging = False
        self._last_emit = -1
        self.update()

    # ------------------------------------------------------------------

    def _chip_spans(self):
        n = len(self._states)
        w = self.width()
        if n <= 0 or w <= 0:
            return []
        if n <= 12:
            gap = 4
        elif n <= 40:
            gap = 3
        elif n <= 80:
            gap = 2
        else:
            gap = 1
        if n == 1:
            gap = 0
        avail = w - gap * (n - 1)
        if avail < n:
            gap = 0
            avail = w
        base = avail // n
        extra = avail - base * n
        spans = []
        x = 0
        for i in range(n):
            cw = base + (1 if i < extra else 0)
            if cw < 1:
                cw = 1
            spans.append((x, x + cw))
            x += cw + gap
        return spans

    def _index_at(self, x):
        spans = self._chip_spans()
        if not spans:
            return -1
        best = 0
        best_dist = None
        for i, (sx, ex) in enumerate(spans):
            center = (sx + ex) / 2.0
            dist = abs(x - center)
            if best_dist is None or dist < best_dist:
                best_dist = dist
                best = i
        return best

    def mousePressEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self._states:
            idx = self._index_at(event.pos().x())
            if idx >= 0:
                self._dragging = True
                self._last_emit = idx
                self.navigate_requested.emit(idx)
                event.accept()
                return
        super(_ProgressStrip, self).mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging and (event.buttons() & QtCore.Qt.LeftButton):
            idx = self._index_at(event.pos().x())
            if idx >= 0 and idx != self._last_emit:
                self._last_emit = idx
                self.navigate_requested.emit(idx)
            event.accept()
            return
        super(_ProgressStrip, self).mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton and self._dragging:
            self._dragging = False
            self._last_emit = -1
            event.accept()
            return
        super(_ProgressStrip, self).mouseReleaseEvent(event)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)

        spans = self._chip_spans()
        if not spans:
            p.end()
            return

        y = (self.height() - self._chip_h) // 2
        colours = {
            "pending": _CHIP_PENDING,
            "queued":  _CHIP_QUEUED,
            "running": _CHIP_QUEUED,
            "current": _CHIP_CURRENT,
            "done":    _CHIP_DONE,
            "kept":    _CHIP_KEPT,
            "failed":  _CHIP_FAILED,
        }
        ci = self._current_index
        for i, st in enumerate(self._states):
            sx, ex = spans[i]
            colour = colours.get(st, _CHIP_PENDING)
            if i == ci and st == "pending":
                colour = _CHIP_CURRENT
            p.setPen(QtCore.Qt.NoPen)
            p.setBrush(QtGui.QColor(colour))
            p.drawRoundedRect(
                QtCore.QRectF(sx, y, ex - sx, self._chip_h), 1.5, 1.5
            )

        if 0 <= ci < len(spans):
            sx, ex = spans[ci]
            pen = QtGui.QPen(QtGui.QColor(_CHIP_CURRENT))
            pen.setWidthF(1.5)
            p.setPen(pen)
            p.setBrush(QtCore.Qt.NoBrush)
            p.drawRoundedRect(
                QtCore.QRectF(sx - 0.5, y - 2, (ex - sx) + 1, self._chip_h + 4),
                2.5,
                2.5,
            )
        p.end()


class _CompletionIcon(QtWidgets.QWidget):
    """Soft success mark shown on the batch-complete page."""

    def __init__(self, parent=None):
        super(_CompletionIcon, self).__init__(parent)
        self.setFixedSize(64, 64)
        self.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)

    def paintEvent(self, event):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.Antialiasing, True)
        w = self.width()
        h = self.height()
        cx = w / 2.0
        cy = h / 2.0
        r = min(w, h) * 0.38
        colour = QtGui.QColor(_FG_OK)
        p.setPen(QtGui.QPen(colour, 3.0))
        fill = QtGui.QColor(colour)
        fill.setAlpha(28)
        p.setBrush(fill)
        p.drawEllipse(QtCore.QPointF(cx, cy), r, r)
        pen = QtGui.QPen(colour, 3.2)
        pen.setCapStyle(QtCore.Qt.RoundCap)
        pen.setJoinStyle(QtCore.Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(QtCore.Qt.NoBrush)
        p.drawPolyline(QtGui.QPolygonF([
            QtCore.QPointF(cx - r * 0.42, cy + r * 0.02),
            QtCore.QPointF(cx - r * 0.10, cy + r * 0.34),
            QtCore.QPointF(cx + r * 0.46, cy - r * 0.32),
        ]))
        p.end()


class _CompletionView(QtWidgets.QWidget):
    """End-of-batch feedback page replacing the plugin card flow."""

    def __init__(self, parent=None):
        super(_CompletionView, self).__init__(parent)
        self.setStyleSheet("background: transparent;")
        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(20, 20, 20, 20)
        root.setSpacing(6)
        root.addStretch()

        icon_row = QtWidgets.QHBoxLayout()
        icon_row.addStretch()
        icon_row.addWidget(_CompletionIcon(self))
        icon_row.addStretch()
        root.addLayout(icon_row)

        self._title_lbl = QtWidgets.QLabel(u"All Done")
        self._title_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self._title_lbl.setStyleSheet(
            "font-weight: 600; font-size: 15px; color: {0};".format(_FG_MAIN)
        )
        root.addWidget(self._title_lbl)

        self._summary_lbl = QtWidgets.QLabel(u"")
        self._summary_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self._summary_lbl.setWordWrap(True)
        self._summary_lbl.setStyleSheet(
            "font-size: 11px; color: {0};".format(_FG_OK)
        )
        root.addWidget(self._summary_lbl)

        self._hint_lbl = QtWidgets.QLabel(
            u"Select new meshes to start another batch."
        )
        self._hint_lbl.setAlignment(QtCore.Qt.AlignCenter)
        self._hint_lbl.setWordWrap(True)
        self._hint_lbl.setStyleSheet(
            "font-size: 10px; color: {0};".format(_FG_DIM)
        )
        root.addWidget(self._hint_lbl)
        root.addStretch()

    def set_summary(self, replaced, kept, deleted):
        parts = []
        if replaced:
            parts.append(u"{0} simplified".format(replaced))
        if kept:
            parts.append(u"{0} kept".format(kept))
        if deleted:
            parts.append(u"{0} deleted".format(deleted))
        if parts:
            self._summary_lbl.setText(u"  \u00b7  ".join(parts))
            self._title_lbl.setText(u"All Done")
        else:
            self._summary_lbl.setText(u"No models changed")
            self._title_lbl.setText(u"Review Complete")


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
        self.setMinimumWidth(450)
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
        self._work_dir = default_work_dir()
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
        self._auto_nav_guard_sel = None
        self._last_replace_node = None
        self._confirm_busy = False
        self._retry_jobs = []
        self._retry_poll_scheduled = False
        self._block_preview_click = False
        # After last-item replace finishes, ignore further panel preview clicks
        # (stray Qt Release / accidental click must not reload |_GeoPicker_Preview).
        self._queue_finished = False
        self._kept_nodes = set()
        self._deleted_count = 0

        # Current slider keep percentage. Changing it edits only the current
        # queue item; clicking Generate snapshots it as the global value.
        self._percentage     = 10.0
        self._global_percentage = 10.0
        self._item_ratios    = {}   # long_name -> keep %
        self._regen_pending  = {}   # long_name -> keep % awaiting debounce

        # Debounce timer: auto-regenerate changed item(s) after slider settles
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
        self._retry_jobs = []
        self._retry_poll_scheduled = False
        # Stop selection watcher
        self._stop_watcher()
        # Clear preview reference
        if self._preview_mgr is not None:
            try:
                self._preview_mgr.destroy(restore_source=True)
            except Exception:
                pass
        # Save cache index to disk so results persist across Maya sessions.
        try:
            self._cache_mgr.save()
        except Exception:
            pass
        # Remove intermediate files (OBJ, hipnc, temp scripts) and worker
        # job folders, but keep FBX outputs, sidecars and cache_index.json so
        # the cache stays valid across sessions.
        self._sweep_work_dir(keep_exts={".fbx", ".json", ".gpm"})
        super(GeoPickerDock, self).closeEvent(event)

    def _sweep_work_dir(self, keep_exts=None):
        """Remove work_dir contents; keep top-level files with keep_exts."""
        import shutil
        if not os.path.isdir(self._work_dir):
            return
        try:
            names = os.listdir(self._work_dir)
        except Exception:
            return
        for fname in names:
            fpath = os.path.join(self._work_dir, fname)
            try:
                if os.path.isdir(fpath):
                    shutil.rmtree(fpath)
                elif keep_exts is None or os.path.splitext(fname)[1].lower() not in keep_exts:
                    os.remove(fpath)
            except Exception:
                pass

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
        self._model_label.setMaximumWidth(120)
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
            u"Face keep percentage for the current object (1–100). "
            u"Changing it regenerates only this object; the value when "
            u"Generate is clicked applies to every object."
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
        self._progress_strip.navigate_requested.connect(self._on_strip_navigate)
        strip_row.addWidget(self._progress_strip, 1)

        self._counter_label = QtWidgets.QLabel(u"")
        self._counter_label.setStyleSheet(
            "color: {0}; font-size: 9px; min-width: 28px;".format(_FG_DIM)
        )
        self._counter_label.setAlignment(QtCore.Qt.AlignRight | QtCore.Qt.AlignVCenter)
        strip_row.addWidget(self._counter_label)

        self._revert_btn = QtWidgets.QPushButton(u"Revert")
        self._revert_btn.setFixedHeight(16)
        self._revert_btn.setFixedWidth(48)
        self._revert_btn.setCursor(QtCore.Qt.PointingHandCursor)
        self._revert_btn.setToolTip(
            u"Restore the original mesh from _GeoPicker_Originals (undoable)"
        )
        self._revert_btn.setStyleSheet(
            "QPushButton {{"
            "  background:{bg}; color:{fg}; border:1px solid {bd};"
            "  border-radius:3px; font-size:9px; padding:0;"
            "}}"
            "QPushButton:hover {{ background:{bh}; }}"
            "QPushButton:disabled {{ color:{f}; }}".format(
                bg=_BG_BTN, bh=_BG_BTN_HOVER, fg=_FG_MAIN, bd=_SEP, f=_FG_FAINT
            )
        )
        self._revert_btn.setEnabled(False)
        self._revert_btn.clicked.connect(self._on_revert)
        strip_row.addWidget(self._revert_btn)

        root.addLayout(strip_row)

        # Plugin panels + completion feedback page share one content area so
        # showing/clearing the end state never changes panel layout metrics.
        self._lod_view = LodView(self)
        self._lod_view.panel_clicked.connect(self._on_panel_clicked)
        self._lod_view.panel_confirmed.connect(self._on_panel_confirmed)
        self._lod_view.panel_retried.connect(self._on_panel_retry)
        self._lod_view.delete_clicked.connect(self._on_delete_panel_clicked)
        self._lod_view.delete_confirmed.connect(self._on_delete_panel_confirmed)
        self._lod_view.keep_clicked.connect(self._on_keep_panel_clicked)
        self._lod_view.keep_confirmed.connect(self._on_keep_panel_confirmed)

        self._completion_view = _CompletionView(self)
        self._content_stack = QtWidgets.QStackedWidget(self)
        self._content_stack.addWidget(self._lod_view)
        self._content_stack.addWidget(self._completion_view)
        self._content_stack.setCurrentWidget(self._lod_view)
        root.addWidget(self._content_stack, 1)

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

        # Selections made entirely of GeoPicker-replaced nodes (_new meshes)
        # must not rewrite _batch_list, but a real user click on one should
        # still jump to that item when it belongs to the active queue.
        if msg and batch_list and self._replaced_nodes:
            try:
                raw_sel = cmds.ls(selection=True, long=True) or []
                normalized = []
                for n in raw_sel:
                    try:
                        if cmds.nodeType(n) == "mesh":
                            parents = cmds.listRelatives(
                                n, parent=True, fullPath=True
                            ) or []
                            if parents:
                                n = parents[0]
                    except Exception:
                        pass
                    normalized.append(n)
                if normalized and all(
                    n in self._replaced_nodes for n in normalized
                ):
                    if self._gen_batch and len(batch_list) == 1:
                        selected_node = batch_list[0]["long_name"]
                        cur_sel = tuple(cmds.ls(selection=True, long=True) or [])
                        guard = self._auto_nav_guard_sel
                        skip_auto_nav = False
                        if guard is not None:
                            skip_auto_nav = (cur_sel == guard)
                            self._auto_nav_guard_sel = None
                        if not skip_auto_nav:
                            for i, item in enumerate(self._gen_batch):
                                if item["long_name"] == selected_node:
                                    if i != self._gen_batch_pos or self._queue_finished:
                                        self._pending_nav_pos = i
                                        cmds.evalDeferred(self._do_deferred_nav)
                                    break
                    return
            except Exception:
                pass

        # A finished batch stays in the completion state until the artist
        # picks unrelated meshes for a new batch or clicks a strip chip.
        if self._queue_finished and msg and batch_list and self._gen_batch:
            try:
                raw_sel = cmds.ls(selection=True, long=True) or []
                normalized = []
                for n in raw_sel:
                    try:
                        if cmds.nodeType(n) == "mesh":
                            parents = cmds.listRelatives(
                                n, parent=True, fullPath=True
                            ) or []
                            if parents:
                                n = parents[0]
                    except Exception:
                        pass
                    normalized.append(n)
                if not normalized or not all(
                    n in self._replaced_nodes for n in normalized
                ):
                    self._gen_batch = []
                    self._gen_batch_pos = 0
                    self._kept_nodes = set()
                    self._deleted_count = 0
                    self._queue_finished = False
                    self._show_lod_view()
            except Exception:
                pass

        # Guard against "Internal C++ object already deleted" when the dock
        # is in the process of being closed but a deferred scriptJob fires.
        try:
            # Snapshot before overwrite — old/new compare needs the previous list.
            old_batch = list(self._batch_list or [])
            if self._gen_batch and not batch_list and old_batch:
                batch_list = old_batch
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
                    self._kept_nodes = set()
                    self._deleted_count = 0
                    self._show_lod_view()
                    self._item_ratios = {}
                    self._regen_pending = {}
                    self._regen_timer.stop()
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

            self._generate_btn.setEnabled(
                (has_sel or bool(self._gen_batch)) and has_plugin
            )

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
                cur_sel = tuple(cmds.ls(selection=True, long=True) or [])
                guard = self._auto_nav_guard_sel
                skip_auto_nav = False
                if guard is not None:
                    skip_auto_nav = (cur_sel == guard)
                    self._auto_nav_guard_sel = None
                if cur_sel and not skip_auto_nav:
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

    def _set_ratio_spin_silent(self, value):
        """Set spinbox/current slider value without firing regeneration."""
        try:
            value = max(1, min(100, int(round(float(value)))))
        except Exception:
            value = 10
        self._percentage = float(value)
        if self._ratio_spin.value() == value:
            return
        self._ratio_spin.blockSignals(True)
        try:
            self._ratio_spin.setValue(value)
        finally:
            self._ratio_spin.blockSignals(False)

    def _set_item_ratio(self, node, pct):
        if not node:
            return
        pct = float(pct)
        self._item_ratios[node] = pct
        for collection in (self._gen_batch, self._batch_list):
            for item in collection or []:
                if item.get("long_name") == node:
                    item["percentage"] = pct

    def _ratio_for_item(self, node):
        if node and node in self._item_ratios:
            return float(self._item_ratios[node])
        return float(self._percentage)

    def _migrate_ratio(self, old_node, new_node):
        if old_node and old_node in self._item_ratios and new_node:
            pct = self._item_ratios.pop(old_node)
            self._item_ratios[new_node] = pct
            for collection in (self._gen_batch, self._batch_list):
                for item in collection or []:
                    if item.get("long_name") == new_node:
                        item["percentage"] = pct
        if old_node and old_node in self._regen_pending and new_node:
            self._regen_pending[new_node] = self._regen_pending.pop(old_node)

    def _sync_ratio_spin_to_current(self):
        node = None
        if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
            node = self._gen_batch[self._gen_batch_pos].get("long_name")
        if node is None:
            return
        self._set_ratio_spin_silent(self._ratio_for_item(node))

    def _on_ratio_changed(self, value):
        """Change keep % for the current item only; schedule its regen."""
        pct = float(value)
        self._percentage = pct
        if not self._gen_batch:
            return
        if self._gen_batch_pos >= len(self._gen_batch):
            return
        target = self._gen_batch[self._gen_batch_pos].get("long_name")
        if not target:
            return
        self._set_item_ratio(target, pct)
        if self._lod_manager is None:
            return
        self._regen_pending[target] = pct
        self._regen_timer.start(800)

    def _regen_current_item(self):
        """Apply pending per-item percentages after the debounce settles."""
        if self._lod_manager is None or not self._gen_batch:
            self._regen_pending = {}
            return
        pending = dict(self._regen_pending)
        self._regen_pending = {}
        if not pending:
            if self._gen_batch_pos >= len(self._gen_batch):
                return
            target = self._gen_batch[self._gen_batch_pos]["long_name"]
            pending = {target: self._ratio_for_item(target)}
        for target_name, pct in pending.items():
            self._regen_item(target_name, float(pct))

    def _regen_item(self, target_name, pct):
        """Re-generate all plugins for one queue item with *pct* keep."""
        main_batch = self._lod_manager.batch
        if not main_batch:
            return
        target_item = None
        for item in self._gen_batch:
            if item.get("long_name") == target_name:
                target_item = dict(item)
                break
        if target_item is None:
            return
        target_item["percentage"] = pct
        self._set_item_ratio(target_name, pct)
        is_current = (
            self._gen_batch_pos < len(self._gen_batch)
            and self._gen_batch[self._gen_batch_pos].get("long_name") == target_name
        )

        _prev_suppress = self._suppress_watcher
        self._suppress_watcher = True
        mini_mgr = None
        try:
            work_dir = self._lod_manager._work_dir
            if is_current:
                try:
                    self._clear_preview_and_selection()
                except Exception:
                    pass
                try:
                    self._lod_view.reset_all()
                except Exception:
                    pass
                try:
                    self._generate_btn.setEnabled(False)
                except RuntimeError:
                    pass

            from geopicker import LodManager

            def on_task(task):
                if is_current:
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

            options = {"percentage": pct}
            mini_mgr = LodManager(work_dir, task_done_cb=on_task, all_done_cb=None)
            mini_mgr.build([target_item], self._plugins, options=options)

            try:
                mini_mgr.run()
            finally:
                mini_batch = mini_mgr.batch
                if mini_batch:
                    main_idx = None
                    for i, e in enumerate(main_batch):
                        if e.get("source_node") == target_name:
                            main_idx = i
                            break
                    if main_idx is not None:
                        main_batch[main_idx]["tasks"] = mini_batch[0]["tasks"]
                    for task in mini_mgr.all_tasks:
                        if task.status == DONE and task.fbx_path:
                            try:
                                self._cache_mgr.set(
                                    target_name, task.plugin_id, task.fbx_path
                                )
                            except Exception:
                                pass
                    try:
                        self._cache_mgr.save()
                    except Exception:
                        pass
        finally:
            self._suppress_watcher = _prev_suppress

        if mini_mgr is not None:
            n_failed = sum(1 for t in mini_mgr.all_tasks if t.status == "failed")
            try:
                if is_current:
                    self._generate_btn.setEnabled(
                        bool((self._batch_list or self._gen_batch) and self._plugins)
                    )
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
            self._model_label.setToolTip(u"")
            self._stats_label.setText(u"")
            self._counter_label.setText(u"")
            self._progress_strip.clear()
            self._revert_btn.setEnabled(False)
            return

        if self._queue_finished:
            replaced, kept, deleted = self._completion_stats()
            processed = replaced + kept + deleted
            total = len(batch) + deleted
            self._model_label.setText(u"All Done")
            self._model_label.setToolTip(u"Batch complete")
            self._stats_label.setText(
                u"{0} processed".format(processed)
                if processed != 1 else u"1 processed"
            )
            self._counter_label.setText(
                u"{0}/{1}".format(min(processed, total), total)
            )
            states = []
            for i in range(n):
                node_name = batch[i]["long_name"]
                states.append(self._chip_state_for(node_name))
            self._progress_strip.set_states(states, current_index=-1)
            self._revert_btn.setEnabled(False)
            return

        item = batch[pos]
        name = item["short_name"]
        full_name = name
        if len(name) > 22:
            name = name[:20] + u"…"
        self._model_label.setText(name)
        self._model_label.setToolTip(full_name)
        self._stats_label.setText(
            u"{0} mesh".format(n) if n > 1 else u"1 mesh"
        )
        self._counter_label.setText(u"{0}/{1}".format(pos + 1, n))

        # ---- Progress strip states ----
        states = []
        for i in range(n):
            node_name = batch[i]["long_name"]
            states.append(self._chip_state_for(node_name))
        self._progress_strip.set_states(states, current_index=pos)

        self._revert_btn.setEnabled(self._can_revert_current())

    def _on_strip_navigate(self, index):
        if self._confirm_busy:
            return
        self._navigate_to(index)

    def _navigate_to(self, target_pos):
        """Manual queue navigation (does not trigger replace)."""
        if self._gen_batch:
            if target_pos < 0 or target_pos >= len(self._gen_batch):
                return
            if target_pos == self._gen_batch_pos and not self._queue_finished:
                return
        else:
            if target_pos < 0 or target_pos >= len(self._batch_list):
                return
            if target_pos == self._current_idx and not self._queue_finished:
                return
        if self._queue_finished:
            self._queue_finished = False
            self._show_lod_view()
        self._pending_nav_pos = -1
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            self._auto_nav_guard_sel = tuple(
                cmds.ls(selection=True, long=True) or []
            )
            if self._gen_batch:
                self._gen_batch_pos = target_pos
            else:
                self._current_idx = target_pos
            self._sync_ratio_spin_to_current()
            self._refresh_header()
            if self._gen_batch:
                self._show_current_results()
            else:
                self._show_from_cache()
        except RuntimeError:
            pass
        finally:
            self._suppress_by_deferred = True
            cmds.evalDeferred(
                self._deferred_restore_and_release, lowestPriority=True
            )

    def _can_revert_current(self):
        node = self._source_node_for_current()
        if not node or not cmds.objExists(node):
            return False
        try:
            return bool(
                cmds.attributeQuery("gpOriginal", node=node, exists=True)
            )
        except Exception:
            return False

    def _on_revert(self):
        """Undoable rollback: restore original mesh and delete *_new."""
        if not self._can_revert_current() or self._replace_mgr is None:
            return
        source_node = self._source_node_for_current()
        self._suppress_watcher = True
        try:
            try:
                restored = self._replace_mgr.revert(source_node)
            except Exception as e:
                cmds.warning(u"[GeoPicker] Revert error: {0}".format(e))
                return
            if not restored:
                return
            try:
                self._replaced_nodes.discard(source_node)
            except Exception:
                pass
            self._auto_nav_guard_sel = None
            if self._lod_manager is not None:
                for entry in self._lod_manager.batch:
                    if entry.get("source_node") in (source_node, restored):
                        entry["source_node"] = restored
                        break
            for item in self._gen_batch:
                if item.get("long_name") == source_node:
                    item["long_name"] = restored
                    item["short_name"] = restored.split("|")[-1]
            for item in self._batch_list:
                if item.get("long_name") == source_node:
                    item["long_name"] = restored
                    item["short_name"] = restored.split("|")[-1]
            self._kept_nodes.discard(source_node)
            self._kept_nodes.discard(restored)
            self._mark_current_outcome(None)
            self._migrate_ratio(source_node, restored)
            self._sync_ratio_spin_to_current()
            self._refresh_header()
            if self._gen_batch:
                self._show_current_results()
            else:
                self._show_from_cache()
        finally:
            self._suppress_by_deferred = True
            cmds.evalDeferred(
                self._deferred_restore_and_release, lowestPriority=True
            )



    def _chip_state_for(self, node_name):
        """Map a queue node to a progress-strip chip state."""
        if node_name in getattr(self, "_kept_nodes", ()):
            return "kept"
        if not self._gen_batch or self._lod_manager is None:
            return self._outcome_chip_state(node_name)
        # Find the matching entry in lod_manager batch
        entry = None
        for e in self._lod_manager.batch:
            if e.get("source_node") == node_name:
                entry = e
                break
        if entry is None:
            return self._outcome_chip_state(node_name)
        statuses = [t.status for t in entry.get("tasks", {}).values()]
        if not statuses:
            return self._outcome_chip_state(node_name)
        if any(s == "failed" for s in statuses):
            return "failed"
        if all(s == "done" for s in statuses):
            return "done"
        if any(s == "running" for s in statuses):
            return "queued"
        if all(s == "queued" for s in statuses):
            return "pending"
        return "queued"

    def _outcome_chip_state(self, node_name):
        for collection in (self._gen_batch, self._batch_list):
            for item in collection or []:
                if item.get("long_name") == node_name:
                    outcome = item.get("outcome")
                    if outcome == "replaced":
                        return "done"
                    if outcome == "kept":
                        return "kept"
                    return "pending"
        return "pending"

    def _completion_stats(self):
        replaced = 0
        kept = 0
        batch = self._gen_batch or self._batch_list
        for item in batch or []:
            outcome = item.get("outcome")
            if outcome == "replaced":
                replaced += 1
            elif outcome == "kept":
                kept += 1
        deleted = int(getattr(self, "_deleted_count", 0))
        return replaced, kept, deleted

    def _mark_current_outcome(self, outcome):
        if self._gen_batch:
            batch = self._gen_batch
            pos = self._gen_batch_pos
        else:
            batch = self._batch_list
            pos = self._current_idx
        if batch and 0 <= pos < len(batch):
            batch[pos]["outcome"] = outcome

    def _show_completion_view(self):
        try:
            if not hasattr(self, "_content_stack") or not hasattr(
                self, "_completion_view"
            ):
                return
            replaced, kept, deleted = self._completion_stats()
            self._completion_view.set_summary(replaced, kept, deleted)
            self._content_stack.setCurrentWidget(self._completion_view)
        except Exception:
            pass

    def _show_lod_view(self):
        try:
            if hasattr(self, "_content_stack") and hasattr(self, "_lod_view"):
                self._content_stack.setCurrentWidget(self._lod_view)
                if hasattr(self._lod_view, "reset_click_guards"):
                    self._lod_view.reset_click_guards()
        except Exception:
            pass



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
        Last queue item handled: delete preview, show all replaced meshes,
        clear the viewport selection and present the completion page.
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
            try:
                clear_maya_selection_no_undo()
            except Exception:
                pass
            self._last_replace_node = None
            self._queue_finished = True
            if hasattr(self, "_show_completion_view"):
                self._show_completion_view()
            try:
                self._refresh_header()
            except Exception:
                pass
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

        # Generate always uses the slider's current value as the global keep %
        # for every queued object, replacing any earlier per-item overrides.
        self._regen_timer.stop()
        self._regen_pending = {}
        global_pct = float(self._ratio_spin.value())
        self._percentage = global_pct
        self._global_percentage = global_pct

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
        try:
            self._clear_preview_and_selection()
        except Exception:
            pass

        from geopicker import LodManager
        self._lod_manager = LodManager(
            self._work_dir,
            task_done_cb = self._on_task_done,
            all_done_cb  = None,
        )
        options = {"percentage": global_pct}
        self._lod_manager.build(self._batch_list, self._plugins, options=options)

        # Freeze the processing queue at generation time in DAG order.
        # This list is never reordered by the watcher; only long_name is
        # patched in-place after a replacement.
        self._gen_batch     = [dict(b) for b in self._batch_list]
        self._gen_batch_pos = 0
        self._auto_nav_guard_sel = None
        self._item_ratios = {}
        for item in self._gen_batch:
            item["percentage"] = global_pct
            item["outcome"] = None
            self._item_ratios[item["long_name"]] = global_pct
        for item in self._batch_list:
            item["percentage"] = global_pct
            item["outcome"] = None
        self._queue_finished = False
        self._kept_nodes = set()
        self._deleted_count = 0
        self._show_lod_view()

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
        # Viewer geometry sidecars are written by generation workers; do not
        # block the UI by importing every task FBX after generation finishes.
        # Keep _gen_batch so the artist can review/replace and auto-advance
        # through the batch after generation finishes (Release 1 workflow).
        try:
            if failed:
                cmds.warning(
                    u"[GeoPicker] Generation finished, {0} failed".format(failed)
                )
            self._generate_btn.setEnabled(
                bool((self._batch_list or self._gen_batch) and self._plugins)
            )
            self._refresh_header()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Panel events
    # ------------------------------------------------------------------

    def _on_panel_retry(self, plugin_id):
        """Regenerate a single failed plugin task for the current item."""
        if self._gen_cancelled:
            return
        if not self._gen_batch or self._gen_batch_pos >= len(self._gen_batch):
            cmds.warning(u"[GeoPicker] Retry: no active queue item")
            return
        plugin = None
        for p in self._plugins:
            if p["meta"]["id"] == plugin_id:
                plugin = p
                break
        panel = self._lod_view.get_panel(plugin_id)
        if plugin is None or panel is None:
            return
        item = dict(self._gen_batch[self._gen_batch_pos])
        pct = self._ratio_for_item(item["long_name"])
        item["percentage"] = pct
        panel.set_status(RUNNING)

        from geopicker import LodManager
        mini = LodManager(self._work_dir, task_done_cb=None, all_done_cb=None)
        mini.build([item], [plugin], options={"percentage": pct})
        self._suppress_watcher = True
        try:
            mini.start()
        except Exception as e:
            self._suppress_watcher = False
            panel.set_error(u"Retry failed: {0}".format(e))
            return
        self._suppress_watcher = False

        task = mini.all_tasks[0] if mini.all_tasks else None
        if task is not None:
            if task.status == FAILED:
                _prev_sup = self._suppress_watcher
                self._suppress_watcher = True
                try:
                    panel.set_status(FAILED)
                    panel.set_error(task.error or u"Retry failed")
                finally:
                    self._suppress_watcher = _prev_sup
                return
            if task.status == DONE and task.fbx_path:
                _prev_sup = self._suppress_watcher
                self._suppress_watcher = True
                try:
                    self._apply_retry_result(item["long_name"], plugin_id, task, panel)
                finally:
                    self._suppress_watcher = _prev_sup
                return

        self._retry_jobs.append(
            {
                "mgr": mini,
                "plugin_id": plugin_id,
                "source_node": item["long_name"],
                "panel": panel,
            }
        )
        self._generate_btn.setEnabled(False)
        if not self._retry_poll_scheduled:
            self._retry_poll_scheduled = True
            cmds.evalDeferred(self._poll_retries)

    def _apply_retry_result(self, source_node, plugin_id, task, panel):
        if self._lod_manager is not None:
            for entry in self._lod_manager.batch:
                if entry.get("source_node") == source_node:
                    entry["tasks"][plugin_id] = task
                    break
        if task.status == DONE and task.fbx_path:
            try:
                self._cache_mgr.set(source_node, plugin_id, task.fbx_path)
                self._cache_mgr.save()
            except Exception:
                pass
            if self._source_node_for_current() == source_node:
                _prev_sup = self._suppress_watcher
                self._suppress_watcher = True
                try:
                    panel.set_status(DONE)
                    panel.load_fbx(task.fbx_path)
                finally:
                    self._suppress_watcher = _prev_sup
        else:
            if self._source_node_for_current() == source_node:
                panel.set_status(FAILED)
                panel.set_error(task.error or u"Retry failed")
        try:
            self._refresh_header()
        except Exception:
            pass

    def _poll_retries(self):
        self._retry_poll_scheduled = False
        _prev_sup = self._suppress_watcher
        self._suppress_watcher = True
        try:
            try:
                if self._gen_cancelled:
                    self._retry_jobs = []
                    return
            except RuntimeError:
                return
            if not self._retry_jobs:
                return
            remaining = []
            for job in list(self._retry_jobs):
                mgr = job["mgr"]
                try:
                    done = mgr.poll()
                except Exception as e:
                    cmds.warning(u"[GeoPicker] Retry poll failed: {0}".format(e))
                    done = True
                if not done:
                    remaining.append(job)
                    continue
                task = mgr.all_tasks[0] if mgr.all_tasks else None
                if task is not None:
                    self._apply_retry_result(
                        job["source_node"],
                        job["plugin_id"],
                        task,
                        job["panel"],
                    )
            self._retry_jobs = remaining
            if remaining:
                self._retry_poll_scheduled = True
                cmds.evalDeferred(self._poll_retries)
            else:
                try:
                    self._generate_btn.setEnabled(
                        bool((self._batch_list or self._gen_batch) and self._plugins)
                    )
                except RuntimeError:
                    pass
        finally:
            self._suppress_watcher = _prev_sup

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
        # Only skip replace when THIS session already replaced that exact node.
        # Match full DAG paths so duplicate short names under different
        # top-level groups are not mistaken for one another.
        already_replaced = source_node in self._replaced_nodes
        if already_replaced:
            self._last_replace_node = source_node
            self._block_preview_click = True
            self._suppress_watcher = True
            try:
                self._mark_current_outcome("replaced")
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
            if source_node in getattr(self, "_kept_nodes", ()):
                self._kept_nodes.discard(source_node)
            self._mark_current_outcome("replaced")

            if self._gen_batch and self._gen_batch_pos < len(self._gen_batch):
                self._gen_batch[self._gen_batch_pos]["long_name"]  = new_node
                self._gen_batch[self._gen_batch_pos]["short_name"] = new_node.split("|")[-1]
            self._migrate_ratio(source_node, new_node)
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
                # Replace selects the new *_new node; guard that selection so
                # the watcher does not auto-jump back to the item we just
                # replaced after advancing to the next queue item.
                try:
                    self._auto_nav_guard_sel = tuple(
                        cmds.ls(selection=True, long=True) or []
                    )
                except Exception:
                    self._auto_nav_guard_sel = None
                self._block_preview_click = False

        finally:
            if not hold_busy_for_deferred:
                self._confirm_busy = False
            if self._suppress_watcher and not self._suppress_by_deferred:
                self._suppress_watcher = False
            if not self._suppress_by_deferred:
                self._block_preview_click = False

    def _has_active_generation(self):
        if self._retry_jobs:
            return True
        mgr = self._lod_manager
        if mgr is not None:
            for task in mgr.all_tasks:
                if task.status in (QUEUED, RUNNING):
                    return True
        return False

    def _on_delete_panel_clicked(self):
        if self._confirm_busy or self._queue_finished:
            return
        self._flush_pending_queue_nav()
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            self._lod_view.set_delete_panel_selected(True, "delete")
        except (RuntimeError, AttributeError):
            pass
        finally:
            self._suppress_watcher = _prev

    def _on_keep_panel_clicked(self):
        if self._confirm_busy or self._queue_finished:
            return
        self._flush_pending_queue_nav()
        _prev = self._suppress_watcher
        self._suppress_watcher = True
        try:
            self._clear_preview_and_selection()
            self._lod_view.set_action_panel_selected("keep")
        except (RuntimeError, AttributeError):
            pass
        finally:
            self._suppress_watcher = _prev

    def _on_keep_panel_confirmed(self):
        """Double click Keep: leave current model untouched and advance."""
        if self._confirm_busy or self._queue_finished:
            return
        if self._has_active_generation():
            cmds.warning(
                u"[GeoPicker] Wait for generation to finish before keeping"
            )
            try:
                self._lod_view.clear_panel_highlight()
            except Exception:
                pass
            return
        self._flush_pending_queue_nav()

        was_gen = bool(self._gen_batch)
        if was_gen:
            pos = self._gen_batch_pos
            if pos < 0 or pos >= len(self._gen_batch):
                return
        else:
            pos = self._current_idx
            if not self._batch_list or pos < 0 or pos >= len(self._batch_list):
                return

        source_node = self._source_node_for_current()
        if not source_node or not cmds.objExists(source_node):
            cmds.warning(u"[GeoPicker] Keep: source node not found")
            return

        self._confirm_busy = True
        self._block_preview_click = True
        self._suppress_watcher = True
        hold_busy_for_deferred = False
        is_last = self._is_last_queue_item()
        try:
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.destroy(restore_source=True)
                except Exception:
                    pass
            try:
                self._lod_view.clear_panel_highlight()
            except Exception:
                pass
            try:
                clear_maya_selection_no_undo()
            except Exception:
                pass
            self._auto_nav_guard_sel = None

            if not hasattr(self, "_kept_nodes") or self._kept_nodes is None:
                self._kept_nodes = set()
            already_replaced = source_node in self._replaced_nodes
            if not already_replaced:
                self._kept_nodes.add(source_node)
                if was_gen and self._gen_batch and 0 <= pos < len(self._gen_batch):
                    self._gen_batch[pos]["outcome"] = "kept"
                elif (
                    not was_gen and self._batch_list
                    and 0 <= pos < len(self._batch_list)
                ):
                    self._batch_list[pos]["outcome"] = "kept"

            if is_last:
                self._queue_finished = True
                hold_busy_for_deferred = True

                def _deferred_last_keep():
                    try:
                        self._finish_batch_queue()
                    finally:
                        self._confirm_busy = False
                        self._block_preview_click = False
                        self._deferred_restore_and_release()

                self._suppress_by_deferred = True
                cmds.evalDeferred(_deferred_last_keep, lowestPriority=True)
            else:
                self._advance_queue()
                self._block_preview_click = False
        finally:
            if not hold_busy_for_deferred:
                self._confirm_busy = False
            if self._suppress_watcher and not self._suppress_by_deferred:
                self._suppress_watcher = False
            if not self._suppress_by_deferred:
                self._block_preview_click = False

    def _on_delete_panel_confirmed(self):
        if self._confirm_busy:
            return
        if self._has_active_generation():
            cmds.warning(
                u"[GeoPicker] Wait for generation to finish before deleting"
            )
            try:
                self._lod_view.clear_panel_highlight()
            except RuntimeError:
                pass
            return
        self._flush_pending_queue_nav()

        was_gen = bool(self._gen_batch)
        if was_gen:
            pos = self._gen_batch_pos
            if pos < 0 or pos >= len(self._gen_batch):
                return
        else:
            pos = self._current_idx
            if not self._batch_list or pos < 0 or pos >= len(self._batch_list):
                return

        source_node = self._source_node_for_current()
        if not source_node or not cmds.objExists(source_node):
            cmds.warning(u"[GeoPicker] Delete: source node not found")
            return

        was_last = self._is_last_queue_item()
        short = source_node.split("|")[-1]
        self._confirm_busy = True
        self._block_preview_click = True
        self._suppress_watcher = True
        self._regen_timer.stop()
        self._regen_pending.pop(source_node, None)
        if self._regen_pending:
            self._regen_timer.start(800)

        delete_done = False
        try:
            # File/reference cleanup must run before the undo chunk: cmds.file
            # flushes Maya's undo queue.
            if self._preview_mgr is not None:
                try:
                    self._preview_mgr.destroy(restore_source=False)
                except Exception:
                    pass

            from geopicker import ReplaceManager

            orig_remove = None
            orig_old_parent = None
            orig_parent = ""
            orig_name = ""
            try:
                if cmds.attributeQuery("gpOriginal", node=source_node, exists=True):
                    orig_path = (
                        cmds.getAttr("{0}.gpOriginal".format(source_node)) or ""
                    )
                    try:
                        orig_parent = cmds.getAttr(
                            "{0}.gpOriginalParent".format(source_node)
                        ) or ""
                    except Exception:
                        orig_parent = ""
                    try:
                        orig_name = cmds.getAttr(
                            "{0}.gpOriginalName".format(source_node)
                        ) or ""
                    except Exception:
                        orig_name = ""
                    if not orig_name:
                        orig_name = short
                        if orig_name.endswith("_new"):
                            orig_name = orig_name[:-4]
                    orig = ReplaceManager._find_original_node(
                        orig_path, orig_parent, orig_name, source_node
                    )
                    if orig and orig != source_node and cmds.objExists(orig):
                        orig_remove = orig
                        parents = (
                            cmds.listRelatives(orig, parent=True, fullPath=True)
                            or []
                        )
                        orig_old_parent = parents[0] if parents else None
            except Exception:
                orig_remove = None
                orig_old_parent = None

            cmds.undoInfo(
                openChunk=True,
                chunkName="GeoPicker_Delete_{0}".format(short),
            )
            try:
                if orig_remove and cmds.objExists(orig_remove):
                    try:
                        cmds.delete(orig_remove)
                    except Exception as e:
                        cmds.warning(
                            u"[GeoPicker] Delete original error: {0}".format(e)
                        )
                    try:
                        ReplaceManager._prune_empty_mirror_ancestors(
                            orig_old_parent, ReplaceManager._originals_root()
                        )
                    except Exception:
                        pass
                if cmds.objExists(source_node):
                    cmds.delete(source_node)
                try:
                    cmds.select(clear=True)
                except Exception:
                    pass
            except Exception as e:
                cmds.warning(u"[GeoPicker] Delete error: {0}".format(e))
                return
            finally:
                cmds.undoInfo(closeChunk=True)

            delete_done = True

            remove_names = set([source_node])
            if orig_remove:
                remove_names.add(orig_remove)
            if orig_name:
                if orig_parent:
                    parent_clean = orig_parent.rstrip("|")
                    if parent_clean:
                        remove_names.add(
                            "{0}|{1}".format(parent_clean, orig_name)
                        )
                    else:
                        remove_names.add("|{0}".format(orig_name))
                else:
                    remove_names.add(orig_name)
                    remove_names.add("|{0}".format(orig_name))

            self._item_ratios.pop(source_node, None)
            self._regen_pending.pop(source_node, None)
            kept_nodes = getattr(self, "_kept_nodes", None)
            for n in remove_names:
                self._replaced_nodes.discard(n)
                if kept_nodes is not None:
                    kept_nodes.discard(n)
            self._deleted_count = int(getattr(self, "_deleted_count", 0)) + 1
            if self._last_replace_node in remove_names:
                self._last_replace_node = None
            self._user_sel = [
                n for n in self._user_sel
                if n not in remove_names and cmds.objExists(n)
            ]
            self._auto_nav_guard_sel = None

            if was_gen:
                if 0 <= pos < len(self._gen_batch):
                    self._gen_batch.pop(pos)
                else:
                    self._gen_batch = [
                        item for item in self._gen_batch
                        if item.get("long_name") not in remove_names
                    ]
            self._batch_list = [
                item for item in self._batch_list
                if item.get("long_name") not in remove_names
            ]

            if self._lod_manager is not None:
                kept = []
                for entry in self._lod_manager.batch:
                    if entry.get("source_node") in remove_names:
                        continue
                    kept.append(entry)
                self._lod_manager.batch[:] = kept

            if was_gen:
                if self._gen_batch:
                    if self._gen_batch_pos >= len(self._gen_batch):
                        self._gen_batch_pos = len(self._gen_batch) - 1
                    if self._gen_batch_pos < 0:
                        self._gen_batch_pos = 0
                else:
                    self._gen_batch_pos = 0
                if self._batch_list:
                    self._current_idx = max(
                        0, min(self._gen_batch_pos, len(self._batch_list) - 1)
                    )
                else:
                    self._current_idx = 0
            else:
                if self._batch_list:
                    self._current_idx = max(
                        0, min(self._current_idx, len(self._batch_list) - 1)
                    )
                else:
                    self._current_idx = 0

            try:
                self._lod_view.clear_panel_highlight()
            except RuntimeError:
                pass

            if self._gen_batch:
                if was_last:
                    self._finish_batch_queue()
                else:
                    self._sync_ratio_spin_to_current()
                    self._refresh_header()
                    self._show_current_results()
            elif self._batch_list:
                self._refresh_header()
                self._show_from_cache()
            else:
                self._gen_batch = []
                self._gen_batch_pos = 0
                self._item_ratios = {}
                self._regen_pending = {}
                self._queue_finished = False
                self._kept_nodes = set()
                self._deleted_count = 0
                if hasattr(self, "_show_lod_view"):
                    self._show_lod_view()
                try:
                    self._lod_view.reset_all()
                except RuntimeError:
                    pass
                try:
                    self._progress_strip.clear()
                except RuntimeError:
                    pass
                try:
                    self._generate_btn.setEnabled(False)
                except RuntimeError:
                    pass
                self._refresh_header()
        except RuntimeError:
            pass
        finally:
            self._confirm_busy = False
            self._block_preview_click = False
            if delete_done:
                self._suppress_by_deferred = True
                cmds.evalDeferred(
                    self._deferred_restore_and_release, lowestPriority=True
                )
            elif not self._suppress_by_deferred:
                self._suppress_watcher = False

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
            if self._queue_finished:
                self._queue_finished = False
                self._show_lod_view()
            self._clear_preview_and_selection()
            self._gen_batch_pos = pos
            self._sync_ratio_spin_to_current()
            self._show_current_results()
            self._refresh_header()
        except RuntimeError:
            pass
        finally:
            self._suppress_by_deferred = True
            cmds.evalDeferred(
                self._deferred_restore_and_release, lowestPriority=True
            )

    def _deferred_restore_and_release(self):
        """Low-priority deferred callback: release suppress after queue advance."""
        self._suppress_by_deferred = False
        self._suppress_watcher = False

    def _advance_queue(self):
        """Move to the next queue item, or signal completion when finished."""
        self._pending_nav_pos = -1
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
                    self._sync_ratio_spin_to_current()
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
            fbx_path = self._cache_mgr.resolve_fbx(node, pid)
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

            # Hidden (unlockable) originals group from replace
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

            # Sweep entire work_dir (FBX, OBJ, MTL, py, json, _jobs/ …)
            self._sweep_work_dir()
            _clear_fbx_mesh_cache()

            # Reset queue / UI so we don't point at deleted cache
            self._gen_batch = []
            self._gen_batch_pos = 0
            self._batch_list = []
            self._user_sel = []
            self._current_idx = 0
            self._queue_finished = False
            self._last_replace_node = None
            self._replaced_nodes = set()
            self._kept_nodes = set()
            self._deleted_count = 0
            self._gen_cancelled = True
            self._gen_task_queue = []
            self._item_ratios = {}
            self._regen_pending = {}
            self._regen_timer.stop()
            self._show_lod_view()
            self._lod_view.reset_all()
            try:
                self._progress_strip.clear()
            except Exception:
                pass
            try:
                self._generate_btn.setEnabled(False)
            except RuntimeError:
                pass
            try:
                self._refresh_header()
            except Exception:
                pass
        finally:
            self._suppress_watcher = _prev

