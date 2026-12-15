import QtQuick

Item {
    property string title: ""
    property string hint: ""
    width: parent ? parent.width : 0
    height: 19

    Text {
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        text: parent.title
        font.family: Theme.uiFont; font.pixelSize: 13; font.weight: Font.DemiBold
        color: Theme.sub
    }
    Text {
        anchors.right: parent.right
        anchors.rightMargin: 10
        anchors.verticalCenter: parent.verticalCenter
        text: parent.hint
        font.family: Theme.uiFont; font.pixelSize: 12
        color: Theme.muted
    }
}
