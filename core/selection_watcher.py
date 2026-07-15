# -*- coding: utf-8 -*-
"""
GeoPicker - Selection Watcher
==============================
Monitors Maya's selection via scriptJob.
Builds an ordered batch list of mesh transform nodes.

Batch ordering follows the Maya Outliner (top-to-bottom DAG order) by using
a depth-first recursive traversal through listRelatives(children=True) rather
than listRelatives(allDescendents=True), which does not guarantee DAG order.
"""

class SelectionWatcher(object):
    """
    Listens for Maya selection changes and calls on_change_cb
    with (batch_list, status_msg) each time selection updates.

    batch_list = [{"long_name": str, "short_name": str}, ...]
    """

    def __init__(self, on_change_cb):
        self._cb = on_change_cb
        self._job_id = None
        self._batch_list = []

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self):
        """Register the Maya scriptJob."""
        import maya.cmds as cmds
        if self._job_id is not None:
            return
        self._job_id = cmds.scriptJob(
            event=["SelectionChanged", self._on_selection_changed],
            protected=False,
        )

    def stop(self):
        """Unregister the Maya scriptJob."""
        import maya.cmds as cmds
        if self._job_id is not None:
            try:
                if cmds.scriptJob(exists=self._job_id):
                    cmds.scriptJob(kill=self._job_id, force=True)
            except Exception:
                pass
            self._job_id = None

    def refresh(self):
        """Force a re-evaluation of the current selection."""
        self._on_selection_changed()

    @property
    def batch_list(self):
        return list(self._batch_list)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _on_selection_changed(self):
        """Handle selection change event."""
        self._batch_list, msg = self._build_batch()
        self._cb(self._batch_list, msg)

    def _build_batch(self):
        """
        Collect all mesh transforms from the current Maya selection,
        preserving the Outliner top-to-bottom (DAG) order.

        Rules:
          - If a selected node IS a mesh transform → include it directly.
          - If a selected node is a group → recursively collect descendant
            mesh transforms in DAG (child) order matching the Outliner.
        Returns (list_of_dicts, status_msg).
        """
        import maya.cmds as cmds
        sel = cmds.ls(selection=True, long=True) or []

        if not sel:
            return [], u"请在 Maya 中选择模型"

        # If EVERY selected node is a GeoPicker-internal node (preview ref,
        # originals group, etc.) treat this as an "internal" selection and
        # preserve the existing batch list unchanged.  This avoids clearing
        # the batch when the preview reference is programmatically selected.
        non_internal = [
            n for n in sel
            if "_GeoPickerPreview" not in n and "_GeoPicker_" not in n
        ]
        if not non_internal and self._batch_list:
            return list(self._batch_list), u""  # empty msg = don't update status

        seen = set()
        mesh_nodes = []

        for node in sel:
            # Skip GeoPicker internal nodes at the top-selection level too.
            if "_GeoPickerPreview" in node or "_GeoPicker_" in node:
                continue
            if node.split("|")[-1] == "_GeoPicker_Preview":
                continue
            self._collect_meshes_dag_order(node, seen, mesh_nodes)

        if not mesh_nodes:
            return [], u"选中节点不含可处理的 mesh，请重新选择"

        batch = [
            {
                "long_name":  n,
                "short_name": n.split("|")[-1],
            }
            for n in mesh_nodes
        ]

        if len(batch) == 1:
            msg = u"已选择 1 个模型"
        else:
            msg = u"已选择 {0} 个模型".format(len(batch))

        return batch, msg

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _collect_meshes_dag_order(self, node, seen, result):
        """
        Recursively collect mesh-transform nodes under `node` in Outliner
        (DAG child) order: depth-first, following listRelatives(children=True)
        which returns children in the order they appear in the DAG.

        - If `node` itself is a mesh transform → add it and stop.
        - Otherwise recurse into its direct children in order.
        - GeoPicker internal nodes are always skipped.
        """
        import maya.cmds as cmds

        if "_GeoPickerPreview" in node or "_GeoPicker_" in node:
            return
        if node.split("|")[-1] == "_GeoPicker_Preview":
            return

        # Is this node a mesh shape? Promote to its transform.
        try:
            if cmds.nodeType(node) == "mesh":
                parents = cmds.listRelatives(node, parent=True, fullPath=True) or []
                if parents:
                    self._collect_meshes_dag_order(parents[0], seen, result)
                return
        except Exception:
            pass

        # Is this node a visible mesh transform?
        shapes = cmds.listRelatives(
            node, shapes=True, type="mesh", fullPath=True
        ) or []
        shapes = [
            s for s in shapes
            if not cmds.getAttr("{0}.intermediateObject".format(s))
        ]
        if shapes:
            if node not in seen:
                seen.add(node)
                result.append(node)
            return

        # Not a mesh — recurse into children in DAG order
        children = cmds.listRelatives(
            node, children=True, type="transform", fullPath=True
        ) or []
        for child in children:
            self._collect_meshes_dag_order(child, seen, result)
