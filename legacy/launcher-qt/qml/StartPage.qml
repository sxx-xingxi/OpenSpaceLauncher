import QtQuick
import QtQuick.Controls

Item {
    id: page

    property bool busy: false
    property int pct: 0
    property string stepText: "正在准备"
    property string elapsedText: "0.0 s"
    property var steps: ["备份并替换登录组件", "启动本地服务端", "启动加速代理", "开启游戏代理", "启动游戏"]
    property int stepIndex: 0
    property real t0: 0
    property int mode: 0   // 0 本机 1 联机

    function startBusy() {
        busy = true; pct = 0; stepIndex = 0
        stepText = steps[0]; t0 = Date.now()
        anim.startSpin(); progTimer.restart(); tickTimer.restart()
    }
    function endBusy() { busy = false; anim.reset(); progTimer.stop(); tickTimer.stop() }

    Timer {
        id: progTimer; interval: 220; repeat: true
        onTriggered: {
            var targets = [8, 22, 41, 63, 80, 92, 100]
            if (page.pct >= 100) {
                progTimer.stop(); anim.succeed()
                page.stepText = "已完成"; doneTimer.restart(); return
            }
            page.stepIndex = Math.min(page.stepIndex + 1, targets.length - 1)
            page.stepText = page.steps[Math.min(page.stepIndex, page.steps.length - 1)]
            page.pct = targets[page.stepIndex]
        }
    }
    Timer { id: tickTimer; interval: 100; repeat: true; onTriggered: page.elapsedText = ((Date.now() - page.t0) / 1000).toFixed(1) + " s" }
    Timer { id: doneTimer; interval: 1400; onTriggered: page.endBusy() }

    // 左栏
    Rectangle {
        width: 300
        height: parent.height
        color: Theme.cardBg
        Rectangle { width: 1; height: parent.height; anchors.right: parent.right; color: Theme.line }
    }

    Item {
        id: side
        width: 300; height: parent.height

        Rectangle {
            id: seg
            width: 108; height: 26; radius: 13
            x: (300 - 108) / 2; y: 49
            color: "#e9f0f4"
            Row {
                anchors.fill: parent; anchors.margins: 2; spacing: 2
                Repeater {
                    model: ["本机", "联机"]
                    delegate: Rectangle {
                        required property int index
                        required property string modelData
                        width: 50; height: 22; radius: 11
                        color: page.mode === index ? "white" : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 11
                            color: page.mode === parent.index ? Theme.ink : Theme.muted
                        }
                        MouseArea { anchors.fill: parent; onClicked: page.mode = parent.index }
                    }
                }
            }
        }

        Rectangle {
            id: avatar
            width: 80; height: 80; radius: 20
            anchors.horizontalCenter: parent.horizontalCenter
            y: 144
            color: "#e8f5f6"
            Text {
                anchors.centerIn: parent
                text: "星"
                font.family: Theme.uiFont; font.pixelSize: 30; font.bold: true
                color: Theme.brandInk
            }
        }
        Text {
            anchors.horizontalCenter: avatar.horizontalCenter
            anchors.top: avatar.bottom; anchors.topMargin: 14
            text: "Star"
            font.family: Theme.uiFont; font.pixelSize: 15; font.bold: true
            color: Theme.ink
        }
        Text {
            anchors.horizontalCenter: avatar.horizontalCenter
            anchors.top: avatar.bottom; anchors.topMargin: 36
            text: "uid 1000001 · 等级 10"
            font.family: Theme.uiFont; font.pixelSize: 12
            color: Theme.muted
        }


        Column {
            anchors.left: parent.left; anchors.right: parent.right
            anchors.bottom: parent.bottom; anchors.leftMargin: 24; anchors.rightMargin: 24; anchors.bottomMargin: 16
            spacing: 24

            Rectangle {
                width: parent.width; height: 52; radius: 8
                color: page.busy ? Theme.actH : Theme.act
                Text {
                    anchors.centerIn: parent
                    text: page.busy ? "启动中…" : "启动游戏"
                    font.family: Theme.uiFont; font.pixelSize: 16; color: "white"
                }
                MouseArea { anchors.fill: parent; onClicked: if (!page.busy) page.startBusy() }
            }
            Row {
                spacing: 8
                Repeater {
                    model: ["停止游戏", "导出诊断包"]
                    delegate: Rectangle {
                        required property string modelData
                        width: 130; height: 28; radius: 6
                        color: "white"; border.color: Theme.line
                        Text {
                            anchors.centerIn: parent; text: modelData
                            font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink
                        }
                    }
                }
            }
        }

        // 启动中面板
        Rectangle {
            anchors.fill: parent
            color: Theme.pageBg
            visible: page.busy
            z: 20

            Column {
                anchors.top: parent.top; anchors.topMargin: 100
                anchors.horizontalCenter: parent.horizontalCenter
                spacing: 4

                LaunchAnim { id: anim; anchors.horizontalCenter: parent.horizontalCenter; width: 112; height: 112 }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: anim.done ? "启动完成" : "正在启动游戏"
                    font.family: Theme.uiFont; font.pixelSize: 13; font.bold: true
                    color: anim.done ? Theme.ok : Theme.ink
                }
                Text {
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "2026-10-21"
                    font.family: Theme.uiFont; font.pixelSize: 10; color: Theme.muted
                }
            }

            Column {
                anchors.top: parent.top; anchors.topMargin: 292
                anchors.horizontalCenter: parent.horizontalCenter
                width: 122; spacing: 7

                Rectangle {
                    width: parent.width; height: 4; radius: 2; color: "#dbe7ee"
                    Rectangle {
                        width: parent.width * page.pct / 100; height: parent.height; radius: 2
                        color: Theme.brand
                        Behavior on width { NumberAnimation { duration: 200; easing.type: Easing.OutCubic } }
                    }
                }
                Repeater {
                    model: [["当前步骤", page.stepText], ["已用时长", page.elapsedText], ["启动进度", page.pct + " %"]]
                    delegate: Row {
                        required property var modelData
                        spacing: 6
                        Text { text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 10; color: Theme.muted }
                        Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 10; color: Theme.ink }
                    }
                }
            }

            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 14; height: 30; radius: 6
                color: "white"; border.color: Theme.line
                visible: !anim.done
                Text { anchors.centerIn: parent; text: "取消"; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                MouseArea { anchors.fill: parent; onClicked: page.endBusy() }
            }
        }
    }

    // 右栏
    Flickable {
        anchors.left: side.right; anchors.right: parent.right
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.rightMargin: 32; anchors.topMargin: 16; anchors.bottomMargin: 6
        contentWidth: width
        contentHeight: col.height + 20
        clip: true
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

        Column {
            id: col
            width: page.width - 356
            spacing: 12

            Row {
                width: parent.width; spacing: 12
                StatusCard { width: (col.width - 24) / 3; height: 70; title: "服务端"; state: "运行中"; ago: "刚更新"; detail: "21000 · 11033"; dotColor: Theme.ok }
                StatusCard { width: (col.width - 24) / 3; height: 70; title: "加速代理"; state: "运行中"; ago: "刚更新"; detail: "18080"; dotColor: Theme.ok }
                StatusCard { width: (col.width - 24) / 3; height: 70; title: "游戏"; state: "未启动"; ago: ""; detail: "—"; dotColor: Theme.muted }
            }

            Card {
                width: col.width; height: 128
                CardTitle { title: "游戏日期"; hint: "樱花季 · 满开" }
                Text { text: "2026-08-20"; font.family: Theme.uiFont; font.pixelSize: 22; font.bold: true; color: Theme.ink }
                Row {
                    width: parent.width
                    Text { text: "游戏时间 2026-08-20 · 已偏移 108 天"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    Item { width: Math.max(0, parent.width - 240 - 76); height: 1 }
                    Rectangle {
                        width: 76; height: 28; radius: 6; color: "white"; border.color: Theme.line
                        Text { anchors.centerIn: parent; text: "回到今天"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                    }
                }
            }

            Card {
                width: col.width; height: 82
                CardTitle { title: "当前账号"; hint: "uid 1000001 · 等级 10 · 存档 23:27" }
                Text { text: "Star"; font.family: Theme.uiFont; font.pixelSize: 15; font.bold: true; color: Theme.ink }
            }

            Card {
                width: col.width; height: 136
                CardTitle { title: "在线账号"; hint: "悬停行尾可踢下线" }
                Column {
                    width: parent.width
                    spacing: 0
                    Item { width: 1; height: 18 }
                    Text { text: "Star   1000001"; font.family: Theme.uiFont; font.pixelSize: 13; color: Theme.ink }
                    Item { width: 1; height: 19 }
                    Text { text: "示例账号   1000001"; font.family: Theme.uiFont; font.pixelSize: 13; color: Theme.ink }
                }
            }

            Card {
                width: col.width; height: 124
                CardTitle { title: "最近连接"; hint: "点一行填入左边" }
                Repeater {
                    model: [["192.168.1.4", "Star", "12 ms"], ["192.168.1.7", "阿鱼", "38 ms"]]
                    delegate: Rectangle {
                        required property var modelData
                        width: parent.width; height: 30; radius: 8
                        color: Theme.cardBg; border.color: Theme.line
                        Row {
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10; spacing: 10
                            Text { text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 13; color: Theme.ink; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 13; color: Theme.muted; anchors.verticalCenter: parent.verticalCenter }
                            Item { width: Math.max(0, parent.width - 260); height: 1 }
                            Text { text: modelData[2]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ok; anchors.verticalCenter: parent.verticalCenter }
                        }
                    }
                }
            }

            Card {
                width: col.width; height: 46; pad: 12
                Row {
                    width: parent.width
                    Text { text: "本机 IP"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                    Item { width: 10; height: 1 }
                    Text { text: "192.168.1.4"; font.family: Theme.uiFont; font.pixelSize: 11; font.bold: true; color: Theme.ink }
                }
            }
        }
    }
}
