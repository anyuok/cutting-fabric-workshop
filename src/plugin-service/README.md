# plugin-service

旧裁片工坊的后端，来自 `e:\anyu_work\new_pattern-workshop\pattern-workshop` 的 Python 源码。页面不在这里。

## 边界

- 接口入口是 `server.py`，本地启动是 `launch.py`。
- 静态页面在 `../plugin-web/app`，由 `server.py` 的 `WEB_ROOT` 挂到 `/app`。
- 模型权重、`training_runtime`、上传图片和样本没有搬入。识别与训练仍依赖这些外部资源。
- 开发时用户数据写到本目录的 `local_data/`，该目录不入库。
- 这里还不是 `manifest.yaml` 里的平台 `api` 服务，平台契约没有改。

## 本地查看

在本目录执行 `py -3 launch.py --no-browser`。默认地址是 `http://127.0.0.1:8765/`。旧工坊如果已经占用 8765，不要同时启动。

打包脚本在 `tools/build_app.py` 与 `tools/make_delivery.py`。它们仍按拆目录前的布局寻找前端、模型和说明文件，当前不能直接打出可发布的包。说明见 [打包与发布](../../docs/03-工程/打包与发布-v0.1.md)。
