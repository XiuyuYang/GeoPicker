# GeoPicker Release 1 验收包

**版本：** Release 1  
**项目路径：** `D:\Work\GeoPicker`  
**目标环境：** Maya 2020 · Python 2.7 · PySide2  

---

## 0. 最新实机全功能测试（Maya 内可见）

在 Maya 2020 + SoftBridge 下执行（**测试结束后面板保持打开**）：

```bash
python scripts/run_maya_full_test.py
```

报告：`temp/maya_full_test_report.json`

覆盖：可见启动、双 mesh 批次、生成、小窗网格、单击预览、上/下一个、双击替换与队列前进、原模型隐藏组、撤销、简化比例滑块重生成。

**说明：** 若本机 Houdini 无有效 `hython` 许可证，Houdini 插件会自动跳过（仅加载 Maya PolyReduce）；激活 Houdini 许可证后重启 Maya 即可出现第二个插件。

---

## 1. 验收结论（自动化）

在 Maya 已运行 `scripts/mayabridge_server.py`（端口 **50012**）的前提下，本项目已通过：

| 测试 | 命令 | 报告文件 |
|------|------|----------|
| 冒烟 | `python scripts/run_smoke.py` | `temp/smoke_report.json` |
| 设计符合性（23 项） | `python scripts/run_design_verify.py` | `temp/design_verify_report.json` |
| Release 1 UI 端到端（9 项） | `python scripts/run_accept_e2e.py` | `temp/accept_e2e_report.json` |

**最近一次自动化结果：三项均为 PASS。**

---

## 2. 与设计文档的对应关系

### 2.1 Release 1 完成标准（GEOPICKER_PLAN §18）

| 标准 | 状态 | 说明 |
|------|------|------|
| Maya 2020 可反复打开/关闭工具 | ✅ | E09 + 设计 R01/R22 |
| ≥2 个插件（PolyReduce + Houdini） | ✅ | R02–R05；Houdini 本机 `is_available` 已测为 True |
| 小窗预览（实色+线框、旋转缩放） | ✅ | QPainter 实现（见差异 D03） |
| 当前 mesh 显示 N 个插件窗 | ✅ | R21 / E04 |
| 单击主视口天蓝预览、不可选 | ✅ | R11–R13 / E05 |
| 双击替换 `_new`、原模型进隐藏组 | ✅ | R15–R16 / E06 |
| Ctrl+Z 撤销替换 | ✅ | R18 / E08 |
| 批量生成、进度可见、可边生成边审阅 | ✅ | R07–R08、R23 / E03 |
| 关闭时场景干净 | ✅ | R22 / smoke |

### 2.2 已知差异（不阻塞 Release 1）

| ID | 设计文档 | 当前实现 |
|----|----------|----------|
| D01 | 小窗高度 300px | 230px |
| D02 | 最小宽度 200px | 230px |
| D03 | QOpenGLWidget + FBX SDK 独立渲染 | **QPainter 软件渲染**（Maya 2020 稳定性取舍，计划 §19 已注明） |

### 2.3 本验收周期修复

- **生成完成后队列保留：** `_on_all_done` 不再清空 `_gen_batch`，替换后可自动进入下一个 mesh（E07）。
- **选择变化时重置队列：** 当 Outliner 选择集合变化时清空 `_gen_batch`，避免旧批次干扰。

---

## 3. 一次性人工验收步骤（约 10 分钟）

自动化无法替代肉眼确认的部分，请按下列步骤在 Maya 中走一遍：

### 3.1 准备

1. 启动 Maya 2020。
2. Script Editor 执行一次：`scripts/mayabridge_server.py`（保持 Maya 开着）。
3. 准备测试资产：含 **≥2 个子 mesh** 的顶层组（或用两个 sphere 打组）。

### 3.2 启动工具

```python
execfile(r"D:\Work\GeoPicker\launch.py")
```

**预期：** 右侧出现 GeoPicker 停靠面板；状态提示选择模型；有「生成」「清缓存」按钮。

### 3.3 生成与审阅

1. Outliner 选中顶层组。
2. 点击 **生成**，观察进度文案与插件小窗状态（排队→完成）。
3. 生成过程中点击**已完成**的小窗，确认可提前查看网格。

**预期：** `temp/GeoPicker_work`（或系统临时目录下 `GeoPicker_work`）出现 FBX；小窗显示低模线框。

### 3.4 主视口预览

1. **单击**某一插件小窗。

**预期：** 主视口出现**天蓝色**低模（file reference）；原高模暂时隐藏；对象**不可选**（模板/reference 显示）。

2. 单击**另一个**插件小窗。

**预期：** 预览切换，场景中仍只有**一个**预览引用。

### 3.5 替换与队列

1. **双击**确认当前 mesh 的某个插件结果。

**预期：**

- Outliner 出现 `原名_new`；
- 原模型在 `_GeoPicker_Originals`（隐藏）；
- 面板自动切到**下一个** mesh（芯片/标题更新）。

2. 对第二个 mesh 重复双击确认。

**预期：** 提示「所有模型已处理完毕」或类似完成态。

### 3.6 撤销

1. **Ctrl+Z** 一次。

**预期：** 上一步替换被撤销，`_new` 消失，原模型恢复可见。

### 3.7 关闭清理

1. 关闭 GeoPicker 面板（或 `import geopicker; geopicker.close()`）。

**预期：** 无残留 `_GeoPickerPreview` 引用；Script Editor 无报错。

### 3.8 人工验收勾选表

- [ ] 面板布局与按钮可读
- [ ] 生成进度与小窗状态正确
- [ ] 天蓝预览视觉效果可接受
- [ ] 双击替换命名与层级正确
- [ ] 队列自动下一个 mesh
- [ ] Ctrl+Z 可撤销
- [ ] 关闭后场景干净

---

## 4. 目录与入口速查

```
D:\Work\GeoPicker\
  launch.py              # Maya 内推荐启动（自动定位路径）
  geopicker.py           # launch() / close()
  ACCEPTANCE.md          # 本文件
  GEOPICKER_PLAN.md      # 设计计划
  CLAUDE.md              # 开发说明
  scripts/
    mayabridge_server.py # Maya 内常驻，端口 50012
    run_smoke.py
    run_design_verify.py
    run_accept_e2e.py
  core/                  # 业务逻辑
  ui/                    # 停靠面板与小窗
  plugins/               # maya_polyreduce, houdini_fbx
```

---

## 5. 验收签字建议

| 项目 | 结果 |
|------|------|
| 自动化三项测试 | ☐ 通过 ☐ 不通过 |
| 人工步骤 §3 | ☐ 通过 ☐ 不通过 |
| 已知差异 D01–D03 | ☐ 接受 ☐ 需改版 |

**验收人：__________　日期：__________**

---

*本验收包由自动化测试生成并经 Maya 2020 实机验证；人工步骤用于最终签字确认。*
