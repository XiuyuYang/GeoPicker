# -*- coding: utf-8 -*-
"""Shared mesh export helpers for plugin FBX output."""


def freeze_source_for_external_tool(source_node):
    """
    Duplicate source_node, bake world transform into vertices (freeze),
    return temp root for export to Houdini / other tools.
    Caller must delete the returned node when done.
    """
    import maya.cmds as cmds

    if not source_node or not cmds.objExists(source_node):
        return None
    dupes = cmds.duplicate(source_node, returnRootsOnly=True)
    if not dupes:
        return None
    return freeze_root_at_source_world(dupes[0], source_node)


def freeze_root_at_source_world(root, source_node):
    """
    Bake source_node world pose into mesh vertices; leave root at origin.
    Preview/replace should NOT apply xform again after this.
    """
    import maya.cmds as cmds

    if not root or not cmds.objExists(root):
        return root
    if not source_node or not cmds.objExists(source_node):
        return root

    try:
        if cmds.listRelatives(root, parent=True, fullPath=True):
            root = cmds.parent(root, world=True)[0]
        t = cmds.xform(source_node, query=True, worldSpace=True, translation=True)
        r = cmds.xform(source_node, query=True, worldSpace=True, rotation=True)
        s = cmds.xform(source_node, query=True, worldSpace=True, scale=True)
        cmds.xform(root, worldSpace=True, translation=t)
        cmds.xform(root, worldSpace=True, rotation=r)
        cmds.xform(root, worldSpace=True, scale=s)
        cmds.makeIdentity(
            root,
            apply=True,
            translate=True,
            rotate=True,
            scale=True,
            jointOrient=True,
        )
    except Exception:
        pass
    return root
