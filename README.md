# OSL — 开放空间单机 / 自建联机启动器

<img src="docs/images/logo.png" width="92" align="right" alt="OSL 图标">

**把这座开放空间，留在自己的电脑里。**

用于让《开放空间》(Over Field) 在官方服务器停止运营后仍能本地启动、留存和体验的单机 / 自建联机启动器。

> 官方线上服务已于 **2026-12-04** 提前停止运营；本项目不是官方产品，与游戏研发、发行、运营方无关。

<p align="center">
  <img src="docs/images/banner.png" alt="OSL — 开放空间单机 / 自建联机启动器" width="100%">
</p>

## 为什么是 OSL

官方停运之后，最让人舍不得的往往不是登录按钮，而是账号里还有没逛完的家园、没抽完的卡池、没来得及用完的道具。OSL 把启动、账号、存档、游戏时间与道具发放这一整套环节放到本地，让一个已经关服的游戏，仍然能在自己的电脑上继续运行。

它不是一个私服，也不是官方服务端；它只负责把你自己的客户端、存档和一份本地服务端底座接起来。源码仓库中不包含游戏客户端、配置表、真实账号与存档。

## 它能做什么

- **一键启动** — 本机模式自动拉起服务端、加速代理和游戏客户端，三张状态卡实时显示端口与进程状态。
- **账号与存档** — 多账号管理、模板建号、改显示名与等级、单账号 zip 导出 / 导入、存档备份与回滚。
- **离线账号详情** — 服务端没运行时也能展开账号，查看角色、货币、库存概况和主要道具。
- **整份存档迁移** — 把 player.db、头像、模板和配置打包成一个 zip，换电脑可一键导出 / 导入，导入前自动备份。
- **首次准备清单** — 还没设置客户端路径时，启动页按三步引导选择客户端、启动本地服务和开始游戏。
- **家园与卡池时间** — 在控制台改游戏内日期，切换家园季节主题，并对照 43 轮角色池的开放时间。
- **道具目录与控制台** — 离线查看 11,000+ 件道具，按名字、id 或分类搜索与收藏；角色在线后可向背包或邮箱发放。
- **内置使用手册** — 五篇本地 HTML 手册：使用说明、家园主题、卡池时间、道具列表、常见问题；应用内打开，可打印或存为 PDF。
- **环境预检与诊断** — 启动前检查客户端、存档、端口与 mitm 证书；出现问题时导出诊断包。
- **自动更新** — 启动时检查版本，支持小更新与完整包，下载后校验 SHA-256，退出时由独立更新器覆盖安装。

## 适合谁

- 官方停运后，想继续在本地打开游戏、看看家园和角色的玩家。
- 想保留多个账号 / 存档，并定期备份到自己电脑上的玩家。
- 有游戏客户端，愿意按文档自行搭好本地环境的玩家。
- 想和朋友在同一局域网或虚拟局域网里重游的玩家。

## 界面

| 启动页 | 账号管理 |
| --- | --- |
| ![启动页](docs/images/home.png) | ![账号管理](docs/images/accounts.png) |
| 服务端 / 加速代理 / 游戏客户端三张状态卡、当前账号与游戏日期；首次准备有清单引导 | 账号管理 · 离线详情（角色、货币、库存）；模板建号 · 整份存档导出 / 导入 |

| 控制台 · 快捷发放 | 控制台 · 道具列表 |
| --- | --- |
| ![控制台快捷发放](docs/images/console.png) | ![控制台道具列表](docs/images/items.png) |
| 改游戏日期、按账号发放预设资源（邮件离线可发，工具需在线） | 11,476 件道具的搜索、分类、收藏与批量发放 |

<p align="center">
  <img src="docs/images/help.png" width="86%" alt="内置使用手册">
</p>

> 界面截图来自 v1.2（2026-12-17）。示例账号、uid、道具与存档数据均为演示用途；本机 IP 已打码。实际数据都保存在你自己的电脑上。

## 仓库内容

| 目录 | 内容 |
| --- | --- |
| `launcher/` | Electron 启动器：界面、主进程、后端管理、自动更新、账号与存档工具、帮助文档 |
| `server/of-ps/` | 单机服务端底座（来自 [byzp/of-ps](https://github.com/byzp/of-ps)，AGPL-3.0，附本地路径适配） |
| `server/ofps_headless/` | 服务端无界面入口 `run_ofps.py` 与 PyInstaller 配置 |
| `server/sdk_stub/` | 本地登录桩源码（截住 SDK 管道，写回本地登录） |
| `server/mitm/` | 本地转发层 `Redirect.py` 与说明 |
| `server/mitm_freeze/` | 把 mitmdump 打成 exe 的最小入口与配置 |
| `tools/` | 资料提取、抓包解析、SDK 管道观察等辅助脚本 |
| `legacy/` | 早期 Tk / Qt 原型，仅作历史参考，不是当前版本的一部分 |

## 没有放在仓库里的东西

以下内容属于游戏数据、个人存档或本机配置，**不随仓库分发**，需要你用自己的游戏客户端准备：

- 游戏客户端本体：`launcher.exe` 及客户端目录。
- 游戏配置表与贴图：`server/of-ps/resources/data/`、`server/of-ps/resources/swirlnoisetexture/`；获取方式见 `server/of-ps/README_zh.md`。
- 道具索引：`launcher/data/items_index.json`（由游戏配置表整理而来，用于离线道具目录）。
- 默认存档模板：`server/of-ps/templates/*.json.gz`（例如「标准存档」，是从玩家存档导出的）。
- 存档与运行数据：`player.db`、`存档/`、`日志/`、`clock.txt`。
- 真实账号配置与抓包样本：`stub_config.json`、`payload_*.json`（可能包含 token）。
- 构建产物与本地证书：`node_modules/`、`dist/`、`build/`、`*.exe`、`.venv/`、`mitmdump.exe`、mitmproxy 证书与私钥等。

`.gitignore` 已尽量覆盖这些路径；提交前仍请自行检查 `git status`。

## 快速了解

- **直接使用**：到 [Releases](https://github.com/sxx-xingxi/OpenSpaceLauncher/releases/latest) 下载完整包，解压后运行 `OpenSpace Launcher 开放空间.exe`，详见[直接使用发行版](#直接使用发行版推荐)。
- **从源码构建**：见[从源码构建（Windows）](#从源码构建windows)，适合想改代码、自行打包或排查构建问题的人。
- 许可证：[AGPL-3.0](LICENSE)。
- 致谢与参考项目、游戏权利方信息见 [NOTICE.md](NOTICE.md)。
- 使用说明：启动器内「设置 → 帮助」五篇（源文件在 `launcher/docs/`）。
- 更新源：v1.0 起更新清单与发行包已迁入本仓库，`launcher/package.json` 里的 `osl.updateUrls` 指向本仓库 `main` 分支的 `version.json`。旧仓库 `OpenSpaceLauncher-updates` 只保留过渡清单，供 0.6.x 客户端升级到 v1.0.0；过渡与发布说明见 [RELEASING.md](RELEASING.md)。

## 直接使用发行版（推荐）

不想自己搭环境，直接下载发行版即可：不需要安装 Python / Node.js，也不用自己编译。

1. 打开 [Releases](https://github.com/sxx-xingxi/OpenSpaceLauncher/releases/latest)，下载当前版本 **v1.2** 的完整包 **`OSL-1.2.zip`**（约 236 MB）。国内网络访问慢时，可使用镜像：
   - [gh-proxy 镜像](https://gh-proxy.com/https://github.com/sxx-xingxi/OpenSpaceLauncher/releases/download/v1.2/OSL-1.2.zip)
   - [ghfast 镜像](https://ghfast.top/https://github.com/sxx-xingxi/OpenSpaceLauncher/releases/download/v1.2/OSL-1.2.zip)
2. 解压到任意目录，保持 `OpenSpace Launcher 开放空间.exe`、`OSL/`、`存档/`、`日志/` 的相对位置不变。
3. 双击 `OpenSpace Launcher 开放空间.exe` 启动。首次使用请在「设置 → 常规 → 客户端路径」里选择游戏目录中的 `launcher.exe`，或点「自动检测」。
4. 首次启动后，账号与存档在 `存档/`，日志在 `日志/`；升级、换电脑时记得把这两个目录一起备份。

> Release 里同时提供 `OSL-1.2-update.zip`，那是给 1.1.0 手动更新用的小更新包；第一次使用请下载完整包 `OSL-1.2.zip`。1.1.0 用户也可以直接让启动器自动更新到 v1.2。发行版不包含游戏客户端，需要你自备一份官方 TapTap 版客户端。
>
> **版本安排**：0.6.x 发行版仍留在旧仓库 `OpenSpaceLauncher-updates`；从 v1.0.0 起，发行包、更新清单和源码统一在本仓库发布。旧仓库的 `version.json` 指向 v1.0.0，0.6.x 客户端升级到 1.0.0 后会自动改用本仓库更新源；1.0.0 及之后的版本号采用 1.x，发行版名称统一为 OSL。

想改代码、自己打包，或者排查构建问题，继续看下一节[从源码构建（Windows）](#从源码构建windows)。

## 从源码构建（Windows）

整体链路：启动器（Electron）→ `osl-backend.exe`（Python）→ `ofps-server.exe`（of-ps + headless）→ 客户端与本地代理。

### 1. 准备服务端 of-ps

1. 安装 Python 3.12，在 `server/of-ps/.venv` 建虚拟环境并安装依赖：

```powershell
python -m venv server/of-ps/.venv
.\server\of-ps\.venv\Scripts\python.exe -m pip install -r server/of-ps/requirements-server.txt pyinstaller grpcio-tools
```

2. 把游戏配置表放到 `server/of-ps/resources/data/`，染色贴图放到 `server/of-ps/resources/swirlnoisetexture/`。
3. 在 `server/of-ps/proto/` 下生成 `net_pb2.py`：

```powershell
cd server/of-ps/proto
..\.venv\Scripts\python.exe -m grpc_tools.protoc -I. --python_out=. net.proto
cd ../../ofps_headless
```

如果本机已装 `protoc`，也可以直接执行 `protoc net.proto --python_out .`。

4. 编译无界面服务端（目录 `server/ofps_headless`）：

```powershell
..\of-ps\.venv\Scripts\python.exe -m PyInstaller --noconfirm ofps-server.spec
```

产物为单文件 `server/ofps_headless/dist/ofps-server.exe`，已包含服务端代码与 `resources`。

### 2. 准备 mitm

1. 安装 `mitmproxy`，或按 `server/mitm_freeze/README` 编译 `mitmdump.exe`。
2. 把 `mitmdump.exe`、`conf`、`mitmproxy-ca-cert.cer` 放到 `server/mitm/`（证书生成与路径见 `server/mitm/README.md`）。

### 3. 编译 sdk_stub（可选但通常需要）

在 `server/sdk_stub` 下执行：

```powershell
pyinstaller --noconfirm PCSDKUI.spec
```

产物在 `server/sdk_stub/dist/PCSDKUI/`。默认账号为示例值，按需复制 `stub_config.example.json` 为 `stub_config.json` 修改。

### 4. 构建启动器

1. 在 `launcher` 下安装依赖：`npm install`。若之后 `npm start` 提示 Electron 未安装（`node_modules/electron/dist` 不存在），执行 `node node_modules/electron/install.js` 下载开发态二进制；此步骤不影响打包，`electron-builder` 会自行下载所需的 Electron。
2. 准备 `launcher/data/items_index.json`（道具索引，格式为 `{"common":[...],"rare":[...]}`；可从游戏配置表整理）。
3. 编译后端：在 `launcher/tools` 下执行（spec 里的入口是 `../backend/osl_backend.py`）：

```powershell
pyinstaller --noconfirm --distpath ../build/backend --workpath ../build/pyi/osl-backend osl-backend.spec
```

产物应在 `launcher/build/backend/osl-backend.exe`（`package.json` 的 `extraResources` 依赖这个路径）。
4. 打包：在 `launcher/tools` 下执行：

```powershell
powershell -ExecutionPolicy Bypass -File .\pack_onedir.ps1
```

脚本会依次调用 electron-builder、编译 `OSLUpdater.exe` / 外层启动器，并把服务端、资源、默认模板、文档装进 `build/pkg/OSL-<版本>/`，最后生成完整包与更新包。

### 5. 开发态运行

在 `launcher` 下执行 `npm start`（或运行 `run.cmd`，需要已 `npm install`）。可通过环境变量指定：

| 变量 | 作用 |
| --- | --- |
| `OSL_PY` | 开发态后端 Python 路径（默认 `python`） |
| `OSL_PKG_ROOT` / `OSL_DATA_DIR` | 覆盖包根 / 数据目录，便于隔离测试 |
| `OSL_UPDATE_URL` / `OSL_UPDATE_URLS` | 覆盖更新清单地址（调试更新用） |
| `OFPS_DATA` / `OFPS_RES` / `OFPS_LOG_DIR` | 服务端数据、资源、日志目录 |

更多可变项可在 `launcher/main/main.js`、`launcher/backend/osl_ops.py` 中查看。

## 更新清单格式

`version.json` 为 `schema: 1`，至少包含：`latest`、`full`（`url` 或 `urls`、`size`、`sha256`）；小更新可另给 `patch`（额外需要 `base` 与 `electron`），只有当 `patch.base` 等于当前版本且 Electron 版本匹配时才会使用小更新，否则走完整包。`launcher/tools/version.example.json` 是示例。

## 许可与声明

- 本项目源码以 **AGPL-3.0** 发布，见 [LICENSE](LICENSE)。
- 参考过的项目、游戏权利方与素材归属见 [NOTICE.md](NOTICE.md)。
- 游戏客户端、美术、音频、配置表等权利归原权利方所有；本项目不包含游戏客户端本体，仅供个人留存与研究，不作商业用途，请勿二次分发游戏素材。
