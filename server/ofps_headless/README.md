# ofps_headless — 服务端启动壳

`of-ps` 是一套依赖客户端的协议实现；这里提供一个无界面入口，供启动器直接拉起并读写本地存档。

## 目录关系

- 本目录 `server/ofps_headless/` 是入口与构建脚本。
- 服务端主体在 `server/of-ps/`（`OFPS`）；`run_ofps.py` 会把它加入 `sys.path`。
- 运行期数据默认放启动器通过环境变量指定的 `OFPS_DATA`；日志用 `OFPS_LOG_DIR`。

## 构建

1. 按 `server/of-ps/README_zh.md` 准备游戏资源：把 `resources/data` 放到 `server/of-ps/resources/data`，并准备好 `resources/swirlnoisetexture`（染色贴图，来自你持有的客户端）。
2. 生成 protobuf：在 `server/of-ps/proto` 下用 protoc 生成 `net_pb2.py`。
3. 安装依赖：可复用 `server/of-ps/.venv`，或建一个装了 `of-ps/requirements-server.txt` + `pyinstaller`（生成 protobuf 时还需要 `grpcio-tools`）的环境。
4. 在本目录执行：`pyinstaller --noconfirm ofps-server.spec`，产物为单文件 `dist/ofps-server.exe`。
   `ofps-server.spec` 会自动扫描 `server/of-ps/handlers/*.py` 生成 hiddenimports，并把 `resources` 打进 exe。

## 环境变量

| 变量 | 作用 |
| --- | --- |
| `OFPS_DATA` | 数据目录（`player.db` 等）；启动器会指向 `存档/` |
| `OFPS_RES` | 资源根目录（`resources/data`、`resources/swirlnoisetexture`）；未设置时默认取 `OFPS`（打包态为 exe 内 `_MEIPASS`） |
| `OFPS_LOG_DIR` | 服务端日志目录 |
| `OFPS_DIR` | 非冻结运行时指定 `of-ps` 源码目录，默认 `../of-ps` |
| `OFPS_GM_PORT` / `OFPS_GATE_PORT` | GM 与管理端口，默认 21001 / 11033 |

## 说明

- 本目录不含 `player.db`、`clock.txt`、游戏配置表与贴图；这些属于存档/游戏数据，需自备。
- `template_tool.py` 可把已有存档导出为模板，或把模板导入指定存档；示例里的 uid 仅为占位。
