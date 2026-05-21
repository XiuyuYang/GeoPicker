# GeoPicker 手工验收顺序（与自动化 E2E 对齐）

**重要**：此前自动化测试是**直接调用** `dock._on_panel_confirmed()`，不是你在面板上的真实鼠标双击。  
本文件描述的操作顺序，与 `scripts/e2e_user_sequence_maya.py` 一致。

## 前置

1. Script Editor 执行 `launch.py`（必须，不要只用 `start_geopicker.py`）
2. 面板左下角 BUILD 必须为：`2026-05-21-queue-pos-fix`
3. 场景：`ReduceScene.mb`，选中 `group1`（或你的 `TopGroup`）

## 必须步骤（缺一不可）

| 步骤 | 你的操作 | Script Editor 应出现 | Outliner 预期 |
|------|----------|----------------------|---------------|
| 1 | 点 **生成** | 生成进度完成 | 无 `_GeoPicker_Preview` |
| 2 | **单击** PolyReduce 小窗 3D 区 | 可有 FBX imp.log | 出现 `GeoPickerPreviewRef`、`|_GeoPicker_Preview` |
| 3 | **双击** 同一小窗 3D 区 | `[GeoPicker] 双击确认 pos=1/2` 然后 `[GeoPicker] 替换完成: pCube1_new` | 预览消失，有 `pCube1_new` |
| 4 | 点面板 **下一个**（或只选 pCube2） | | 队列 2/2 |
| 5 | **单击** 预览 pCube2 | imp.log | 再次出现预览引用 |
| 6 | **双击** 确认 | `pos=2/2` + `替换完成: pCube2_new` | **无**预览引用，**有** `pCube2_new` 可见 |

## 失败判据

- 只有 `currentUVSet` / `maya2020imp.log`，**没有** `替换完成` → 双击未进替换（或仍在跑旧 BUILD）
- 双击后预览仍在 → 旧代码或双击后又触发了单击预览
- 未点「生成」就做第 2 个 → 队列位置可能错（已修 `_is_last_queue_item`）

## 自动化复跑（桥接 Maya）

```bat
python scripts\client.py --timeout 300 --cmd "execfile(r'd:\Work\GeoPicker\scripts\e2e_user_sequence_maya.py')"
```

应看到：`E2E_RESULT|PASS` 且步骤 01–06 均为 `PASS=True`。
