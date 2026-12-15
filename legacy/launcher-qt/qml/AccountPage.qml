import QtQuick
import QtQuick.Controls

Item {
    id: page
    property var navItems: ["账号管理", "存档模板"]
    property var navIcons: ["users", "archive", "chevron"]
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

        Text {
            anchors.left: parent.left; anchors.leftMargin: 16
            anchors.bottom: parent.bottom; anchors.bottomMargin: 14
            text: "5 个账号"
            font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted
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
            width: parent.width; spacing: 12

            Column {
                width: col.width; spacing: 8
                visible: page.navIndex === 0

                Card {
                    width: col.width; height: 258
                    CardTitle { title: "账号管理"; hint: "5 个账号" }
                    Row {
                        width: parent.width; spacing: 8
                        Rectangle { width: 7; height: 7; radius: 4; color: Theme.ok; anchors.verticalCenter: parent.verticalCenter }
                        Text { text: "Star"; font.family: Theme.uiFont; font.pixelSize: 12; font.bold: true; color: Theme.ink }
                        Text { text: "1000001"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        Text { text: "等级 10"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        Item { width: Math.max(0, parent.width - 268); height: 1 }
                        Rectangle { width: 58; height: 24; radius: 5; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "编辑"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Rectangle { width: 58; height: 24; radius: 5; color: "white"; border.color: "#efcaca"
                            Text { anchors.centerIn: parent; text: "删除"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.bad } }
                    }
                    Row { width: parent.width; spacing: 8
                        Text { text: "uid"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "1000001"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { width: parent.width; spacing: 8
                        Text { text: "用户名"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "Star"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { width: parent.width; spacing: 8
                        Text { text: "等级"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "10（经验 200 / 1,425）"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { width: parent.width; spacing: 8
                        Text { text: "存档内容"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "标准模板 · 36 探索员 · 9,943 件道具"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { width: parent.width; spacing: 8
                        Text { text: "创建时间"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "2026-11-28 14:19"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { width: parent.width; spacing: 8
                        Text { text: "最近登录"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted; width: 74 }
                        Text { text: "2026-12-04 23:26"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                    Row { spacing: 8
                        Rectangle { width: 84; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "导出存档…"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                        Rectangle { width: 84; height: 28; radius: 6; color: "white"; border.color: Theme.line
                            Text { anchors.centerIn: parent; text: "导入存档…"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } } }
                }

                Repeater {
                    model: [["示例一号", "1000001", "等级 10"], ["示例二号", "1000002", "等级 1"]]
                    delegate: Rectangle {
                        required property var modelData
                        width: col.width; height: 34; radius: Theme.radius
                        color: Theme.cardBg; border.color: Theme.line
                        Row {
                            anchors.left: parent.left; anchors.leftMargin: 14
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8
                            Rectangle { width: 6; height: 6; radius: 3; color: Theme.muted; anchors.verticalCenter: parent.verticalCenter }
                            Text { text: parent.parent.modelData[0]; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.ink }
                            Text { text: parent.parent.modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { text: parent.parent.modelData[2]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                        }
                        Text {
                            anchors.right: parent.right; anchors.rightMargin: 14
                            anchors.verticalCenter: parent.verticalCenter
                            text: "\u203a"; font.family: Theme.uiFont; font.pixelSize: 13; color: Theme.muted
                        }
                    }
                }

                Rectangle {
                    width: 96; height: 30; radius: 6
                    color: Theme.act
                    Text { anchors.centerIn: parent
                        text: "新建账号…"
                        font.family: Theme.uiFont; font.pixelSize: 12; color: "white" }
                }

            }

            Column {
                width: col.width; spacing: 12
                visible: page.navIndex === 1

                Row {
                    width: col.width; spacing: 12
                    Repeater {
                        model: [
                            ["标准存档", "50 · 36 探索员 · 9,943 道具", "323 KB", "12-02 09:14"],
                            ["全新号", "1 级 · 8 教学任务", "0 KB", "内置"],
                            ["我的模板 20261206", "50 · 1/31", "188 KB", "12-06 11:02"]
                        ]
                        delegate: Rectangle {
                            required property var modelData
                            width: (col.width - 20) / 3; height: 180; radius: Theme.radius
                            color: Theme.cardBg; border.color: Theme.line
                            Rectangle { x: 12; y: 12; width: 38; height: 38; radius: 8; color: "#e8f5f6"
                                Text { anchors.centerIn: parent; text: "50"; font.family: Theme.uiFont; font.pixelSize: 13; font.bold: true; color: Theme.brand } }
                            Text { x: 12; y: 60; text: modelData[0]; font.family: Theme.uiFont; font.pixelSize: 12; font.bold: true; color: Theme.ink }
                            Text { x: 12; y: 80; width: parent.width - 24; text: modelData[1]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.sub; elide: Text.ElideRight }
                            Text { x: 12; y: 102; text: "大小"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { x: 58; y: 102; text: modelData[2]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                            Text { x: 12; y: 122; text: "更新时间"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                            Text { x: 72; y: 122; text: modelData[3]; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink }
                            Row {
                                x: 12; y: 146; spacing: 6
                                Rectangle { width: 72; height: 24; radius: 5; color: Theme.act
                                    Text { anchors.centerIn: parent; text: "用它建号"; font.family: Theme.uiFont; font.pixelSize: 11; color: "white" } }
                                Rectangle { width: 52; height: 24; radius: 5; color: "white"; border.color: Theme.line
                                    Text { anchors.centerIn: parent; text: "导出"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.ink } }
                                Rectangle { width: 52; height: 24; radius: 5; color: "white"; border.color: "#efcaca"
                                    Text { anchors.centerIn: parent; text: "删除"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.bad } }
                            }
                        }
                    }
                }

                Rectangle {
                    width: col.width; height: 44; radius: Theme.radius
                    color: "transparent"; border.color: Theme.line; border.width: 1
                    Text { anchors.centerIn: parent; text: "+ 新建模板 / 从文件导入…"; font.family: Theme.uiFont; font.pixelSize: 11; color: Theme.muted }
                }
            }
        }
    }
}
