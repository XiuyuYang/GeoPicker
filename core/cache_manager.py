# -*- coding: utf-8 -*-
"""
GeoPicker - Cache Manager
=========================
Persists LOD generation results (FBX paths) across Maya sessions.
Stores a JSON index alongside the FBX files in the shared work directory.

Format:
    cache_index.json  ->  {node_long_name: {plugin_id: fbx_path, ...}, ...}
"""

import json
import os


class CacheManager(object):
    """Maps source-node long names to plugin FBX paths, backed by disk."""

    INDEX_FILE = "cache_index.json"

    def __init__(self, work_dir):
        self._work_dir = work_dir
        self._cache = {}   # {node_long_name: {plugin_id: fbx_path}}
        self._load()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, node_long_name, plugin_id):
        """Return cached fbx_path if the file exists on disk, else None."""
        entry = self._cache.get(node_long_name)
        if not entry:
            return None
        path = entry.get(plugin_id)
        if path and os.path.isfile(path):
            return path
        return None

    def resolve_fbx(self, node_long_name, plugin_id):
        """
        Find a cached FBX for *node_long_name*, also matching renamed *_new*
        nodes and short-name aliases (Outliner name without full path).
        """
        if not node_long_name:
            return None
        path = self.get(node_long_name, plugin_id)
        if path:
            return path
        short = node_long_name.split("|")[-1]
        if short.endswith("_new"):
            path = self._get_by_short_name(short[:-4], plugin_id)
            if path:
                return path
        return self._get_by_short_name(short, plugin_id)

    def _get_by_short_name(self, short_name, plugin_id):
        """Match cache entries by exact Outliner short name only.

        Ambiguous short names (multiple long paths) return None — never guess.
        """
        if not short_name:
            return None
        hits = []
        for key, plugins in self._cache.items():
            if key.split("|")[-1] != short_name:
                continue
            path = plugins.get(plugin_id)
            if path and os.path.isfile(path):
                hits.append(path)
        if len(hits) == 1:
            return hits[0]
        return None

    def has_node(self, node_long_name):
        """Return True if at least one valid FBX exists for this node."""
        entry = self._cache.get(node_long_name)
        if not entry:
            return False
        return any(os.path.isfile(p) for p in entry.values())

    def set(self, node_long_name, plugin_id, fbx_path):
        """Add or overwrite a single plugin result for a node."""
        if node_long_name not in self._cache:
            self._cache[node_long_name] = {}
        self._cache[node_long_name][plugin_id] = fbx_path

    def save(self):
        """Write the full cache index to disk."""
        if not os.path.isdir(self._work_dir):
            try:
                os.makedirs(self._work_dir)
            except Exception:
                return
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        try:
            with open(idx_path, "w") as fh:
                json.dump(self._cache, fh, indent=2)
        except Exception:
            pass

    def clear(self):
        """Delete every cached FBX file and the index. Leaves non-FBX files."""
        for entry in self._cache.values():
            for fbx_path in entry.values():
                try:
                    if os.path.isfile(fbx_path):
                        os.remove(fbx_path)
                except Exception:
                    pass
        self._cache = {}
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        try:
            if os.path.isfile(idx_path):
                os.remove(idx_path)
        except Exception:
            pass

    def node_count(self):
        return len(self._cache)

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _load(self):
        """Load cache_index.json and discard entries whose FBX files are gone."""
        idx_path = os.path.join(self._work_dir, self.INDEX_FILE)
        if not os.path.isfile(idx_path):
            return
        try:
            with open(idx_path, "r") as fh:
                data = json.load(fh)
            valid = {}
            for node, plugins in data.items():
                valid_plugins = {
                    pid: p for pid, p in plugins.items()
                    if os.path.isfile(p)
                }
                if valid_plugins:
                    valid[node] = valid_plugins
            self._cache = valid
        except Exception:
            self._cache = {}
