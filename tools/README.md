# tools — 辅助脚本

这些脚本用于研究阶段，不属于启动器运行时依赖；路径已尽量改成参数 / 环境变量 / 仓库相对路径。

| 目录 | 作用 | 入口 |
| --- | --- | --- |
| `extract/` | UnityFS 资源解包、配置表解码、抓包账号 JSON 导入 of-ps | `unityfs.py`、`serialized.py`、`decode_all.py`、`import_account.py` |
| `capture/` | PktMon 抓包、pcapng 解析、消息解码 GUI | `run_capture.ps1`、`parse_pcap.py`、`decode_msgs.py`、`gui.py`、`cap_main.py` |
| `sdk_hook/` | Frida 观察 SDK 管道登录流程与时序 | `spawn_hook.py`、`game_watch.py`、`timing_driver.py`、`timing_watch.py` 等 |
| `pe/` | PE 文件信息读取 | `peinfo.py` |

## 常用环境变量

| 变量 | 作用 |
| --- | --- |
| `OFPS_DIR` | of-ps 源码目录，默认仓库内 `server/of-ps` |
| `OSL_DATA_ROOT` | `decode_all.py` 的数据根（含 `配置表_raw/`、`配置表_json/`） |
| `OSL_CFG_PROTO` | `cfg.proto` 路径 |
| `OSL_CAPTURE_DIR` | 抓包输出目录 |
| `OSL_GAME_EXE` | 游戏 `launcher.exe` 路径（sdk_hook 需要） |
| `OSL_LOG_DIR` | sdk_hook 日志目录 |

## 注意

- 抓包/导入会产生个人账号数据，**不要提交**到仓库。
- `decode_all.py`、`parse_pcap.py`、`import_account.py` 依赖 of-ps 的 proto 生成物 `proto/net_pb2.py`，需先按 `server/of-ps/README_zh.md` 生成。
- `tools/capture/gui.py` 是独立小工具，使用 `gui.py` 同目录的模块；如需打包可自行用 PyInstaller。
