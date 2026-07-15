# -*- coding: utf-8 -*-
"""
GeoPicker - Replace Manager
============================
Replaces a source mesh with the simplified FBX version:

  1. Wrap everything in a Maya undo chunk so Ctrl+Z reverses it.
  2. Promote the live preview reference when it matches the chosen FBX,
     otherwise import the FBX (not as a reference).
  3. Match position / rotation / scale from the original.
  4. Move the original under a hidden group "_GeoPicker_Originals"
     preserving its full sub-hierarchy and naming.
  5. Rename the new root to  <original_short_name>_new.
  6. Re-parent the new root to wherever the original lived in the DAG.
"""

import os

_ORIGINALS_GROUP = "_GeoPicker_Originals"
_NEW_SUFFIX      = "_new"
_IMPORT_NAMESPACE = "_GeoPickerImport"
from core.export_utils import PREVIEW_ROOT_NAME as _PREVIEW_TRANSFORM
_PREVIEW_REF_NAMES = ("GeoPickerPreviewRef", "GeoPickerPreviewRefRN")


def _cmds():
    import maya.cmds
    return maya.cmds


class ReplaceManager(object):

    def __init__(self, preview_mgr=None):
        # Prefer the dock's PreviewManager so hidden-source tracking is shared.
        self._preview_mgr = preview_mgr

    def set_preview_manager(self, preview_mgr):
        self._preview_mgr = preview_mgr

    def _pm(self):
        if self._preview_mgr is not None:
            return self._preview_mgr
        from core.preview_manager import PreviewManager
        return PreviewManager()

    def replace(self, fbx_path, source_node):
        if not os.path.isfile(fbx_path):
            _cmds().warning(
                "[GeoPicker] Replace: FBX not found: {0}".format(fbx_path)
            )
            return None

        if not _cmds().objExists(source_node):
            short = source_node.split("|")[-1]
            alts = _cmds().ls(short, long=True) or []
            if len(alts) == 1:
                source_node = alts[0]
            else:
                _cmds().warning(
                    "[GeoPicker] Replace: source node gone or ambiguous: {0}".format(
                        source_node
                    )
                )
                return None

        saved_sel = _cmds().ls(selection=True, long=True) or []
        short_name = source_node.split("|")[-1]
        # If the source already ends with _new (artist naming), keep that name
        # for the replacement instead of producing foo_new_new.
        if short_name.endswith(_NEW_SUFFIX):
            new_name = short_name
        else:
            new_name = short_name + _NEW_SUFFIX
        orig_parent = self._get_parent(source_node)
        pm = self._pm()

        _cmds().undoInfo(
            openChunk=True, chunkName="GeoPicker_Replace_{0}".format(short_name)
        )
        try:
            new_root = None
            try:
                new_root = pm.take_preview_mesh_for_replace(fbx_path)
            except Exception as e:
                _cmds().warning(
                    "[GeoPicker] Replace: take preview failed: {0}".format(e)
                )
                new_root = None

            if not new_root:
                # Restore source visibility before discarding the preview slot.
                try:
                    pm._restore_source_visibility()
                except Exception:
                    pass
                try:
                    pm.remove_preview_after_replace()
                except Exception:
                    pass
                new_root = self._import_fbx_root(fbx_path)

            if not new_root:
                _cmds().warning(
                    "[GeoPicker] Replace: no root found in imported FBX."
                )
                try:
                    pm._restore_source_visibility()
                except Exception:
                    pass
                self._restore_selection_after_replace(saved_sel, source_node, None)
                return None

            final_node = self._finalize_replacement(
                new_root, source_node, new_name, orig_parent
            )
            try:
                pm.remove_preview_after_replace()
            except Exception:
                pass
            self._restore_selection_after_replace(
                saved_sel, source_node, final_node
            )
            return final_node

        except Exception as e:
            _cmds().warning("[GeoPicker] Replace error: {0}".format(e))
            try:
                pm._restore_source_visibility()
            except Exception:
                pass
            self._restore_selection_after_replace(saved_sel, source_node, None)
            return None

        finally:
            _cmds().undoInfo(closeChunk=True)

    # ------------------------------------------------------------------
    # Promote preview / import
    # ------------------------------------------------------------------

    @staticmethod
    def _resolve_preview_ref_node():
        for name in _PREVIEW_REF_NAMES:
            if _cmds().objExists(name) and _cmds().nodeType(name) == "reference":
                return name
        return None

    @staticmethod
    def _restore_selection_after_replace(saved_sel, source_node, final_node):
        """Restore selection without viewFit (no camera jump)."""
        try:
            src_short = source_node.split("|")[-1]
            replaced_sel = []
            for n in saved_sel:
                if n == source_node or n.endswith("|" + src_short):
                    if final_node and _cmds().objExists(final_node):
                        replaced_sel.append(final_node)
                elif _cmds().objExists(n):
                    replaced_sel.append(n)
            if replaced_sel:
                _cmds().select(replaced_sel, replace=True, noExpand=True)
        except Exception:
            pass

    def _import_fbx_root(self, fbx_path):
        ns = self._unique_namespace(_IMPORT_NAMESPACE)
        before = set(_cmds().ls(long=True))
        _cmds().file(
            fbx_path,
            i=True,
            type="FBX export",
            ignoreVersion=True,
            mergeNamespacesOnClash=False,
            namespace=ns,
            reference=False,
            returnNewNodes=True,
        )
        after = set(_cmds().ls(long=True))
        new_nodes = list(after - before)
        roots = self._find_imported_roots(ns, before, new_nodes)
        if not roots:
            return None
        return roots[0]

    # ------------------------------------------------------------------
    # Finalize placement
    # ------------------------------------------------------------------

    def _finalize_replacement(self, new_root, source_node, new_name, orig_parent):
        # World pose is baked into FBX; only reparent/rename/shade here.
        orig_grp = self._ensure_originals_group()
        _cmds().setAttr("{0}.visibility".format(source_node), False)
        try:
            _cmds().parent(source_node, orig_grp)
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: could not parent original: {0}".format(e)
            )

        try:
            new_root = _cmds().rename(new_root, new_name)
        except Exception as e:
            _cmds().warning("[GeoPicker] Replace: rename failed: {0}".format(e))

        self._assign_default_lambert(new_root)
        ReplaceManager._ensure_node_visible(new_root)

        try:
            cur_par_list = (
                _cmds().listRelatives(new_root, parent=True, fullPath=True) or []
            )
            cur_par = cur_par_list[0] if cur_par_list else None
            if orig_parent and _cmds().objExists(orig_parent):
                if cur_par != orig_parent:
                    new_root = _cmds().parent(new_root, orig_parent)[0]
            else:
                if cur_par is not None:
                    new_root = _cmds().parent(new_root, world=True)[0]
            ls_result = _cmds().ls(new_root, long=True)
            if ls_result:
                new_root = ls_result[0]
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: reparent failed: {0}".format(e)
            )
            ls_result = _cmds().ls(new_root, long=True)
            if ls_result:
                new_root = ls_result[0]

        result = _cmds().ls(new_root, long=True)
        return result[0] if result else new_root

    @staticmethod
    def _ensure_node_visible(node):
        if not node or not _cmds().objExists(node):
            return
        nodes = [node] + (
            _cmds().listRelatives(node, allDescendents=True, fullPath=True) or []
        )
        for n in nodes:
            if not _cmds().objExists(n):
                continue
            attr = "{0}.visibility".format(n)
            try:
                if _cmds().getAttr(attr, lock=True):
                    _cmds().setAttr(attr, lock=False)
                _cmds().setAttr(attr, True)
            except Exception:
                pass

    @staticmethod
    def _assign_default_lambert(root):
        """Use Maya default lambert1 via initialShadingGroup (not preview cyan)."""
        if not root or not _cmds().objExists(root):
            return
        sg = "initialShadingGroup"
        if not _cmds().objExists(sg):
            sg = "lambert1SG"
        meshes = (
            _cmds().listRelatives(root, allDescendents=True, type="mesh", fullPath=True)
            or []
        )
        for mesh in meshes:
            try:
                _cmds().sets(mesh, edit=True, forceElement=sg)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Root discovery
    # ------------------------------------------------------------------

    @staticmethod
    def _find_preview_transform_roots():
        roots = []
        for node in (_cmds().ls(_PREVIEW_TRANSFORM, long=True) or []):
            if not _cmds().objExists(node):
                continue
            if _cmds().nodeType(node) != "transform":
                continue
            try:
                if _cmds().referenceQuery(node, isNodeReferenced=True):
                    continue
            except Exception:
                pass
            roots.append(node)
        return roots

    @staticmethod
    def _find_imported_roots(namespace, before_set, new_nodes):
        prefer = _PREVIEW_TRANSFORM

        fresh = []
        for n in new_nodes:
            if not n or not _cmds().objExists(n):
                continue
            if _cmds().nodeType(n) != "transform":
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if leaf == prefer or leaf.startswith(prefer):
                try:
                    if _cmds().referenceQuery(n, isNodeReferenced=True):
                        continue
                except Exception:
                    pass
                fresh.append(n)
        if fresh:
            return fresh

        for n in new_nodes:
            if not n or not _cmds().objExists(n):
                continue
            if _cmds().nodeType(n) != "transform":
                continue
            if not (_cmds().listRelatives(n, parent=True) or []):
                try:
                    if _cmds().referenceQuery(n, isNodeReferenced=True):
                        continue
                except Exception:
                    pass
                fresh.append(n)
        if fresh:
            return fresh

        if namespace:
            try:
                ns_roots = _cmds().ls(
                    "{0}:*".format(namespace), assemblies=True, long=True
                ) or []
                ns_roots = [
                    n for n in ns_roots
                    if _cmds().nodeType(n) == "transform"
                ]
                if ns_roots:
                    return ns_roots
            except Exception:
                pass

        candidates = []
        if namespace:
            candidates.extend(
                _cmds().ls("{0}:{1}".format(namespace, prefer), long=True) or []
            )
        candidates.extend(_cmds().ls(prefer, long=True) or [])
        roots = []
        for node in candidates:
            if node in before_set:
                continue
            if not _cmds().objExists(node):
                continue
            if _cmds().nodeType(node) != "transform":
                continue
            try:
                if _cmds().referenceQuery(node, isNodeReferenced=True):
                    continue
            except Exception:
                pass
            roots.append(node)
        return roots

    @staticmethod
    def _ensure_at_world(node):
        if not node or not _cmds().objExists(node):
            return node
        if not (_cmds().listRelatives(node, parent=True) or []):
            return node
        try:
            moved = _cmds().parent(node, world=True)
            if moved:
                return moved[0]
        except Exception:
            pass
        return node

    # ------------------------------------------------------------------
    # Misc
    # ------------------------------------------------------------------

    @staticmethod
    def _get_parent(node):
        parents = _cmds().listRelatives(node, parent=True, fullPath=True)
        return parents[0] if parents else None

    @staticmethod
    def _ensure_originals_group():
        if not _cmds().objExists(_ORIGINALS_GROUP):
            grp = _cmds().group(empty=True, name=_ORIGINALS_GROUP, world=True)
            _cmds().setAttr("{0}.visibility".format(grp), False)
            _cmds().setAttr("{0}.visibility".format(grp), lock=True)
        return _ORIGINALS_GROUP

    @staticmethod
    def _unique_namespace(base):
        ns = base
        counter = 0
        while _cmds().namespace(exists=ns):
            counter += 1
            ns = "{0}{1}".format(base, counter)
        return ns
