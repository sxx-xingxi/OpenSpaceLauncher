import QtQuick
import QtQuick.Controls

Item {
    id: page
    property var navItems: ["快捷发放", "邮件", "道具列表", "指令发放", "备份还原", "诊断包"]
    property var navIcons: ["bolt", "mail", "box", "terminal", "archive", "warn"]
    property int navIndex: 0

    // ---------- 左栏 ----------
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
                    width: parent.width; height: 40; radius: 7
                    color: page.navIndex === index ? "#ffffff" : "transparent"
                    border.color: page.navIndex === index ? Theme.line : "transparent"
                    Item {
                        x: 12; y: 0; width: parent.width - 24; height: 40
                        Icon {
                            y: 13; name: page.navIcons[parent.parent.index] !== undefined ? page.navIcons[parent.parent.index] : ""
                            size: 13
                            color: page.navIndex === parent.parent.index ? Theme.brandInk : Theme.muted
                        }
                        Text {
                            x: 20; y: 11
                            text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 12
                            color: page.navIndex === parent.parent.index ? Theme.brandInk : Theme.sub
                        }
                    }
                    MouseArea { anchors.fill: parent; onClicked: page.navIndex = parent.index }
                }
            }
        }
    }

    // ---------- 右栏 ----------
    Flickable {
        anchors.left: side.right; anchors.right: parent.right
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.leftMargin: 16; anchors.rightMargin: 32
        anchors.topMargin: 16; anchors.bottomMargin: 6
        contentWidth: width; contentHeight: col.height + 16
        clip: true
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: col
            width: parent.width
            spacing: 12

            // ================= 快捷发放 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 0

                Card {
                    width: col.width; height: 128
                    CardTitle { title: "游戏时间"; hint: "改的是客户端认的「现在」，家园主题跟着变" }
                    Row {
                        width: parent.width - 28; height: 30; spacing: 8
                        Rectangle {
                            width: parent.width - 152; height: 30; radius: 6
                            color: "white"; border.color: Theme.line
                            Text {
                                anchors.left: parent.left; anchors.leftMargin: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: "2026-08-20"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink
                            }
                        }
                        Rectangle {
                            width: 52; height: 30; radius: 6; color: Theme.act
                            Text { anchors.centerIn: parent; text: "应用"; font.family: Theme.uiFont; font.pixelSize: 12; color: "white" }
                        }
                        Rectangle {
                            width: 80; height: 30; radius: 6
                            color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "回到今天"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                        }
                    }
                    Text {
                        text: "樱花季满开用 2026-08-20；写 0 恢复真实时间。在线即时生效，不用重登。"
                        font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted
                    }
                }

                Card {
                    width: col.width; height: 344
                    CardTitle { title: "快捷发放"; hint: "" }

                    Row {
                        spacing: 8
                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: "发给"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.sub
                        }
                        Rectangle {
                            width: 150; height: 28; radius: 6
                            color: "white"; border.color: Theme.line
                            Text {
                                anchors.left: parent.left; anchors.leftMargin: 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: "Star  1000001  \u25be"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink
                            }
                        }
                    }

                    Repeater {
                        model: [["发全部资源", "21 封 / 10,123 件"],
                                ["10000 星石", "抽卡货币 · 102"],
                                ["10000 菱石", "时装货币 · 103"],
                                ["新手礼包", "点数 / 积分 / 交子 / 体力 / 经验"]]
                        delegate: Rectangle {
                            required property var modelData
                            width: parent.width - 28; height: 46; radius: 8
                            color: "#fbfdfe"; border.color: Theme.line
                            Column {
                                anchors.left: parent.left; anchors.leftMargin: 12
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text { text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 12; font.bold: true; color: Theme.ink }
                                Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            }
                            Rectangle {
                                anchors.right: parent.right; anchors.rightMargin: 10
                                anchors.verticalCenter: parent.verticalCenter
                                width: 64; height: 28; radius: 6; color: Theme.act
                                Text { anchors.centerIn: parent; text: "发放"; font.family: Theme.uiFont; font.pixelSize: 12; color: "white" }
                            }
                        }
                    }

                    Rectangle {
                        width: 78; height: 28; radius: 6
                        color: "white"; border.color: Theme.line
                        Text { anchors.centerIn: parent; text: "+ 新建"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                    }
                }
            }

            // ================= 邮件 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 1

                Card {
                    width: col.width; height: 396
                    CardTitle { title: "写邮件"; hint: "" }

                    Text { text: "收件人"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    Rectangle {
                        width: 150; height: 30; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                            text: "Star  1000001  \u25be"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                    }
                    Text { text: "标题"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    Rectangle {
                        width: parent.width - 28; height: 30; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                            text: "例如：新手礼包"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted }
                    }
                    Text { text: "正文"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    Rectangle {
                        width: parent.width - 28; height: 76; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.top: parent.top; anchors.topMargin: 9
                            text: "想说点什么都行，留空也能发。"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted }
                    }
                    Row {
                        spacing: 8
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "有效期"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        Rectangle {
                            width: 60; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "30"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                        }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "天"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    }
                    Rectangle {
                        width: parent.width - 28; height: 30; radius: 6; color: "white"; border.color: Theme.line
                        Row {
                            anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                            spacing: 8
                            Text { text: "道具 id 或名字"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted }
                            Text { text: "数量"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted }
                        }
                    }
                    Row {
                        spacing: 8
                        Rectangle { width: 76; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "+ 加一件"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Rectangle { width: 92; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "填新手礼包"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Text { anchors.verticalCenter: parent.verticalCenter; text: "也可以从「道具列表」勾好再送过来"
                            font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    }
                    Row {
                        spacing: 8
                        Rectangle { width: 64; height: 30; radius: 6; color: Theme.act
                            Text { anchors.centerIn: parent; text: "发送"; font.family: Theme.uiFont; font.pixelSize: 12; color: "white" } }
                        Rectangle { width: 76; height: 30; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "存为模板"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink } }
                    }
                }

                Card {
                    width: col.width; height: 148
                    CardTitle { title: "最近发出"; hint: "最近 5 封" }
                    Repeater {
                        model: [["新手礼包", "Star（1000001）", "12-04 23:30"],
                                ["全部资源", "Star（1000001）", "12-04 23:30"],
                                ["10000 星石", "Star（1000001）", "12-03 21:02"]]
                        delegate: Rectangle {
                            required property var modelData
                            width: parent.width - 28; height: 30; radius: 6
                            color: "#fbfdfe"; border.color: Theme.line
                            Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 12; font.bold: true; color: Theme.ink }
                            Text { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                text: modelData[2]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        }
                    }
                }
            }

            // ================= 道具列表 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 2

                Card {
                    width: col.width; height: 468; pad: 0
                    Column {
                        width: parent.width; spacing: 10
                        Item {
                            width: parent.width; height: 30
                            CardTitle { anchors.fill: parent; title: "道具列表"; hint: "11,476 件" }
                        }
                        Row {
                            spacing: 8
                            Text { anchors.verticalCenter: parent.verticalCenter; text: "发给"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.sub }
                            Rectangle {
                                width: 150; height: 28; radius: 6; color: "white"; border.color: Theme.line
                                Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                    text: "Star  1000001  \u25be"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                            }
                        }
                        Row {
                            width: parent.width; spacing: 8
                            Rectangle {
                                width: 260; height: 28; radius: 6; color: "white"; border.color: Theme.line
                                Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                    text: "搜名字或 id，例如 星石 / 102 / 交子"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            }
                            Rectangle {
                                width: 110; height: 28; radius: 6; color: "white"; border.color: Theme.line
                                Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                                    text: "全部分类  \u25be"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                            }
                            Rectangle {
                                width: 60; height: 28; radius: 6; color: Theme.act
                                Text { anchors.centerIn: parent; text: "搜索"; font.family: Theme.uiFont; font.pixelSize: 12; color: "white" }
                            }
                        }
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        Row {
                            width: parent.width; spacing: 0
                            Text { width: 28; text: "" }
                            Text { width: 150; text: "名字"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { width: 56;  text: "id";   font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { width: 64;  text: "类型"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { width: 96;  text: "持有"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; horizontalAlignment: Text.AlignRight }
                            Text { width: 70;  text: "数量"; leftPadding: 12; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        }
                        Repeater {
                            model: [["星石", "102", "货币", "1,234", true],
                                    ["菱石", "103", "货币", "56", false],
                                    ["交子", "6039", "货币", "98,000", false],
                                    ["ROTA 点数", "119", "货币", "10,000", false],
                                    ["ROTA 积分", "122", "货币", "5,000", false],
                                    ["体力", "10", "消耗品", "200", false],
                                    ["经验", "1", "消耗品", "500", false],
                                    ["能量饮料（小）", "190", "消耗品", "0", false],
                                    ["钓鱼竿", "710", "工具", "1", false]]
                            delegate: Row {
                                required property var modelData
                                width: parent.width; spacing: 0; height: 30
                                Rectangle {
                                    width: 12; height: 12; radius: 3; y: 9
                                    color: modelData[4] ? Theme.act : "white"
                                    border.color: modelData[4] ? Theme.act : Theme.line
                                }
                                Item { width: 16; height: 1 }
                                Text { width: 150; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                                Text { width: 56;  text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.sub }
                                Text { width: 64;  text: modelData[2]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.sub }
                                Text { width: 96;  text: modelData[3]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink; horizontalAlignment: Text.AlignRight }
                                Item {
                                    width: 70; height: 30
                                    Rectangle {
                                        width: 44; height: 24; radius: 5; anchors.verticalCenter: parent.verticalCenter
                                        color: "white"; border.color: Theme.line
                                        Text { anchors.centerIn: parent; text: "1"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                                    }
                                }
                            }
                        }
                        Row {
                            width: parent.width; spacing: 8
                            Text { anchors.verticalCenter: parent.verticalCenter; text: "已选 1 件"
                                font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Item { width: parent.width - 260; height: 1 }
                            Rectangle { width: 80; height: 28; radius: 6; color: "white"; border.color: Theme.line
                                Text { anchors.centerIn: parent; text: "放进邮件"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                            Rectangle { width: 80; height: 28; radius: 6; color: Theme.act
                                Text { anchors.centerIn: parent; text: "直接发放"; font.family: Theme.uiFont; font.pixelSize: 11; color: "white" } }
                        }
                    }
                }
            }

            // ================= 指令发放 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 3

                Card {
                    width: col.width; height: 112
                    CardTitle { title: "指令发放"; hint: "执行结果写在下方" }
                    Rectangle {
                        width: parent.width - 28; height: 30; radius: 6
                        color: "white"; border.color: Theme.line
                        Text { anchors.left: parent.left; anchors.leftMargin: 10; anchors.verticalCenter: parent.verticalCenter
                            text: "give all"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                    }
                    Row {
                        spacing: 8
                        Repeater {
                            model: ["give all", "clock 2026-08-20", "save"]
                            delegate: Rectangle {
                                required property string modelData
                                width: modelData.length * 7 + 18; height: 26; radius: 6
                                color: "#eef4f6"
                                Text { anchors.centerIn: parent; text: modelData
                                    font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub }
                            }
                        }
                    }
                }

                Rectangle {
                    width: col.width; height: 210; radius: 8
                    color: "#1f2a33"
                    Column {
                        anchors.fill: parent; anchors.margins: 12
                        spacing: 4
                        Text { text: "14:02:11 [OK] give all -> 已发送 21 封邮件"; font.family: "Consolas"; font.pixelSize: 11; color: "#7fd6c0" }
                        Text { text: "14:02:12 [OK] 目标账号 Star 1000001"; font.family: "Consolas"; font.pixelSize: 11; color: "#7fd6c0" }
                        Text { text: "14:02:30 [WARN] 18080 被占用，正在处理"; font.family: "Consolas"; font.pixelSize: 11; color: "#e0b36a" }
                        Text { text: "14:02:31 [OK] 代理已接管 18080"; font.family: "Consolas"; font.pixelSize: 11; color: "#7fd6c0" }
                    }
                }
            }

            // ================= 备份还原 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 4

                Card {
                    width: col.width; height: 176
                    CardTitle { title: "备份"; hint: "整个玩家库，含全部账号" }
                    Repeater {
                        model: [["备份内容", "player.db（323 KB）· 所有账号的存档都在里面"],
                                ["最近备份", "player_20261205-234012.db · 323 KB"],
                                ["现有份数", "4 份"],
                                ["自动备份", "每次停止服务端时"]]
                        delegate: Row {
                            required property var modelData
                            width: parent.width - 28; spacing: 8
                            Text { width: 74; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                        }
                    }
                    Row {
                        spacing: 8
                        Rectangle { width: 70; height: 28; radius: 6; color: Theme.act
                            Text { anchors.centerIn: parent; text: "立即备份"; font.family: Theme.uiFont; font.pixelSize: 11; color: "white" } }
                        Rectangle { width: 88; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "还原最近一次"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Rectangle { width: 76; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "打开目录"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    }
                }
            }

            // ================= 诊断包 =================
            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 5

                Card {
                    width: col.width; height: 260
                    CardTitle { title: "环境预检"; hint: "7 项 · 全部通过" }
                    Repeater {
                        model: ["客户端路径", "服务端与代理文件", "服务端端口 21000", "加速代理端口 18080",
                                "登录组件（已替换）", "mitmproxy 证书", "磁盘可写"]
                        delegate: Row {
                            required property string modelData
                            width: parent.width - 28; spacing: 8
                            Rectangle { width: 14; height: 14; radius: 7; color: "#e8f6ef"; y: 2
                                Text { anchors.centerIn: parent; text: "\u2713"; font.pixelSize: 9; color: Theme.ok } }
                            Text { text: modelData; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                        }
                    }
                    Rectangle {
                        width: 96; height: 28; radius: 6; color: Theme.act
                        Text { anchors.centerIn: parent; text: "导出诊断包"; font.family: Theme.uiFont; font.pixelSize: 11; color: "white" }
                    }
                }
            }
        }
    }
}
