# -*- coding: utf-8 -*-
"""
GeoPicker - Replace Manager
============================
Replaces a source mesh with the simplified FBX version:

  1. Wrap everything in a Maya undo chunk so Ctrl+Z reverses it.
  2. Import the chosen FBX (not a reference — permanent replacement).
  3. Match position / rotation / scale from the original.
  4. Move the original under a hidden group "_GeoPicker_Originals"
     preserving its full sub-hierarchy and naming.
  5. Rename the new root to  <original_short_name>_new.
  6. Re-parent the new root to wherever the original lived in the DAG.

Usage (called from dock._on_panel_confirmed):
    mgr = ReplaceManager()
    new_node = mgr.replace(fbx_path, source_node)
    # returns the long name of the newly-placed mesh, or None on failure
"""

import os
import maya.cmds as cmds

_ORIGINALS_GROUP = "_GeoPicker_Originals"
_NEW_SUFFIX      = "_new"
_IMPORT_NAMESPACE = "_GeoPickerImport"


class ReplaceManager(object):

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def replace(self, fbx_path, source_node):
        """
        Replace source_node with the mesh in fbx_path.

        Args:
            fbx_path    (str): Absolute path to the chosen FBX.
            source_node (str): Long name of the original Maya transform.

        Returns:
            str or None: Long name of the new node if successful.

        The user's Maya selection is preserved across this call.  If the
        user had source_node selected, the selection is updated to point at
        the new node (so the user does not lose their selection slot).
        """
        if not os.path.isfile(fbx_path):
            cmds.warning("[GeoPicker] Replace: FBX not found: {0}".format(fbx_path))
            return None

        if not cmds.objExists(source_node):
            cmds.warning("[GeoPicker] Replace: source node gone: {0}".format(source_node))
            return None

        # Snapshot selection so FBX import / parent / rename side-effects
        # don't hijack the user's active selection.
        saved_sel = cmds.ls(selection=True, long=True) or []

        short_name = source_node.split("|")[-1]
        new_name   = short_name + _NEW_SUFFIX

        # Find original parent (None → world)
        orig_parent = self._get_parent(source_node)

        cmds.undoInfo(openChunk=True, chunkName="GeoPicker_Replace_{0}".format(short_name))
        try:
            # ---- 1. Import FBX (not as reference) ----
            ns = self._unique_namespace(_IMPORT_NAMESPACE)
            before = set(cmds.ls(long=True))
            cmds.file(
                fbx_path,
                i=True,
                type="FBX",
                ignoreVersion=True,
                mergeNamespacesOnClash=False,
                namespace=ns,
                returnNewNodes=True,
            )
            after = set(cmds.ls(long=True))
            new_nodes = list(after - before)

            # ---- 2. Find root transform of imported FBX ----
            imported_roots = [
                n for n in new_nodes
                if cmds.nodeType(n) == "transform"
                and not cmds.listRelatives(n, parent=True)
            ]
            if not imported_roots:
                # Broader search: any transform that is brand-new
                imported_roots = [n for n in new_nodes
                                  if cmds.nodeType(n) == "transform"]
            if not imported_roots:
                cmds.warning("[GeoPicker] Replace: no root found in imported FBX.")
                return None

            new_root = imported_roots[0]

            # ---- 3. Copy world transform from original ----
            t = cmds.xform(source_node, query=True, worldSpace=True, translation=True)
            r = cmds.xform(source_node, query=True, worldSpace=True, rotation=True)
            s = cmds.xform(source_node, query=True, worldSpace=True, scale=True)
            cmds.xform(new_root, worldSpace=True, translation=t)
            cmds.xform(new_root, worldSpace=True, rotation=r)
            cmds.xform(new_root, worldSpace=True, scale=s)

            # ---- 4. Remove the namespace from imported nodes ----
            try:
                cmds.namespace(removeNamespace=ns, mergeNamespaceWithRoot=True)
            except Exception:
                pass  # Non-critical

            # ---- 5. Hide original and move it to the originals group ----
            orig_grp = self._ensure_originals_group()
            cmds.setAttr("{0}.visibility".format(source_node), False)
            try:
                cmds.parent(source_node, orig_grp)
            except Exception as e:
                cmds.warning("[GeoPicker] Replace: could not parent original: {0}".format(e))

            # ---- 6. Rename new root to <original_name>_new ----
            try:
                new_root = cmds.rename(new_root, new_name)
            except Exception as e:
                cmds.warning("[GeoPicker] Replace: rename failed: {0}".format(e))

            # ---- 7. Parent new root to original's old parent ----
            # Guard against the "already a child" error that fires when FBX
            # import + namespace-merge silently places the node under the
            # correct parent already.
            try:
                cur_par_list = cmds.listRelatives(new_root, parent=True, fullPath=True) or []
                cur_par = cur_par_list[0] if cur_par_list else None
                if orig_parent and cmds.objExists(orig_parent):
                    if cur_par != orig_parent:
                        new_root = cmds.parent(new_root, orig_parent)[0]
                    # else: already in the right place — no-op
                else:
                    if cur_par is not None:
                        new_root = cmds.parent(new_root, world=True)[0]
                # Refresh to long name after any reparent
                ls_result = cmds.ls(new_root, long=True)
                if ls_result:
                    new_root = ls_result[0]
            except Exception as e:
                cmds.warning("[GeoPicker] Replace: reparent failed: {0}".format(e))
                # Still try to resolve long name even if reparent failed
                ls_result = cmds.ls(new_root, long=True)
                if ls_result:
                    new_root = ls_result[0]

            # Return long name
            result = cmds.ls(new_root, long=True)
            final_node = result[0] if result else new_root

            # ---- Restore user selection ----
            # If the user had source_node selected, swap that entry in the
            # saved selection for the newly created node — this is what they
            # would naturally expect.  All other selected nodes are restored
            # verbatim.  If the saved selection only contained nodes that no
            # longer exist, we clear instead of picking a fallback.
            try:
                src_short = source_node.split("|")[-1]
                replaced_sel = []
                for n in saved_sel:
                    if n == source_node or n.endswith("|" + src_short):
                        if final_node and cmds.objExists(final_node):
                            replaced_sel.append(final_node)
                    elif cmds.objExists(n):
                        replaced_sel.append(n)
                if replaced_sel:
                    cmds.select(replaced_sel, replace=True, noExpand=True)
                else:
                    cmds.select(clear=True)
            except Exception:
                pass

            return final_node

        except Exception as e:
            cmds.warning("[GeoPicker] Replace error: {0}".format(e))
            try:
                existing = [n for n in saved_sel if cmds.objExists(n)]
                if existing:
                    cmds.select(existing, replace=True, noExpand=True)
                else:
                    cmds.select(clear=True)
            except Exception:
                pass
            return None

        finally:
            cmds.undoInfo(closeChunk=True)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _get_parent(node):
        """Return the long name of node's parent, or None if at world level."""
        parents = cmds.listRelatives(node, parent=True, fullPath=True)
        return parents[0] if parents else None

    @staticmethod
    def _ensure_originals_group():
        """Create (or find) the hidden originals group at world level."""
        if not cmds.objExists(_ORIGINALS_GROUP):
            grp = cmds.group(empty=True, name=_ORIGINALS_GROUP, world=True)
            cmds.setAttr("{0}.visibility".format(grp), False)
            # Lock visibility so artists don't accidentally unhide it
            cmds.setAttr("{0}.visibility".format(grp), lock=True)
        return _ORIGINALS_GROUP

    @staticmethod
    def _unique_namespace(base):
        """Return a namespace string guaranteed not to already exist."""
        ns = base
        counter = 0
        while cmds.namespace(exists=ns):
            counter += 1
            ns = "{0}{1}".format(base, counter)
        return ns
