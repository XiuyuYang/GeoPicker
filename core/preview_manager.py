# -*- coding: utf-8 -*-
"""
GeoPicker - Preview Manager
============================
One persistent preview slot: exactly one DAG transform |_GeoPicker_Preview
(file reference GeoPickerPreviewRef). FBX export is flattened so the root
has mesh shapes directly underneath (no pCube1/group nesting).

- Plugin switch: unloadReference + loadReference on GeoPickerPreviewRef (same DAG name).
- FBX already contains world offset from export; preview never parents or xforms the node.
- Navigate away / queue end: hide (unload), do not delete the slot.
- Dock close: full cleanup only.
"""

import os


def _cmds():
    import maya.cmds
    return maya.cmds

from core.export_utils import PREVIEW_ROOT_NAME as _PREVIEW_TRANSFORM
_PREVIEW_NAMESPACE = ":"
_PREVIEW_REF_NAME = "GeoPickerPreviewRef"


class PreviewManager(object):

    def __init__(self):
        self._ref_node   = None
        self._ref_root   = None
        self._prev_path  = None
        self._prev_source = None
        self._hidden_src = None
        self._hidden_vis_was  = None
        self._hidden_lock_was = None

    def preview(self, fbx_path, source_node):
        """Load/swap preview FBX and select |_GeoPicker_Preview for wireframe."""
        self._preview_internal(fbx_path, source_node)

    def hide(self):
        """Unload preview and restore source visibility; keep the preview slot."""
        saved_sel = _cmds().ls(selection=True, long=True) or []
        try:
            self._hide_internal()
        finally:
            self._restore_selection(saved_sel)

    def clear(self):
        """Full remove — dock close / emergency only."""
        saved_sel = _cmds().ls(selection=True, long=True) or []
        try:
            self._hide_internal()
            self._remove_all_preview_references()
            self._reset_state()
        finally:
            self._restore_selection(saved_sel)

    def cleanup_scene(self):
        """Launch / reset: drop duplicate refs only, keep one slot if possible."""
        refs = self._collect_preview_reference_nodes()
        if len(refs) > 1:
            keep = refs[0]
            self._remove_duplicate_preview_references(keep=keep)
        self._unwrap_legacy_preview_namespace()

    def take_preview_mesh_for_replace(self, fbx_path):
        """
        Duplicate the live preview mesh for permanent replace.
        Unloads the file reference so the preview slot can load the next FBX.
        Returns long name of duplicated root, or None.
        """
        ref_node = self._resolve_ref_node()
        if not ref_node:
            return None
        if not PreviewManager._reference_points_to(ref_node, fbx_path):
            return None

        self._ensure_reference_loaded(ref_node)
        ref_root = self._resolve_preview_dag_root()
        if not ref_root or not _cmds().objExists(ref_root):
            return None

        try:
            dup = _cmds().duplicate(
                ref_root, returnRootsOnly=True, renameChildren=True
            )
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Replace: duplicate preview failed: {0}".format(e)
            )
            return None
        if not dup:
            return None

        new_root = dup[0]
        leaf = new_root.split("|")[-1].split(":")[-1]
        if PreviewManager._is_preview_transform_name(leaf):
            renamed = None
            for candidate in (
                "GeoPickerReplaceMesh",
                "GeoPickerReplaceMesh_tmp",
                "GeoPickerReplaceMesh_{0}".format(int(os.getpid()) % 100000),
            ):
                try:
                    renamed = _cmds().rename(new_root, candidate)
                    break
                except Exception:
                    continue
            if not renamed:
                try:
                    _cmds().delete(new_root)
                except Exception:
                    pass
                _cmds().warning(
                    "[GeoPicker] Replace: could not rename duplicated preview"
                )
                return None
            new_root = renamed
        # Source was hidden for preview; keep it hidden for replace finalize.
        # Tracking is cleared so remove_preview does not restore visibility early.
        self.discard_hidden_source_tracking()
        self.remove_preview_after_replace()
        return new_root

    def discard_hidden_source_tracking(self):
        """Clear preview hide state without changing scene visibility."""
        self._hidden_src      = None
        self._hidden_vis_was  = None
        self._hidden_lock_was = None

    def purge_preview_slot(self):
        """Unload/remove preview reference and delete |_GeoPicker_Preview DAG."""
        self.remove_preview_after_replace()
        for ref_name in ("GeoPickerPreviewRef", "GeoPickerPreviewRefRN"):
            if not _cmds().objExists(ref_name):
                continue
            try:
                if _cmds().nodeType(ref_name) != "reference":
                    continue
            except Exception:
                continue
            PreviewManager._remove_reference_node(ref_name)
        for node in _cmds().ls("|_GeoPicker_Preview", long=True) or []:
            try:
                _cmds().delete(node)
            except Exception:
                pass

    def remove_preview_after_replace(self):
        """
        After double-click replace: unload + remove reference and delete
        |_GeoPicker_Preview from the scene.
        """
        self.discard_hidden_source_tracking()
        for ref_node in self._collect_preview_reference_nodes():
            PreviewManager._remove_reference_node(ref_node)
        self._remove_stale_preview_transforms(None)
        for node in (_cmds().ls(_PREVIEW_TRANSFORM + "*", long=True) or []):
            if not node or not _cmds().objExists(node):
                continue
            try:
                if _cmds().nodeType(node) != "transform":
                    continue
            except Exception:
                continue
            try:
                if _cmds().referenceQuery(node, isNodeReferenced=True):
                    continue
            except Exception:
                pass
            leaf = node.split("|")[-1].split(":")[-1]
            if leaf == "GeoPickerReplaceMesh":
                continue
            try:
                _cmds().delete(node)
            except Exception:
                pass
        PreviewManager._cleanup_orphan_preview_shaders()
        self._reset_state()

    # ------------------------------------------------------------------
    # Preview load / swap
    # ------------------------------------------------------------------

    def _preview_internal(self, fbx_path, source_node):
        if not os.path.isfile(fbx_path):
            _cmds().warning(
                "[GeoPicker] Preview: FBX not found: {0}".format(fbx_path)
            )
            return

        ref_node = self._resolve_ref_node()
        self._restore_source_visibility()

        if ref_node:
            self._ensure_reference_loaded(ref_node)
            if self._needs_reference_reload(fbx_path, source_node):
                self._swap_reference(fbx_path, source_node, ref_node)
            else:
                self._ref_node = ref_node
                self._ref_root = self._resolve_preview_dag_root()
                self._finish_preview_setup(source_node)
        else:
            self._create_reference(fbx_path, source_node)

    @staticmethod
    def _norm_fbx_path(path):
        if not path:
            return ""
        return os.path.normcase(os.path.normpath(path))

    def _needs_reference_reload(self, fbx_path, source_node):
        """True when the preview ref must load a different mesh or FBX file."""
        if not self._prev_path and not self._prev_source:
            return True
        if self._prev_source != source_node:
            return True
        return self._norm_fbx_path(self._prev_path) != self._norm_fbx_path(
            fbx_path
        )

    def _create_reference(self, fbx_path, source_node):
        """Create the single preview reference (first use only)."""
        existing = self._collect_preview_reference_nodes()
        if len(existing) == 1:
            self._swap_reference(fbx_path, source_node, existing[0])
            return
        if len(existing) > 1:
            keep = existing[0]
            self._remove_duplicate_preview_references(keep=keep)
            self._swap_reference(fbx_path, source_node, keep)
            return

        kwargs = dict(
            reference=True,
            namespace=_PREVIEW_NAMESPACE,
            groupReference=False,
            mergeNamespacesOnClash=False,
            returnNewNodes=True,
            ignoreVersion=True,
        )
        try:
            ref_nodes = _cmds().file(
                fbx_path, referenceNode=_PREVIEW_REF_NAME, **kwargs
            )
        except Exception:
            ref_nodes = _cmds().file(fbx_path, **kwargs)

        ref_node = None
        for n in (ref_nodes or []):
            if _cmds().nodeType(n) == "reference":
                ref_node = n
                break
        if not ref_node:
            ref_node = self._resolve_ref_node()
        if not ref_node:
            _cmds().warning("[GeoPicker] Preview: could not create reference.")
            return

        self._ref_node = ref_node
        self._enforce_canonical_preview_root(ref_node)
        self._remove_stale_preview_transforms(ref_node)
        self._ref_root = self._resolve_preview_dag_root()
        if not self._ref_root:
            _cmds().warning(
                "[GeoPicker] Preview: no _GeoPicker_Preview in FBX."
            )
            return

        self._prev_path = fbx_path
        self._prev_source = source_node
        self._finish_preview_setup(source_node)

    def _swap_reference(self, fbx_path, source_node, ref_node):
        """Unload then load the same reference — reuse |_GeoPicker_Preview slot."""
        self._remove_stale_preview_transforms(ref_node)
        try:
            _cmds().file(unloadReference=ref_node)
        except Exception:
            pass
        self._remove_stale_preview_transforms(ref_node)
        try:
            _cmds().file(
                fbx_path,
                loadReference=ref_node,
                ignoreVersion=True,
                prompt=False,
            )
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Preview: loadReference failed: {0}".format(e)
            )
            return

        self._ref_node = self._resolve_ref_node() or ref_node
        self._enforce_canonical_preview_root(self._ref_node)
        self._remove_stale_preview_transforms(self._ref_node)
        self._ref_root = self._resolve_preview_dag_root()
        if not self._ref_root:
            _cmds().warning(
                "[GeoPicker] Preview: _GeoPicker_Preview missing after swap."
            )
            return

        self._prev_path = fbx_path
        self._prev_source = source_node
        self._finish_preview_setup(source_node)

    def _finish_preview_setup(self, source_node):
        if not self._ref_root or not _cmds().objExists(self._ref_root):
            return
        self._set_preview_visibility(self._ref_root, True)
        # World pose is baked into FBX at export; never parent/xform the preview node.
        self._apply_cyan_shader(self._ref_root)
        self._clear_preview_override(self._ref_root)
        self._hide_source(source_node)
        self._select_preview_root()

    def _select_preview_root(self):
        """Select preview transform so wireframe is visible in the viewport."""
        root = self._ref_root
        if not root or not _cmds().objExists(root):
            root = self._resolve_preview_dag_root()
            if root:
                self._ref_root = root
        if not root or not _cmds().objExists(root):
            return
        try:
            _cmds().select(root, replace=True, noExpand=True)
        except Exception:
            pass

    def _remove_stale_preview_transforms(self, keep_ref_node=None):
        """Delete orphan _GeoPicker_Preview* transforms outside the active ref."""
        allowed = set()
        if keep_ref_node and _cmds().objExists(keep_ref_node):
            try:
                allowed = set(
                    _cmds().referenceQuery(
                        keep_ref_node, nodes=True, dagPath=True
                    ) or []
                )
            except Exception:
                pass
        for node in (_cmds().ls(_PREVIEW_TRANSFORM + "*", long=True) or []):
            if not node or not _cmds().objExists(node):
                continue
            try:
                if _cmds().nodeType(node) != "transform":
                    continue
            except Exception:
                continue
            if node in allowed:
                continue
            try:
                if keep_ref_node and _cmds().referenceQuery(
                    node, isNodeReferenced=True
                ):
                    refn = _cmds().referenceQuery(node, referenceNode=True)
                    if refn == keep_ref_node:
                        continue
            except Exception:
                pass
            try:
                _cmds().delete(node)
            except Exception:
                pass

    def _enforce_canonical_preview_root(self, ref_node):
        """Keep the preview DAG name exactly _GeoPicker_Preview (not ...1)."""
        if not ref_node:
            return
        try:
            nodes = _cmds().referenceQuery(
                ref_node, nodes=True, dagPath=True
            ) or []
        except Exception:
            return
        targets = []
        for n in nodes:
            if not n or not _cmds().objExists(n):
                continue
            try:
                if _cmds().nodeType(n) != "transform":
                    continue
            except Exception:
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if PreviewManager._is_preview_transform_name(leaf):
                targets.append(n)
        if not targets:
            return
        primary = sorted(targets, key=lambda p: p.count("|"))[0]
        leaf = primary.split("|")[-1].split(":")[-1]
        if leaf == _PREVIEW_TRANSFORM:
            self._ref_root = primary
            return
        try:
            short_parent = primary.rsplit("|", 1)[0]
            if short_parent and short_parent != primary:
                new_path = _cmds().rename(
                    primary, "{0}|{1}".format(short_parent, _PREVIEW_TRANSFORM)
                )
            else:
                new_path = _cmds().rename(primary, _PREVIEW_TRANSFORM)
            self._ref_root = new_path
        except Exception:
            try:
                self._ref_root = _cmds().rename(primary, _PREVIEW_TRANSFORM)
            except Exception:
                self._ref_root = primary
        for extra in targets:
            if extra != self._ref_root and _cmds().objExists(extra):
                try:
                    _cmds().delete(extra)
                except Exception:
                    pass

    def _hide_internal(self):
        self._restore_source_visibility()
        ref_node = self._resolve_ref_node()
        if ref_node and _cmds().objExists(ref_node):
            root = self._resolve_preview_dag_root()
            if root:
                self._set_preview_visibility(root, False)
            try:
                _cmds().file(unloadReference=ref_node)
            except Exception:
                pass
        self._ref_root = None
        self._ref_node = None
        self._prev_path = None
        self._prev_source = None

    @staticmethod
    def _ensure_reference_loaded(ref_node):
        if not ref_node or not _cmds().objExists(ref_node):
            return
        try:
            loaded = _cmds().referenceQuery(ref_node, isLoaded=True)
            if not loaded:
                _cmds().file(loadReference=ref_node)
        except Exception:
            try:
                _cmds().file(loadReference=ref_node)
            except Exception:
                pass

    @staticmethod
    def _set_preview_visibility(root, visible):
        if not root or not _cmds().objExists(root):
            return
        attr = "{0}.visibility".format(root)
        try:
            _cmds().setAttr(attr, bool(visible))
        except Exception:
            pass
        for child in (
            _cmds().listRelatives(root, allDescendents=True, fullPath=True) or []
        ):
            try:
                _cmds().setAttr("{0}.visibility".format(child), bool(visible))
            except Exception:
                pass

    # ------------------------------------------------------------------
    # Reference discovery
    # ------------------------------------------------------------------

    def _collect_preview_reference_nodes(self):
        found = []
        for r in (_cmds().ls(type="reference") or []):
            short = r.split("|")[-1]
            if short in ("shared", "_shared"):
                continue
            has_preview = False
            try:
                nodes = _cmds().referenceQuery(
                    r, nodes=True, dagPath=True
                ) or []
                for n in nodes:
                    if not n:
                        continue
                    leaf = n.split("|")[-1].split(":")[-1]
                    if PreviewManager._is_preview_transform_name(leaf):
                        has_preview = True
                        break
            except Exception:
                pass
            if not has_preview and self._is_geopicker_preview_reference(short):
                has_preview = True
            if has_preview:
                found.append(r)
        return found

    def _remove_all_preview_references(self):
        for r in self._collect_preview_reference_nodes():
            PreviewManager._remove_reference_node(r)
        self._reset_state()

    def _remove_duplicate_preview_references(self, keep=None):
        for r in self._collect_preview_reference_nodes():
            if keep and r == keep:
                continue
            PreviewManager._remove_reference_node(r)

    @staticmethod
    def _reference_points_to(ref_node, fbx_path):
        if not ref_node or not fbx_path:
            return False
        try:
            loaded = _cmds().referenceQuery(
                ref_node, filename=True, withoutCopyNumber=True
            )
        except Exception:
            try:
                loaded = _cmds().referenceQuery(ref_node, filename=True)
            except Exception:
                return False
        if not loaded:
            return False
        return (
            os.path.normcase(os.path.normpath(loaded))
            == os.path.normcase(os.path.normpath(fbx_path))
        )

    @staticmethod
    def _remove_reference_node(ref_node):
        if not ref_node or not _cmds().objExists(ref_node):
            return
        try:
            _cmds().file(unloadReference=ref_node)
        except Exception:
            pass
        try:
            _cmds().file(ref_node, removeReference=True)
        except Exception:
            pass
        if _cmds().objExists(ref_node):
            try:
                if _cmds().nodeType(ref_node) == "reference":
                    _cmds().lockNode(ref_node, lock=False)
                    _cmds().delete(ref_node)
            except Exception:
                pass

    def _resolve_ref_node(self):
        if self._ref_node and _cmds().objExists(self._ref_node):
            if _cmds().nodeType(self._ref_node) == "reference":
                return self._ref_node

        refs = self._collect_preview_reference_nodes()
        if len(refs) == 1:
            return refs[0]
        if len(refs) > 1:
            keep = refs[0]
            self._remove_duplicate_preview_references(keep=keep)
            return keep

        for name in (_PREVIEW_REF_NAME, _PREVIEW_REF_NAME + "RN"):
            if _cmds().objExists(name) and _cmds().nodeType(name) == "reference":
                return name
        return None

    def _resolve_preview_dag_root(self):
        ref_node = self._resolve_ref_node()
        if not ref_node:
            for node in (_cmds().ls(_PREVIEW_TRANSFORM, long=True) or []):
                if _cmds().nodeType(node) == "transform":
                    return node
            return None

        self._ensure_reference_loaded(ref_node)
        try:
            nodes = _cmds().referenceQuery(
                ref_node, nodes=True, dagPath=True
            ) or []
        except Exception:
            try:
                nodes = _cmds().referenceQuery(ref_node, nodes=True) or []
            except Exception:
                nodes = []

        matches = []
        for n in nodes:
            if not n or not _cmds().objExists(n):
                continue
            try:
                if _cmds().nodeType(n) != "transform":
                    continue
            except Exception:
                continue
            leaf = n.split("|")[-1].split(":")[-1]
            if PreviewManager._is_preview_transform_name(leaf):
                matches.append(n)

        if not matches:
            for node in (_cmds().ls(_PREVIEW_TRANSFORM, long=True) or []):
                if _cmds().nodeType(node) == "transform":
                    return node
            return None

        for n in matches:
            leaf = n.split("|")[-1].split(":")[-1]
            if leaf == _PREVIEW_TRANSFORM:
                return n

        def _depth(path):
            return path.count("|")

        matches.sort(key=_depth)
        return matches[0]

    def _unwrap_legacy_preview_namespace(self):
        legacy_roots = ("GeoPickerPrev", "GeoPickerPreview")
        for ns_name in legacy_roots:
            if not _cmds().namespace(exists=ns_name):
                continue
            try:
                _cmds().namespace(setNamespace=":")
                if _cmds().namespace(exists=ns_name):
                    _cmds().namespace(
                        removeNamespace=ns_name,
                        mergeNamespaceWithRoot=True,
                    )
            except Exception:
                pass

    def _reset_state(self):
        self._ref_node  = None
        self._ref_root  = None
        self._prev_path = None
        self._prev_source = None

    @staticmethod
    def _is_preview_transform_name(leaf):
        """Only the canonical preview root — not pCube1 children under it."""
        if not leaf:
            return False
        if leaf == _PREVIEW_TRANSFORM:
            return True
        # Maya duplicate suffix when name collides in scene (not in FBX).
        if leaf.startswith(_PREVIEW_TRANSFORM) and leaf[len(_PREVIEW_TRANSFORM):].isdigit():
            return True
        return False

    @staticmethod
    def _is_geopicker_preview_reference(short_name):
        if not short_name:
            return False
        if short_name == _PREVIEW_REF_NAME:
            return True
        if "GeoPickerPreview" in short_name or "GeoPickerPrev" in short_name:
            return True
        return False

    @staticmethod
    def _cleanup_orphan_preview_shaders():
        keep = ("_GeoPickerPreviewShader", "_GeoPickerPreviewSG")
        for node in (_cmds().ls("_GeoPickerPreview*", long=True) or []):
            short = node.split("|")[-1]
            if short in keep:
                continue
            if short.startswith("_GeoPickerPreview"):
                try:
                    _cmds().delete(node)
                except Exception:
                    pass

    # ------------------------------------------------------------------
    # Source visibility / xform
    # ------------------------------------------------------------------

    def _hide_source(self, source_node):
        if not source_node or not _cmds().objExists(source_node):
            return
        attr = "{0}.visibility".format(source_node)
        try:
            self._hidden_lock_was = bool(_cmds().getAttr(attr, lock=True))
            self._hidden_vis_was  = bool(_cmds().getAttr(attr))
            if self._hidden_lock_was:
                _cmds().setAttr(attr, lock=False)
            _cmds().setAttr(attr, False)
            if self._hidden_lock_was:
                _cmds().setAttr(attr, lock=True)
            self._hidden_src = source_node
        except Exception as e:
            _cmds().warning(
                "[GeoPicker] Preview: could not hide source {0}: {1}".format(
                    source_node, e
                )
            )

    def _restore_source_visibility(self):
        if not self._hidden_src:
            return
        attr = "{0}.visibility".format(self._hidden_src)
        try:
            if _cmds().objExists(self._hidden_src):
                if self._hidden_lock_was:
                    _cmds().setAttr(attr, lock=False)
                if self._hidden_vis_was is not None:
                    _cmds().setAttr(attr, bool(self._hidden_vis_was))
                if self._hidden_lock_was:
                    _cmds().setAttr(attr, lock=True)
        except Exception:
            pass
        finally:
            self._hidden_src      = None
            self._hidden_vis_was  = None
            self._hidden_lock_was = None

    @staticmethod
    def _restore_selection(saved_sel):
        try:
            existing = [n for n in saved_sel if _cmds().objExists(n)]
            if existing:
                _cmds().select(existing, replace=True, noExpand=True)
            else:
                _cmds().select(clear=True)
        except Exception:
            pass

    @staticmethod
    def _apply_cyan_shader(root):
        shader_name = "_GeoPickerPreviewShader"
        sg_name     = "_GeoPickerPreviewSG"

        if not _cmds().objExists(shader_name):
            shader = _cmds().shadingNode(
                "lambert", asShader=True, name=shader_name
            )
            sg = _cmds().sets(
                renderable=True,
                noSurfaceShader=True,
                empty=True,
                name=sg_name,
            )
            _cmds().connectAttr(
                "{0}.outColor".format(shader),
                "{0}.surfaceShader".format(sg),
                force=True,
            )
            _cmds().setAttr(
                "{0}.color".format(shader), 0.30, 0.62, 0.95, type="double3"
            )
        else:
            sg = sg_name

        meshes = _cmds().listRelatives(
            root, allDescendents=True, type="mesh", fullPath=True
        ) or []
        for mesh in meshes:
            try:
                _cmds().sets(mesh, edit=True, forceElement=sg)
            except Exception:
                pass

    @staticmethod
    def _clear_preview_override(root):
        """Preview is normal selectable geometry (no reference/template override)."""
        nodes = [root] + (
            _cmds().listRelatives(root, allDescendents=True, fullPath=True) or []
        )
        for n in nodes:
            if not _cmds().objExists(n):
                continue
            try:
                _cmds().setAttr("{0}.overrideEnabled".format(n), 0)
            except Exception:
                pass
