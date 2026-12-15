# mitm_freeze — 把 mitmdump 打成 exe

这个目录只做一件事：用 PyInstaller 把 mitmproxy 的命令行入口打成一个独立的 `mitmdump.exe`，供启动器在打包版里使用。

## 文件

- `mitm_main.py`：最小入口，调用 `mitmproxy.tools.main.mitmdump()`。
- `mitmdump.spec`：PyInstaller 配置，`collect_all('mitmproxy')`。

## 构建

```powershell
pip install mitmproxy pyinstaller
pyinstaller --noconfirm mitmdump.spec
```

产物在 `dist/mitmdump.exe`（onedir 模式还会有 `dist/mitmdump/` 依赖目录）。把整个产物按 `server/mitm/README.md` 的要求放到 `server/mitm/`。

## 说明

- 构建产物不提交仓库。
- mitmproxy 采用 MIT 许可证，版权归其作者。
