# mitm — 游戏客户端到服务端的本地转发层

启动器会在本机启动一个 mitmdump 进程，对游戏客户端的请求做本地转发/改写，使单机客户端连到我们的服务端。

## 目录内容

- `Redirect.py`：mitmproxy 插件（随仓库提供）。负责只监听本机、放行目标主机、TLS 客户端握手处理，以及联机时按客机网卡改写 gate 地址。
- `mitmdump.exe`、`conf`、`mitmproxy-ca-cert.cer`：**构建产物/本机证书，不在仓库中**，需按下面步骤自备。

## 准备

1. 安装 `mitmproxy`（`pip install mitmproxy`，或使用 `server/mitm_freeze/` 编译）。
2. 把 `mitmdump.exe` 放到本目录；或按 `server/mitm_freeze/README` 从源码编译。
3. 生成证书：命令行跑一次 `mitmdump`，默认会在 `%USERPROFILE%\.mitmproxy\` 生成 `mitmproxy-ca-cert.cer` 等文件。
   启动器期望的证书路径是 `%USERPROFILE%\mitmproxy\mitmproxy-ca-cert.cer`，按启动器设置页的提示放到该位置，或把证书路径配好。
4. `conf` 是 mitmproxy 的运行配置；启动器会传入 `--set block_global=false`，其余按需在本机准备。

**不要把证书私钥、`conf`、抓包文件提交到仓库。**

## 与启动器的关系

- 启动器启动 mitmdump 时指定 `-s Redirect.py`，并把代理端口设为本机 18080（默认）。
- 联机（客机）模式下，`Redirect.py` 会把本地 gate 指向主机地址，并把主机地址加进允许列表。
- 只监听本机；不要让游戏流量经它转发到公网。
