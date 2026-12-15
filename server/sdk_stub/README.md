# sdk_stub — 本地登录桩

游戏客户端登录时会经由 SDK 管道向登录服务取会话。这个桩在单机环境里截住该管道请求，
写回一个本地 `loginSuccess`，让客户端进入游戏。它不联网，也不会修改游戏本体。

## 构建

```powershell
pyinstaller --noconfirm PCSDKUI.spec
```

产物在 `dist/PCSDKUI/PCSDKUI.exe`。启动器打包脚本会把它复制到 `OSL/resources/sdk_stub/PCSDKUI/`。

## 配置

需要改默认账号时，把 `stub_config.example.json` 复制为 `stub_config.json` 再改：

```json
{ "uid": "1000001", "username": "player", "name": "player" }
```

`stub_config.json`、`payload_*.json` 属于本机配置和抓包样本（样本里可能带真实 token），不要提交。
`payload_template.json` 可选：有就用它的结构，只替换 uid 和 username；没有就发内置的最小 payload。

## 说明

- 默认账号是示例值 `1000001/player`，不是任何真实账号。
- 这个目录只有源码；exe 是构建产物，不提交。
- 适配的是当前这份 `stub_pipe.py` 里写明的管道协议；游戏客户端更新后可能需要重新抓包确认。
