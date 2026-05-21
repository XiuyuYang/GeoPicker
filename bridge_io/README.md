# bridge_io — Claude sandbox ↔ Windows host 桥接

Claude 的 bash sandbox 和 Maya SoftBridge 之间隔着一层网络隔离，直接 `socket.connect` 会 `Connection refused`。这个目录用**文件系统**当传输通道：

```
bridge_io/
  inbox/     # sandbox 写请求 <id>.req.json
  outbox/    # daemon 回写 <id>.res.json 或 <id>.png
```

## 一次性部署

在 Windows 主机上装依赖并启动 daemon：

```
pip install mss
python C:\Users\45556\OneDrive\文档\Claude\Projects\GeoPicker\scripts\bridge_daemon.py
```

保持这个终端开着即可（可以用 `pythonw` 或做成任务计划让它常驻）。同时 Maya 里要跑 `scripts/mayabridge_server.py`（原有步骤，不变）。

## Claude 端使用

sandbox 里我直接调 `scripts/bridge_call.py`，不需要你操作：

```
python3 scripts/bridge_call.py ping          # 健康检查
python3 scripts/bridge_call.py maya "cmds.ls(sl=True)"
python3 scripts/bridge_call.py shot          # 截图 -> outbox/<id>.png
```

## 说明

- 原子写入：所有 .json / .png 都先写 `.tmp` 再 `os.replace`，不会读到半文件。
- 处理完的 req 会被 daemon 删掉；res 会被 client 读完后删掉。长期不清理的只是截图 PNG。
- 请求 id 用 uuid，不冲突。
- 超时：默认 60s（bridge call）/ 30s（screenshot）/ 5s（ping）。
