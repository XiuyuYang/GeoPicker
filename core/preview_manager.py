# -*- coding: utf-8 -*-
"""
GeoPicker - Preview Manager
============================
Imports a plugin-generated FBX into the Maya scene as a reference,
applies a cyan colour override, makes the preview non-selectable, and
cleans up the previous preview automatically.

Usage (called from dock._on_panel_clicked):
    mgr = PreviewManager()
    mgr.preview(fbx_path, source_node)   # source_node = long name of original
    mgr.clear()                           # remove current preview
"""

import maya.cmds as cmds
import os


_PREVIEW_NAMESPACE = "_GeoPickerPreview"
_PREVIEW_GROUP     = "_GeoPicker_Preview"


class PreviewManager(object):

    def __init__(self):
        self._ref_node    = None   # Maya reference node name (e.g. _GeoPickerPreviewRN)
        self._ref_root    = None   # root transform brought in by the reference
        self._prev_path   = None   # fbx path currently loaded
        self._ns          = None   # namespace used for the reference
        # Original mesh that has been hidden by the active preview, with a
        # snapshot of its visibility-related attributes so we can restore
        # them on clear() — even when the .visibility plug was locked or
        # connected to an animation curve.
        self._hidden_src      = None
        self._hidden_vis_was  = None  # original .visibility value
        self._hidden_lock_was = None  # whether .visibility was locked

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def preview(self, fbx_path, source_node):
        """
        Load fbx_path as a Maya file reference, position it on top of
        source_node, apply a cyan material override, make it non-selectable.

        Args:
            fbx_path    (str): Absolute path to the FBX file.
            source_node (str): Long name of the original Maya transform.

        The user's Maya selection is preserved across this call — neither
        cmds.file(reference=True) nor cmds.file(removeReference=True) are
        allowed to leak through.
        """
        # Snapshot user selection up-front so reference load / removal cannot
        # leak selection changes to the user.
        saved_sel = cmds.ls(selection=True, long=True) or []
        try:
            self._preview_internal(fbx_path, source_node)
        finally:
            self._restore_selection(saved_sel)

    def _preview_internal(self, fbx_path, source_node):
        # If same file already previewing → just make sure it's visible
        if self._prev_path == fbx_path and self._ref_root and cmds.objExists(self._ref_root):
            return

        self._clear_internal()

        if not os.path.isfile(fbx_path):
            cmds.warning("[GeoPicker] Preview: FBX not found: {0}".format(fbx_path))
            return

        # ---- Create namespace (must not exist) ----
        ns = self._unique_namespace(_PREVIEW_NAMESPACE)

        # ---- Load as Maya file reference ----
        ref_nodes = cmds.file(
            fbx_path,
            reference=True,
            namespace=ns,
            returnNewNodes=True,
        )

        # Retrieve the reference node created for THIS load. Walk from any
        # referenced mesh up to its reference node — this is the only
        # bullet-proof way to get the right one when the same FBX has been
        # loaded multiple times under different namespaces.
        # Find root transform(s) brought in by the reference
        transforms = [n for n in (ref_nodes or [])
                      if cmds.nodeType(n) == "transform"
                      and not cmds.listRelatives(n, parent=True)]
        if not transforms:
            # Fallback: any transform under the ns
            transforms = [n for n in (ref_nodes or []) if cmds.nodeType(n) == "transform"]

        ref_node = None
        for n in (ref_nodes or []):
            if cmds.nodeType(n) == "reference":
                ref_node = n
                break
        if ref_node is None and transforms:
            try:
                ref_node = cmds.referenceQuery(transforms[0],
                                               referenceNode=True)
            except Exception:
                pass

        if not transforms:
            cmds.warning("[GeoPicker] Preview: No root transform found in FBX.")
            if ref_node:
                cmds.file(fbx_path, removeReference=True)
            return

        ref_root = transforms[0]

        # ---- Match position / rotation / scale to source node ----
        if source_node and cmds.objExists(source_node):
            try:
                t = cmds.xform(source_node, query=True, worldSpace=True, translation=True)
                r = cmds.xform(source_node, query=True, worldSpace=True, rotation=True)
                s = cmds.xform(source_node, query=True, worldSpace=True, scale=True)
                cmds.xform(ref_root, worldSpace=True, translation=t)
                cmds.xform(ref_root, worldSpace=True, rotation=r)
                cmds.xform(ref_root, worldSpace=True, scale=s)
            except Exception as e:
                cmds.warning("[GeoPicker] Preview: xform copy failed: {0}".format(e))

        # ---- Apply cyan shader override ----
        self._apply_cyan_shader(ref_root)

        # ---- Make non-selectable ----
        self._set_selectable(ref_root, False)

        # ---- Hide the high-poly source so only the preview is visible ----
        # The artist asked for the source to disappear while previewing so
        # the comparison is between the FBX low-poly and the empty space
        # left by the original.  The visibility flag is restored verbatim
        # in clear().
        self._hide_source(source_node)

        # ---- Parent into a dedicated group for easy cleanup ----
        preview_grp = self._ensure_preview_group()
        try:
            cmds.parent(ref_root, preview_grp)
            ref_root = cmds.ls("{0}|{1}".format(preview_grp, ref_root.split("|")[-1]),
                               long=True)
            if ref_root:
                ref_root = ref_root[0]
        except Exception:
            pass  # If already in group or parent fails, continue

        self._ref_node  = ref_node
        self._ref_root  = ref_root
        self._prev_path = fbx_path
        self._ns        = ns

    def clear(self):
        """Remove the preview reference created by this PreviewManager.

        User selection is preserved — see preview()'s docstring.
        """
        saved_sel = cmds.ls(selection=True, long=True) or []
        try:
            self._clear_internal()
        finally:
            self._restore_selection(saved_sel)

    def _clear_internal(self):
        # Always restore the source visibility, even if no reference was
        # actually loaded — protects against partially-failed previews.
        self._restore_source_visibility()

        if self._prev_path is None and self._ref_root is None and self._ns is None:
            return

        try:
            # --- Step 1: Remove the specific reference by stored node name ---
            if self._ref_node and cmds.objExists(self._ref_node):
                try:
                    # Maya API: removeReference=True on a reference node name
                    cmds.file(self._ref_node, removeReference=True)
                except Exception:
                    pass

            # --- Step 2: Also try by namespace (in case ref_node was stale) ---
            if self._ns:
                candidates = [
                    n for n in cmds.ls(type="reference")
                    if n == self._ns or n.startswith(self._ns)
                ]
                for cn in candidates:
                    try:
                        cmds.file(cn, removeReference=True)
                    except Exception:
                        pass

            # --- Step 3: Last resort — query from root transform ---
            if self._ref_root and cmds.objExists(self._ref_root):
                try:
                    fp = cmds.referenceQuery(self._ref_root, filename=True)
                    if fp and os.path.isfile(fp):
                        cmds.file(fp, removeReference=True)
                except Exception:
                    pass

            # --- Step 4: Brute-force — delete root + any children ---
            if self._ref_root and cmds.objExists(self._ref_root):
                try:
                    cmds.delete(self._ref_root)
                except Exception:
                    pass

        except Exception as e:
            cmds.warning("[GeoPicker] Preview clear error: {0}".format(e))

        # Remove the preview group if empty
        self._cleanup_preview_group()
        # Purge any dangling preview group content
        if cmds.objExists(_PREVIEW_GROUP):
            children = cmds.listRelatives(
                _PREVIEW_GROUP, children=True, fullPath=True) or []
            for c in children:
                try:
                    cmds.delete(c)
                except Exception:
                    pass

        self._ref_node  = None
        self._ref_root  = None
        self._prev_path = None
        self._ns        = None

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _hide_source(self, source_node):
        """Hide source_node, recording its prior visibility / lock state."""
        if not source_node or not cmds.objExists(source_node):
            return
        attr = "{0}.visibility".format(source_node)
        try:
            self._hidden_lock_was = bool(cmds.getAttr(attr, lock=True))
            self._hidden_vis_was  = bool(cmds.getAttr(attr))
            if self._hidden_lock_was:
                cmds.setAttr(attr, lock=False)
            cmds.setAttr(attr, False)
            if self._hidden_lock_was:
                cmds.setAttr(attr, lock=True)
            self._hidden_src = source_node
        except Exception as e:
            cmds.warning(
                "[GeoPicker] Preview: could not hide source {0}: {1}".format(
                    source_node, e
                )
            )

    def _restore_source_visibility(self):
        """Reverse _hide_source — put the original mesh's visibility back."""
        if not self._hidden_src:
            return
        attr = "{0}.visibility".format(self._hidden_src)
        try:
            if cmds.objExists(self._hidden_src):
                if self._hidden_lock_was:
                    cmds.setAttr(attr, lock=False)
                if self._hidden_vis_was is not None:
                    cmds.setAttr(attr, bool(self._hidden_vis_was))
                if self._hidden_lock_was:
                    cmds.setAttr(attr, lock=True)
        except Exception:
            pass
        finally:
            self._hidden_src      = None
            self._hidden_vis_was  = None
            self._hidden_lock_was = None

    @staticmethod
    def _restore_selection(saved_sel):
        """Re-select exactly the saved nodes (filtered to ones that still exist).

        We never select a fallback — if the user's original selection is gone,
        we clear instead of picking something else.  This is what makes the
        tool stop "hijacking" the user's selection.
        """
        try:
            existing = [n for n in saved_sel if cmds.objExists(n)]
            if existing:
                cmds.select(existing, replace=True, noExpand=True)
            else:
                cmds.select(clear=True)
        except Exception:
            pass

    def _unique_namespace(self, base):
        """Return a namespace string guaranteed not to already exist."""
        ns = base
        counter = 0
        while cmds.namespace(exists=ns):
            counter += 1
            ns = "{0}{1}".format(base, counter)
        return ns

    def _ensure_preview_group(self):
        """Create the preview group node if it doesn't exist."""
        if not cmds.objExists(_PREVIEW_GROUP):
            grp = cmds.group(empty=True, name=_PREVIEW_GROUP, world=True)
            cmds.setAttr("{0}.visibility".format(grp), True)
            try:
                cmds.setAttr("{0}.overrideEnabled".format(grp), 1)
                cmds.setAttr("{0}.overrideDisplayType".format(grp), 2)
            except Exception:
                pass
        return _PREVIEW_GROUP

    def _cleanup_preview_group(self):
        """Delete the preview group if it's empty."""
        if cmds.objExists(_PREVIEW_GROUP):
            children = cmds.listRelatives(_PREVIEW_GROUP, children=True, fullPath=True)
            if not children:
                try:
                    cmds.delete(_PREVIEW_GROUP)
                except Exception:
                    pass

    @staticmethod
    def _apply_cyan_shader(root):
        """
        Apply a uniform sky-blue Lambert material to every mesh under root.
        Creates the shared _GeoPickerPreviewShader on first use; reuses it
        for every preview so all low-poly previews look identical.
        """
        shader_name = "_GeoPickerPreviewShader"
        sg_name     = "_GeoPickerPreviewSG"

        if not cmds.objExists(shader_name):
            shader = cmds.shadingNode("lambert", asShader=True, name=shader_name)
            sg     = cmds.sets(renderable=True, noSurfaceShader=True,
                               empty=True, name=sg_name)
            cmds.connectAttr("{0}.outColor".format(shader),
                             "{0}.surfaceShader".format(sg), force=True)
            cmds.setAttr("{0}.color".format(shader),
                         0.30, 0.62, 0.95, type="double3")
            cmds.setAttr("{0}.transparency".format(shader),
                         0.0, 0.0, 0.0, type="double3")
            cmds.setAttr("{0}.ambientColor".format(shader),
                         0.18, 0.32, 0.50, type="double3")
        else:
            try:
                cmds.setAttr("{0}.color".format(shader_name),
                             0.30, 0.62, 0.95, type="double3")
                cmds.setAttr("{0}.transparency".format(shader_name),
                             0.0, 0.0, 0.0, type="double3")
            except Exception:
                pass
            sg = sg_name

        # Collect all meshes under root (including root itself)
        meshes = cmds.listRelatives(root, allDescendents=True,
                                    type="mesh", fullPath=True) or []
        for mesh in meshes:
            try:
                cmds.sets(mesh, edit=True, forceElement=sg)
            except Exception:
                pass

    @staticmethod
    def _set_selectable(root, selectable):
        """Toggle overrideDisplayType to make nodes non-selectable (reference mode)."""
        nodes = [root] + (
            cmds.listRelatives(root, allDescendents=True, fullPath=True) or []
        )
        for n in nodes:
            if not cmds.objExists(n):
                continue
            try:
                cmds.setAttr("{0}.overrideEnabled".format(n), 1)
                # displayType 2 = reference (drawn but not selectable)
                cmds.setAttr("{0}.overrideDisplayType".format(n),
                             0 if selectable else 2)
            except Exception:
                pass
