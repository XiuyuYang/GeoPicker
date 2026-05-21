# GeoPicker 验收

## 启动

仅使用 `launch.py`（见 `MANUAL_TEST_SEQUENCE.md`）。

## 自动化

```bat
python scripts\run_all_maya_tests.py
```

依赖：Maya 2020 内已执行 `scripts/mayabridge_server.py`（端口 50012）。

## 脚本清单

| 文件 | 用途 |
|------|------|
| `launch.py` | Maya 内启动 / 热重载 |
| `scripts/mayabridge_server.py` | Maya 桥接服务 |
| `scripts/client.py` | 主机侧发令 |
| `scripts/e2e_user_sequence_maya.py` | 端到端验收 |
| `scripts/run_all_maya_tests.py` | 运行 E2E |

设计说明见 `GEOPICKER_PLAN.md`。
