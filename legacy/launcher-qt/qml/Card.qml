import QtQuick

Rectangle {
    property int pad: 14
    default property alias content: inner.data

    radius: Theme.radius
    color: Theme.cardBg
    border.color: Theme.line
    border.width: 1

    Column {
        id: inner
        anchors.fill: parent
        anchors.margins: pad
        spacing: 8
    }
}
