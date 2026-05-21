# GeoPicker 详细开发计划（Maya 2020）

## 1. 目的与范围

GeoPicker 是一个 Maya 2020 工具，帮助美术人员为选中的高面数模型批量生成简化版本。每个简化版本由一个插件生成，结果在独立的 Qt OpenGL 小窗口中并排展示。美术人员逐个确认每个模型的最佳简化结果，确认后自动跳到队列中的下一个。原模型被保留在隐藏分组中以供回退，替换操作集成进 Maya 原生撤销队列。

## 2. 核心工作流程

1. 用户在 Maya 中选择一个顶层节点（含多个子 mesh）。
2. 点击"生成"按钮，系统立即将所有子 mesh × 所有插件的任务加入生成队列并开始批量生成（后台并发/串行）。
3. UI 当前显示队列中第一个 mesh，每个插件对应一个小窗口（N 个小窗口）。
4. 生成完成的小窗口实时显示 FBX 结果（Qt OpenGL 渲染），未完成的显示进度状态。
5. 用户可在生成过程中就开始审阅已完成的结果，无需等待全部完成。
6. 单击小窗口：在 Maya 主视口中以天蓝色高亮预览该插件的结果（FBX 引用导入）。
7. 双击小窗口：确认该简化结果，替换当前 mesh，自动跳到队列中下一个 mesh。
8. 所有 mesh 处理完毕后队列结束。

## 3. 目标

- 连接当前运行中的 Maya 会话。
- 支持顶层节点批量处理（收集所有子 mesh 为处理队列）。
- 每个插件对每个 mesh 生成一个 FBX 格式的简化结果文件。
- 使用 Qt OpenGL 独立渲染小窗口（与 Maya 场景解耦），显示实色+线框叠加，可旋转缩放。
- 小窗口线框在窗格中清晰可见。
- 点击生成后批量并发生成，用户可边生成边审阅。
- 每次只显示当前队列 mesh 的 N 个插件结果（N 个小窗口）。
- 单击预览 / 双击确认替换，替换后自动进入下一个 mesh。
- 替换后节点命名为 `原高模名_new`，保持层级与变换。
- 原模型保存到 `_GeoPicker_Originals` 隐藏分组，层级完整。
- 支持 Ctrl+Z 撤销替换。
- 支持外部工具（如 Houdini）通过 FBX 文件提供简化结果。

## 4. 非目标

- 不做多档位 LOD（每个插件只产出一个结果）。
- 首版不做资产发布或资产库集成。
- 首版不做高级渲染效果（Qt OpenGL 只做基础实色+线框）。
- 首版不做自动对比指标（面数统计为可选项）。

## 5. 约束与假设

- Maya 版本：2020（Python 2.7，PySide2）。
- 使用 Python 2 语法，字符串格式化使用 `.format()`，不使用 f-string。
- 使用 Maya API（cmds、OpenMaya、必要时 mel）和 PySide2。
- 小窗口使用 QOpenGLWidget 独立渲染，完全不依赖 Maya modelPanel 和 Maya 场景。
- FBX 加载使用 Maya 自带的 FBX Python SDK（`import fbx`），提取顶点/面数据后用 OpenGL 渲染。
- UI 使用 workspaceControl 停靠在 Channel Box 区域。
- 根目录：`D:\Work\Maya\GeoPicker`。

## 6. 体验与界面规范

### 6.1 整体布局

```
[停靠面板 - workspaceControl]
┌─────────────────────────────────────────────┐
│ 当前模型：mesh_01  (1 / 10)  [< 上一个] [下一个 >] │
│ 全局进度：████████░░░░  6/10 完成               │
│ [生成] [刷新]                                 │
├─────────────────────────────────────────────┤
│ [插件A 小窗口]  [插件B 小窗口]  [插件C 小窗口]    │
│  高300px          高300px         高300px     │
│  最小宽200px      (自适应换行)                 │
└─────────────────────────────────────────────┘
```

### 6.2 小窗口规格

- 高度固定：300px。
- 最小宽度：200px。
- 总宽度自适应停靠面板宽度，使用 FlowLayout 横向排列，放不下自动换行。
- 渲染方式：QOpenGLWidget，实色着色（Phong）+ 线框叠加，线框颜色需在小窗格中清晰可见。
- 鼠标左键拖动：旋转模型。
- 鼠标滚轮：缩放。
- 标题栏显示：插件名 + 状态（排队中 / 生成中 / 完成 / 失败）。

### 6.3 交互

- **单击小窗口**：将该插件的 FBX 以引用方式导入 Maya 主视口，以天蓝色高亮显示，设为不可选。切换选择时移除上一个预览引用。
- **双击小窗口**：确认该简化结果，触发替换流程，队列自动前进到下一个 mesh。
- **上一个 / 下一个**：手动在队列中切换当前 mesh（不触发替换）。
- **生成按钮**：批量提交当前选中顶层节点下所有子 mesh × 所有插件的任务。
- 选择变化更新目标，但不自动触发生成。

## 7. 核心架构

### 7.1 模块

```
GeoPicker/
├── geopicker.py            # 入口，启动工具
├── core/
│   ├── selection_watcher.py  # 监听 Maya 选择变化，构建队列
│   ├── plugin_loader.py      # 扫描/加载/校验 plugins/
│   ├── lod_manager.py        # 生成队列管理，进度跟踪
│   ├── replace_manager.py    # 替换、隐藏原模型、undo chunk
│   └── preview_manager.py    # 主视口 FBX 引用预览管理
├── ui/
│   ├── dock.py               # workspaceControl 停靠面板
│   ├── lod_view.py           # FlowLayout 预览区容器
│   └── plugin_panel.py       # 单个插件小窗口（QOpenGLWidget）
├── plugins/
│   ├── maya_polyreduce.py    # 内置 PolyReduce 插件
│   └── houdini_fbx.py        # 外部 FBX 插件（里程碑 E）
└── work/                     # 临时 FBX 文件目录
```

### 7.2 数据结构

```python
# 插件描述
PluginDescriptor = {
    "id": str,
    "name": str,
    "version": str,
    "author": str,
}

# 单个生成任务
GenerationTask = {
    "plugin_id": str,
    "source_node": str,       # Maya 节点名
    "status": str,            # queued / running / done / failed
    "fbx_path": str,          # 输出 FBX 文件路径
    "error": str,
}

# 批次中的单个模型条目
BatchItem = {
    "index": int,
    "source_node": str,
    "tasks": dict,            # {plugin_id: GenerationTask}
}

# 全局会话状态
SessionState = {
    "batch_list": list,       # [BatchItem, ...]
    "current_index": int,     # 当前正在审阅的 BatchItem 索引
    "plugin_list": list,      # [PluginDescriptor, ...]
    "preview_ref": str,       # 当前主视口预览的引用节点
}
```

## 8. 插件接口规范

每个插件是 `plugins/` 下的一个 Python 模块，必须实现：

```python
PLUGIN_META = {
    "id": "maya_polyreduce",
    "name": "Maya PolyReduce",
    "version": "1.0",
    "author": "GeoPicker",
}

def is_available():
    """返回 bool，当前环境是否可用。缺少此函数时默认可用。"""

def generate_simplified(source_node, work_dir, options=None):
    """
    输入：
      - source_node (str)：Maya 中被选中的高模节点名
      - work_dir (str)：临时文件目录路径
      - options (dict)：插件自定义参数，可为 None
    输出：
      - str：输出的 FBX 文件绝对路径
    异常：
      - 失败时抛出异常，由 lod_manager 捕获并标记 failed 状态
    """

def cleanup(work_dir):
    """可选。清理临时文件，关闭工具时调用。"""
```

### 8.1 插件校验规则

- 必须有 `PLUGIN_META`（含 id、name）和 `generate_simplified`。
- `generate_simplified` 返回值必须是存在的 FBX 文件路径（字符串）。
- 缺少 `is_available` 时默认可用；`is_available()` 返回 False 时跳过该插件。
- 加载失败的插件记录日志，不影响其他插件。

## 9. Qt OpenGL 渲染器

### 9.1 技术方案

- 使用 `PySide2.QtOpenGL.QOpenGLWidget` 作为渲染容器。
- 使用 Maya 自带的 `fbx` Python SDK 加载 FBX 文件，提取顶点坐标、法线、多边形索引。
- 使用 OpenGL（通过 `PySide2.QtGui.QOpenGLFunctions` 或 `OpenGL.GL`）进行渲染。
- 渲染分两 pass：
  1. 实色 pass：Phong 着色，灰色基调。
  2. 线框 pass：在实色之上叠加线框，颜色较亮（如白色或浅蓝），使布线清晰可见。
- 相机控制：
  - 鼠标左键拖动 → 旋转（Arcball 旋转）。
  - 鼠标滚轮 → 缩放（调整相机距离）。
  - 初始视角自动 frame 模型。

### 9.2 FBX 加载流程

```python
# 伪代码示意
import fbx

def load_fbx_mesh(fbx_path):
    manager = fbx.FbxManager.Create()
    scene = fbx.FbxScene.Create(manager, "")
    importer = fbx.FbxImporter.Create(manager, "")
    importer.Initialize(fbx_path)
    importer.Import(scene)
    # 遍历节点，提取 FbxMesh
    # 返回 vertices, normals, indices
```

## 10. 生成流程

1. 用户选择顶层节点，选择变化由 `selection_watcher` 监听。
2. 用户点击"生成"：
   - 收集顶层节点下所有子 mesh，构建 `batch_list`。
   - 构建所有 mesh × 所有插件的任务列表。
   - 所有任务加入生成队列，开始串行（MVP）或并发执行。
3. 每个任务执行：
   - 状态：`queued` → `running`
   - 调用插件 `generate_simplified`，得到 FBX 文件路径。
   - 验证 FBX 文件存在，更新状态为 `done`。
   - 触发对应小窗口加载 FBX 并刷新 OpenGL 显示。
   - 失败则标记 `failed`，记录错误信息，允许重试。
4. 全局进度 = 已完成任务数 / 总任务数。
5. 用户可在生成过程中审阅已完成的小窗口。

### 10.1 进度计算

- 总任务数 = batch_list 长度 × 插件数量。
- 全局进度条按总任务数计算。
- 各小窗口独立显示当前插件的状态。

## 11. 主视口预览

- 单击小窗口触发预览：
  1. 移除当前预览引用（若存在）。
  2. 以 `cmds.file(reference=True)` 将该插件 FBX 导入 Maya。
  3. 将引用节点加入显示层，设为天蓝色，设为不可选（template 模式）。
  4. 记录当前预览引用节点到 `SessionState.preview_ref`。
- 工具关闭时，自动移除所有预览引用节点。

## 12. 替换与回退

### 12.1 替换流程（双击小窗口触发）

所有操作包裹在 Maya undo chunk 中，支持 Ctrl+Z 一步撤销。

1. 开启 `cmds.undoInfo(openChunk=True)`。
2. 将原高模（及其完整子层级）移入 `_GeoPicker_Originals` 隐藏分组，层级结构保持不变。
3. 隐藏 `_GeoPicker_Originals`（`cmds.setAttr(...visibility, 0)`）。
4. 将确认的 FBX 以导入（非引用）方式加入 Maya 场景。
5. 将导入节点的变换（位置、旋转、缩放）对齐到原高模。
6. 将导入节点重命名为 `原高模名_new`。
7. 将导入节点插入原高模在层级中的位置（保持父子关系）。
8. 移除当前预览引用（若有）。
9. 关闭 `cmds.undoInfo(closeChunk=True)`。
10. 队列自动前进到下一个 mesh（`current_index += 1`）。

### 12.2 回退（可选按钮）

- 将 `_GeoPicker_Originals` 中对应原模型移回原位，删除 `_new` 节点。
- 同样包裹在 undo chunk 中。

## 13. UI 状态机

| 状态     | 描述                            | 生成按钮 |
|---------|--------------------------------|--------|
| 空闲     | 未选择有效节点或无插件            | 禁用   |
| 就绪     | 选择有效，可以生成               | 启用   |
| 生成中   | 任务队列正在执行                 | 禁用   |
| 审阅中   | 生成完成（或部分完成），可以审阅    | 启用   |

## 14. 错误处理

- 插件加载失败：记录日志，跳过该插件，不影响其他插件。
- 生成失败：小窗口显示失败状态 + 错误信息 + 重试按钮。
- FBX 文件验证失败（不存在或无法解析）：标记 failed。
- 无效选择：禁用生成按钮，显示原因（如"请选择含 mesh 的顶层节点"）。
- Maya 主视口预览引用导入失败：记录日志，跳过预览，不阻断主流程。

## 15. 性能注意事项

- OpenGL 渲染只在窗口可见且需要刷新时执行（避免全局高频刷新）。
- 生成队列默认串行（MVP），稳定优先；后续评估多线程（需注意 Maya API 线程限制）。
- 小窗口数量较多时（>6 个），考虑懒加载：只有当前可见行的窗口才初始化 OpenGL 上下文。
- FBX 加载后缓存顶点数据，同一 FBX 不重复解析。

## 16. 里程碑与自测交付规则

### 16.1 规则

- 每完成一个里程碑必须进行自测，包括截图分析 UI 布局与交互。
- 自测通过后才能交付给你。
- 每次交付附带"用户测试步骤"与"重点测试内容"。

### 16.2 里程碑 A：基础架构

**交付内容**：项目文件结构、插件加载器、基础 workspaceControl 停靠面板。

自测要点：
- Maya 启动工具不报错。
- 插件目录扫描正确，加载日志清晰。
- UI 停靠在 Channel Box 区域。

用户测试步骤：
- 打开 Maya 2020，执行启动脚本。
- 检查面板是否停靠在 Channel Box。
- 将一个合法插件文件放入 `plugins/`，重开工具确认识别。
- 放入一个不合法插件，确认有清晰报错但不崩溃。

重点测试：UI 反复打开/关闭是否稳定。

### 16.3 里程碑 B：Qt OpenGL 小窗口 + FBX 加载

**交付内容**：QOpenGLWidget 渲染器、FBX 加载、实色+线框显示、旋转缩放。

自测要点：
- 手动指定一个 FBX 文件，小窗口可显示模型。
- 线框在小窗格中清晰可见。
- 鼠标旋转和滚轮缩放正常。

用户测试步骤：
- 打开工具，观察空小窗口是否正常渲染（黑色或灰色背景）。
- 加载测试 FBX，确认模型显示正确。
- 旋转和缩放是否流畅。

重点测试：不同面数的 FBX 是否都能加载，线框是否清晰。

### 16.4 里程碑 C：选择监听 + 生成队列 + PolyReduce 插件

**交付内容**：Maya 选择监听、批次队列构建、PolyReduce 插件、生成流程、进度条。

自测要点：
- 选择顶层节点，队列正确收集子 mesh。
- 点击生成，PolyReduce 运行并输出 FBX。
- 小窗口实时显示生成结果，进度条正确更新。

用户测试步骤：
- 在 Maya 中选择一个含多个子 mesh 的顶层节点。
- 点击生成，观察进度条和小窗口状态变化。
- 确认 work/ 目录中生成了 FBX 文件。

重点测试：无效选择时按钮禁用，错误提示清晰。

### 16.5 里程碑 D：单击预览 + 双击替换 + 撤销

**交付内容**：主视口 FBX 引用预览（天蓝色）、双击替换（`_new` 命名、保留层级）、Ctrl+Z。

自测要点：
- 单击小窗口，主视口正确显示天蓝色预览。
- 双击确认，节点命名为 `_new`，层级与变换保留。
- 原模型进入 `_GeoPicker_Originals` 隐藏组。
- Ctrl+Z 一步撤销替换，原模型恢复。

用户测试步骤：
- 生成结果后单击预览，确认主视口高亮且不可选。
- 双击确认替换，检查 Outliner 中命名与层级。
- Ctrl+Z 撤销，确认原模型恢复。

重点测试：连续替换多个模型后撤销是否稳定。

### 16.6 里程碑 E：外部 FBX 插件 + 完整端到端测试

**交付内容**：Houdini/外部 FBX 插件框架、全流程测试。

自测要点：
- 外部 FBX 插件可正常生成和加载。
- 全流程（选择 → 生成 → 审阅 → 替换 → 撤销）在 Maya 2020 稳定运行。

用户测试步骤：
- 使用外部 FBX 插件完成一次完整流程。
- 批量处理 5 个以上模型，确认队列和进度正确。

重点测试：工具关闭时所有引用节点和临时文件是否清理干净。

## 17. 风险与对策

| 风险 | 对策 |
|-----|------|
| FBX Python SDK 版本兼容性 | 优先使用 Maya 2020 自带 fbx 模块，备选方案：先导出 OBJ 再加载 |
| QOpenGLWidget 在 Maya 内部的兼容性 | 尽早在 Maya 2020 中验证（里程碑 B），有问题降级为静态缩略图 |
| 生成过程阻塞 Maya 主线程 | 使用 QThread 或 Maya 的 idle event 异步执行 |
| 多个预览引用污染场景 | 严格的引用管理，切换/关闭时立即清理 |
| 插件质量不一 | 严格接口校验 + 异常隔离，失败不影响其他插件 |

## 18. 完成标准（Release 1）

- Maya 2020 正常运行，工具可反复打开/关闭。
- 至少 2 个插件（Maya PolyReduce + 外部 FBX）。
- Qt OpenGL 小窗口：实色+线框，可旋转缩放，FlowLayout 自适应换行。
- 每次只显示当前 mesh 的 N 个插件结果窗口。
- 单击主视口预览（天蓝色，不可选）。
- 双击替换（`_new` 命名，层级保留，原模型隐藏保留）。
- 撤销（Ctrl+Z）可用。
- 批量生成时进度可见，可边生成边审阅。
- 关闭工具时场景干净（引用和临时文件清理完毕）。

## 19. 实施清单

- [x] 初始化项目结构
- [x] 插件加载器（plugin_loader.py）
- [x] workspaceControl 停靠面板（dock.py）
- [x] QOpenGLWidget 渲染器（plugin_panel.py）— 已降级为纯 QPainter 软件渲染（见 ACCEPTANCE.md D03）
- [x] FBX Python SDK 加载与网格提取
- [x] 实色 + 线框渲染（Painter 实现）
- [x] 鼠标旋转 / 滚轮缩放
- [x] FlowLayout 流式布局（lod_view.py）
- [x] Maya 选择监听（selection_watcher.py）
- [x] 批次队列构建与管理（lod_manager.py）
- [x] Maya PolyReduce 插件（maya_polyreduce.py）
- [x] 生成进度 UI 与状态更新
- [x] 主视口 FBX 引用预览管理（preview_manager.py）
- [x] 双击替换 + 节点命名 + 层级保留（replace_manager.py）
- [x] 隐藏原模型分组（_GeoPicker_Originals）
- [x] Maya 原生 undo chunk 集成
- [x] 外部 FBX 插件框架（houdini_fbx.py）
- [x] 错误处理与日志
- [x] 关闭时清理引用和临时文件
- [x] 完整端到端测试（`python scripts/run_smoke.py` via SoftBridge）

计划结束。
