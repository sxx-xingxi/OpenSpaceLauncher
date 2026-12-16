# NOTICE — 致谢、参考项目与权利声明

本项目能够存在，离不开下面这些项目与资料。这里写清每个项目的归属、许可和参考范围，避免误认或漏署。

## 参考过的项目

| 项目 | 作者 / 仓库 | 许可证 | 与本项目的关系 |
| --- | --- | --- | --- |
| **of-ps** | byzp / [byzp/of-ps](https://github.com/byzp/of-ps) | AGPL-3.0 | 服务端底座。本项目在其上修改与扩展（无界面入口、启动器对接、资源/数据路径适配、模板与账号工具等），同样以 AGPL-3.0 发布。 |
| **PCL2（Plain Craft Launcher 2）** | 龙腾猫跃 / [Meloong-Git/PCL](https://github.com/Meloong-Git/PCL) | 自定义许可（GitHub 未识别为标准开源许可证） | 界面观感与交互参考；未复制其源码。 |
| **miaomiao-launcher** | inori-dream / [inori-dream/miaomiao-launcher](https://github.com/inori-dream/miaomiao-launcher) | 仓库未声明许可证 | 便携包结构与数据采集流程参考；未复制其源码。 |
| **Lolo** | BanterSR / [BanterSR/Lolo](https://github.com/BanterSR/Lolo) | Apache-2.0 | 协议资料与服务端方案参考。 |

以上仅为本人理解与致谢；如权利方认为范围或署名有误，请指出，我会更正。

## 游戏与素材

《开放空间》（Over Field）由上海隆匠网络科技有限公司（犬酱组）研发，重庆聚购科技发展有限公司出版，四川星期零信息科技有限公司运营。批文号：国新出审〔2024〕1948 号；版号：ISBN 978-7-498-13977-1。

游戏客户端、美术、音频与配置表数据的版权归原权利方所有。本项目**不包含客户端本体**；发行包（非本仓库）仅包含单机运行所需的配置表与少量游戏贴图（`swirlnoisetexture`，用于染色计算）。仅供个人留存与研究，不作商业用途，请勿二次分发。官方服务器已于 2026-12-04 提前停止运营。

## 本仓库不包含的内容

- 游戏客户端本体与登录凭据；
- 游戏配置表 `server/of-ps/resources/data/`、染色贴图 `server/of-ps/resources/swirlnoisetexture/`；
- 道具索引 `launcher/data/items_index.json`；
- 玩家存档 `player.db`、默认模板 `server/of-ps/templates/*.json.gz`、运行日志与账号导出；
- 真实账号配置与抓包样本（`stub_config.json`、`payload_*.json` 等，可能含 token）；
- mitmproxy 的证书、私钥与 `conf`；
- 可执行文件与构建产物（由源码自行构建）。

这些内容需要使用者用自己持有的游戏客户端与本机环境生成，仓库不提供下载，也不应提交。

## 第三方组件

构建与运行还依赖 Electron（MIT）、mitmproxy（MIT）、protobuf（BSD-3-Clause）、PyInstaller 等各自项目；它们的许可与版权归各自作者所有。完整许可文本以各自发布包为准。

## 关于更新源

`launcher/package.json` 里的 `osl.updateUrls` 现指向本项目源码仓库 `main` 分支的 `version.json` 及其公开镜像。v1.0 起，更新清单和发行包在本仓库发布；旧仓库 `OpenSpaceLauncher-updates` 仅保留过渡清单，供 0.6.x 客户端升级到 v1.0.0，升级后客户端会自动改用本仓库更新源。过渡安排见 `RELEASING.md`。本项目按当前源码以 AGPL-3.0 发布，与更新源仓库中的发布物互相独立。
