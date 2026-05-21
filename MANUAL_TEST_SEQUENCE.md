# GeoPicker 手工验收

## 启动（唯一入口）

在 Maya Script Editor（Python）执行：

```python
import sys, os
ROOT = r"d:\Work\GeoPicker"
sys.path.insert(0, ROOT)
execfile(os.path.join(ROOT, "launch.py"))
```

确认面板左下角 BUILD 与 `geopicker.BUILD_ID` 一致。

## 流程

1. 打开场景，选中含多个 mesh 的组（如 `group1`）
2. 点 **生成**
3. 第 1 个：小窗**未高亮**时 Maya 无选择 → 单击 3D 区预览（自动选中 `_GeoPicker_Preview` 看线框）→ 双击确认替换
4. 点 **下一个**（或只选第 2 个 mesh）
5. 第 2 个：单击预览 → 双击确认
6. Outliner：无 `_GeoPicker_Preview` / `GeoPickerPreviewRef`，有 `*_new` 且可见

## 自动化

Maya 已运行 `scripts/mayabridge_server.py` 后：

```bat
python scripts\run_all_maya_tests.py
```

应输出 `E2E_RESULT|PASS`。
