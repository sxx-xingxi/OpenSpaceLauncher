import QtQuick

Rectangle {
    property string title: ""
    property string state: "未启动"
    property string detail: "—"
    property color dotColor: Theme.muted
    property string ago: ""

    radius: Theme.radius
    color: Theme.cardBg
    border.color: Theme.line

    Column {
        anchors.fill: parent
        anchors.margins: 12
        spacing: 3

        Row {
            width: parent.width
            spacing: 5
            Rectangle { width: 8; height: 8; radius: 4; color: parent.parent.parent.dotColor; anchors.verticalCenter: parent.verticalCenter }
            Text { text: parent.parent.parent.title; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted }
            Item { width: Math.max(0, parent.width - 150); height: 1 }
            Text { text: parent.parent.parent.ago; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted; anchors.verticalCenter: parent.verticalCenter }
        }
        Row {
            width: parent.width
            Text { text: parent.parent.parent.state; font.family: Theme.uiFont; font.pixelSize: 15; font.bold: true; color: parent.parent.parent.dotColor; topPadding: 3 }
            Item { width: Math.max(0, parent.width - 110); height: 1 }
            Text { text: parent.parent.parent.detail; font.family: Theme.uiFont; font.pixelSize: 12; color: Theme.muted; anchors.verticalCenter: parent.verticalCenter }
        }
    }
}
