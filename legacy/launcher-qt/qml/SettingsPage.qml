import QtQuick
import QtQuick.Controls

Item {
    id: page
    property var navItems: ["常规", "端口与代理", "日志", "关于"]
    property var navIcons: ["gear", "plug", "doc", "info"]
    property int navIndex: 0

    Item {
        id: side
        width: 170; height: parent.height

        Text {
            x: 16; y: 14
            text: "本页"
            font.family: Theme.uiFont; font.pixelSize: 11
            color: Theme.muted
        }

        Column {
            x: 10; y: 40
            width: 150; spacing: 2
            Repeater {
                model: page.navItems
                delegate: Rectangle {
                    required property int index
                    required property string modelData
                    width: parent.width; height: 34; radius: 7
                    color: page.navIndex === index ? "#e8f2f4" : "transparent"
                    Row {
                        x: 12; anchors.verticalCenter: parent.verticalCenter
                        spacing: 7
                        Icon {
                            anchors.verticalCenter: parent.verticalCenter
                            name: page.navIcons[parent.parent.index] !== undefined ? page.navIcons[parent.parent.index] : ""
                            size: 13
                            color: page.navIndex === parent.parent.index ? Theme.brand : Theme.muted
                        }
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 12
                            font.bold: page.navIndex === parent.parent.index
                            color: page.navIndex === parent.parent.index ? Theme.brand : Theme.sub
                        }
                    }
                    MouseArea { anchors.fill: parent; onClicked: page.navIndex = parent.index }
                }
            }
        }
    }

    Flickable {
        anchors.left: side.right; anchors.right: parent.right
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.rightMargin: 32; anchors.topMargin: 16; anchors.bottomMargin: 6
        contentWidth: width; contentHeight: col.height + 16
        clip: true
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: col
            width: parent.width - 20; spacing: 12


            // ---------- 常规 ----------
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 0

                Card {
                    width: col.width; height: 196
                    CardTitle { title: "客户端"; hint: "已找到 · 版本 2026-10-21-14-05-50" }
                    Rectangle { width: parent.width; height: 30; radius: 6; color: "white"; border.color: Theme.line
                        Text {
                            anchors.left: parent.left; anchors.leftMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            text: "选择游戏目录里的 launcher.exe"
                            font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink
                        }
                    }
                    Row {
                        width: parent.width; height: 18; spacing: 12
                        Text { text: "状态"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "已找到 · 版本 2026-10-21-14-05-50"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                    }
                    Row {
                        width: parent.width; height: 18; spacing: 12
                        Text { text: "登录组件"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "已替换（原件已备份）"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                    }
                    Rectangle { width: parent.width; height: 30; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.centerIn: parent; text: "还原登录组件"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink } }
                    Text {
                        width: parent.width; wrapMode: Text.WordWrap
                        text: "只在没开游戏时能还原；还原后单机模式需要重新一键启动。"
                        font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted
                    }
                }

                Card {
                    width: col.width; height: 124
                    CardTitle { title: "启动习惯"; hint: "" }
                    Repeater {
                        model: [["默认账号", "Star   uid 1000001"], ["启动后最小化", "关"], ["关窗口时", "停掉服务端再退出"]]
                        delegate: Row {
                            required property var modelData
                            width: parent.width; height: 22
                            Text { width: 96; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                        }
                    }
                }
            }

            // ---------- 端口与代理 ----------
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 1

                Card {
                    width: col.width; height: 176
                    CardTitle { title: "端口"; hint: "改完要重启服务端" }
                    Repeater {
                        model: [["加速代理", "18080"], ["HTTP API", "21000"], ["本机 GM", "21001（仅本机）"], ["gate", "11033"]]
                        delegate: Row {
                            required property var modelData
                            width: parent.width; height: 22
                            Text { width: 96; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                        }
                    }
                }

                Card {
                    width: col.width; height: 88
                    CardTitle { title: "系统代理"; hint: "启动设 127.0.0.1:18080，退出按快照还原" }
                    Text { text: "当前：未开启"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub }
                }
            }

            // ---------- 日志 ----------
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 2

                Card {
                    width: col.width; height: 196
                    CardTitle { title: "日志"; hint: "保留 7 天" }
                    Repeater {
                        model: ["OSL_20261206.log", "of-ps_20261206.log", "mitmproxy_20261206.log"]
                        delegate: Text {
                            required property string modelData
                            text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink
                        }
                    }
                    Row { spacing: 8
                        Rectangle { width: 78; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "打开目录"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Rectangle { width: 98; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "复制最近错误"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    }
                }
            }

            // ---------- 关于 ----------
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 3

                Card {
                    width: col.width; height: 92
                    CardTitle { title: "OSL · 开放空间"; hint: "0.1.0" }
                    Text {
                        text: "ofps-server-20261205 · 客户端 2026-10-21 快照"
                        font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub
                    }
                }

                Card {
                    width: col.width; height: 108
                    CardTitle { title: "参考过的开源项目"; hint: "" }
                    Repeater {
                        model: ["of-ps（AGPL-3.0，假服务端底座）",
                                "PCL2（界面布局与过渡节奏参考）",
                                "miaomiao-launcher（便携包结构与采集流程）"]
                        delegate: Text {
                            required property string modelData
                            text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink
                        }
                    }
                }

                Card {
                    width: col.width; height: 104
                    CardTitle { title: "开发人员"; hint: "" }
                    Repeater {
                        model: [["星晞", "设计 · 测试 · 全部产品决定"], ["小鲸鱼", "DeepSeek-V4.1-Flash · 代码实现 · 排障 · 文档"]]
                        delegate: Row {
                            required property var modelData
                            width: col.width; spacing: 12
                            Text { width: 90; height: 22; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 11
                                color: Theme.ink; font.bold: true; verticalAlignment: Text.AlignVCenter }
                            Text { width: parent.width - 100; height: 22; text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11
                                color: Theme.sub; verticalAlignment: Text.AlignVCenter }
                        }
                    }
                }

                Card {
                    width: col.width; height: 104
                    CardTitle { title: "反馈"; hint: "" }
                    Text { text: "反馈方式见主启动器「关于」页。"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub }
                }

                Card {
                    width: col.width; height: 150
                    CardTitle { title: "游戏与素材"; hint: "" }
                    Text { width: parent.width; text: "研发 上海隆匠网络（犬酱组） · 出版 重庆聚购科技发展有限公司 · 运营 四川星期零信息科技有限公司"
                        font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub; wrapMode: Text.WordWrap }
                    Text { text: "版号 国新出审〔2024〕1948 号 · ISBN 978-7-498-13977-1"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub }
                    Text { width: parent.width; text: "不包含客户端本体与美术音频，仅含导出的配置表数据，仅供个人留存，不外发、不商用。"
                        font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; wrapMode: Text.WordWrap }
                    Text { text: "官方服务器已于 2026-12-04 停运。"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                }

                Card {
                    width: col.width; height: 88
                    CardTitle { title: "维护"; hint: "" }
                    Rectangle { width: 100; height: 28; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.centerIn: parent; text: "还原登录组件"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                }
            }
        }
    }
}