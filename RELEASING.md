# 发行与更新源说明

本项目源码仓库计划从 **v1.0** 开始作为正式发行仓库。v1.0 之前（0.6.x 阶段）的更新清单与发行包继续放在 [`OpenSpaceLauncher-updates`](https://github.com/sxx-xingxi/OpenSpaceLauncher-updates)，以保证已经安装的 0.6.2 能正常收到后续小更新。

> **当前状态（2026-12-17）**：v1.0.0 已完成切源，v1.2 已发布。本仓库根目录的 `version.json` 是当前更新清单；旧仓库 `version.json` 指向本仓库 Release 的 v1.0.0，仅作为 0.6.x 客户端的过渡清单。自 v1.1 起版本号采用 1.x，内部 Electron 包版本仍为三段式（如 1.2.0），发行包版本为 1.2；更新清单的 `latest` 使用三段式（如 1.2.0），以兼容 1.0.0 客户端。

## 当前阶段（v1.0 之前）

- 更新清单：`OpenSpaceLauncher-updates` 仓库根目录的 `version.json`。
- 发行包：`OpenSpaceLauncher-updates` 的 GitHub Releases。
- `launcher/package.json` 的 `osl.updateUrls` **保持指向旧仓库，不要提前切换**，否则 0.6.x 客户端会读不到更新清单。
- 0.6.x 的每次更新照常发布完整包与 `OSL-<版本>-update.zip`，并更新旧仓库的 `version.json`。

## v1.0 切换清单（v1.0.0 已完成）

1. 在本仓库根目录准备 `version.json`，其中 `full.urls` 与 `patch.urls` 指向本仓库 Release 的下载地址。
2. 把 `launcher/package.json` 的 `version` 升到 v1.0 对应版本号（沿用三段式，如 `1.0.0`），并将 `osl.updateUrls` 改为本仓库 `main` 分支（以实际默认分支为准）的 `version.json` 及 gh-proxy、ghfast 镜像地址。
3. 在本仓库创建 tag 与 GitHub Release，按现有命名规则上传完整包和更新包（如 `OSL-1.0.0.zip`、`OSL-1.0.0-update.zip`）。
4. 更新本 README 与 `NOTICE.md` 中的更新源和下载地址说明。
5. 旧仓库保留过渡期的 `version.json`：把 `latest` 指向 v1.0，并把 `full` / `patch` 的下载地址指向本仓库 Release。这样 0.6.x 客户端升级到 v1.0 后，新包内的 `osl.updateUrls` 会自动切到本仓库。
6. 确认旧客户端基本完成升级后，再归档或删除旧仓库。

## 注意

- `osl.updateUrls` 是打包进 `app.asar` 的，只改仓库里的 `package.json` 不会影响已经发出去的旧包；只有重新打包并发布的新版本才会使用新地址。
- 仓库需要保持 **Public**，否则 `raw.githubusercontent.com` 上的 `version.json` 无法被客户端读取。
- 每个 Release 的源码 tag 与发行包版本要对应；发布包不随 Git 提交，由 GitHub Release 附件存储。
