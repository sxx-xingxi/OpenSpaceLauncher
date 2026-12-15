import QtQuick

Rectangle {
    id: root
    width: 996; height: 636
    color: "transparent"

    property int pageIndex: 0
    property int subIndex: 0
    onSubIndexChanged: if (pageLoader.item && pageLoader.item.navIndex !== undefined) pageLoader.item.navIndex = subIndex
    readonly property var pages: ["启动", "账号", "控制台", "设置"]
    readonly property var pageIcons: ["play", "user", "terminal", "sliders"]

    // 阴影
    Rectangle {
        anchors.fill: shell
        anchors.margins: -2
        anchors.topMargin: 0
        radius: 12
        color: "#1a000000"
        visible: false
    }

    // 窗体
    Rectangle {
        id: shell
        anchors.fill: parent
        anchors.margins: 8
        radius: 10
        color: Theme.pageBg
        clip: true

        // 顶栏
        Item {
            id: topBar
            width: parent.width; height: 46
            anchors.top: parent.top

            Rectangle {
                anchors.fill: parent
                radius: 10
                color: Theme.brand
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#2f93a1" }
                    GradientStop { position: 1.0; color: "#257785" }
                }
            }
            Rectangle {
                anchors.left: parent.left; anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 12
                color: Theme.brandDk
            }

            MouseArea {
                anchors.fill: parent
                property real sx: 0
                property real sy: 0
                property bool dragging: false
                onPressed: { sx = mouse.screenX; sy = mouse.screenY; dragging = true }
                onReleased: dragging = false
                onPositionChanged: {
                    if (!dragging) return
                    api.moveBy(mouse.screenX - sx, mouse.screenY - sy)
                }
            }

            Text {
                anchors.left: parent.left; anchors.leftMargin: 18
                anchors.verticalCenter: parent.verticalCenter
                text: "OSL · 开放空间"
                font.family: Theme.uiFont; font.pixelSize: 19; font.bold: true
                color: "white"
            }

            Row {
                anchors.horizontalCenter: topBar.horizontalCenter
                anchors.verticalCenter: topBar.verticalCenter
                spacing: 6
                Repeater {
                    model: root.pages
                    delegate: Rectangle {
                        required property int index
                        required property string modelData
                        width: 84; height: 30; radius: 15
                        color: root.pageIndex === index ? "white" : "transparent"
                        Row {
                            anchors.centerIn: parent
                            spacing: 5
                            Icon {
                                anchors.verticalCenter: parent.verticalCenter
                                name: root.pageIcons[parent.parent.index]; size: 13
                                color: root.pageIndex === parent.parent.index ? Theme.brand : Qt.rgba(1, 1, 1, 0.93)
                            }
                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: modelData
                                font.family: Theme.uiFont
                                font.pixelSize: 12
                                font.bold: root.pageIndex === parent.parent.index
                                color: root.pageIndex === parent.parent.index ? Theme.brand : Qt.rgba(1, 1, 1, 0.93)
                            }
                        }
                        MouseArea {
                            anchors.fill: parent
                            onClicked: root.pageIndex = parent.index
                        }
                    }
                }
            }

            Row {
                anchors.right: parent.right; anchors.rightMargin: 10
                anchors.verticalCenter: parent.verticalCenter
                spacing: 4
                Repeater {
                    model: ["min", "close"]
                    delegate: Rectangle {
                        required property string modelData
                        width: 30; height: 30; radius: 6
                        color: m.containsMouse ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                        Text {
                            anchors.centerIn: parent
                            text: modelData === "min" ? "-" : "\u2715"
                            font.family: Theme.uiFont; font.pixelSize: 13
                            color: Qt.rgba(1, 1, 1, 0.92)
                        }
                        MouseArea {
                            id: m
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: parent.modelData === "min" ? api.minimize() : api.closeWindow()
                        }
                    }
                }
            }
        }

        // 页面
        Loader {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: topBar.bottom
            anchors.bottom: parent.bottom
            id: pageLoader
            source: ["StartPage.qml", "AccountPage.qml", "ConsolePage.qml", "SettingsPage.qml"][root.pageIndex]
        }
    }
}
