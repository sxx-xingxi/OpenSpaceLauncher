import QtQuick
import QtQuick.Shapes

Item {
    id: ico
    property string name: ""
    property int size: 14
    property color color: Theme.sub
    property real weight: 2.0
    implicitWidth: size
    implicitHeight: size

    readonly property var paths: ({
        "play":     "M9 6.2 L17.6 12 L9 17.8 Z",
        "user":     "M12 12.4a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4 M5.6 19.6c.7-3.2 3.3-5 6.4-5s5.7 1.8 6.4 5",
        "terminal": "M5.2 7.4 L9.6 12 L5.2 16.6 M12.6 17h6.2",
        "gear":     "M12 8.7a3.3 3.3 0 1 0 0 6.6 3.3 3.3 0 0 0 0-6.6 M12 3.4v2.2 M12 18.4v2.2 M3.4 12h2.2 M18.4 12h2.2 M6 6l1.6 1.6 M16.4 16.4L18 18 M18 6l-1.6 1.6 M7.6 16.4L6 18",
        "bolt":     "M13.2 3.2 L6.8 13.4h4.2l-1.2 7.4 6.6-10.4h-4.2z",
        "mail":     "M4.2 7.2h15.6v9.6H4.2z M4.2 7.2 L12 13 L19.8 7.2",
        "box":      "M4.4 8.2 L12 4.4l7.6 3.8v7.6L12 19.6l-7.6-3.8z M4.4 8.2 L12 12l7.6-3.8 M12 12v7.6",
        "archive":  "M4.2 5.8h15.6v3.6H4.2z M5.8 9.4v8.8h12.4V9.4 M10 12.6h4",
        "warn":     "M12 4.4 L20 19.4H4z M12 10v4.2 M12 16.6v.8",
        "plug":     "M9 3.4v4.6 M15 3.4v4.6 M6.8 8h10.4v3.2a5.2 5.2 0 0 1-10.4 0z M12 16.6v4",
        "doc":      "M7 3.4h6.8L18 7.6v13H7z M13.8 3.4v4.2H18",
        "info":     "M12 4.4a7.6 7.6 0 1 0 0 15.2 7.6 7.6 0 0 0 0-15.2 M12 11v5.6 M12 8.2v.8",
        "users":    "M9 11.6a2.9 2.9 0 1 0 0-5.8 2.9 2.9 0 0 0 0 5.8 M3.6 19.2c.6-2.9 2.8-4.6 5.4-4.6s4.8 1.7 5.4 4.6 M16 6.2a2.6 2.6 0 0 1 0 5.2 M17.4 14.8c2 .3 3.4 1.8 3.8 4.4",
        "layers":   "M12 4.2 L20 8.2 L12 12.2 L4 8.2z M4 12.2 L12 16.2 L20 12.2 M4 16.2 L12 20.2 L20 16.2",
        "restart":  "M19.2 12a7.2 7.2 0 1 1-2.6-5.6 M19.4 4.6v4.2h-4.2",
        "pencil":   "M4.6 19.4l1.8-4.6 8.6-8.6 2.8 2.8-8.6 8.6z",
        "camera":   "M4 8.6h3.2l1.4-2h6.8l1.4 2H20v9.4H4z M12 11.6a2.6 2.6 0 1 0 0 5.2 2.6 2.6 0 0 0 0-5.2",
        "chevron":  "M9.6 6.4 L15 12 L9.6 17.6",
        "sliders":  "M4 8h5 M13 8h7 M4 16h9 M15 16h5 M11 5.6v4.8 M17 13.6v4.8"
    })

    Shape {
        width: 24; height: 24
        scale: ico.size / 24
        transformOrigin: Item.TopLeft
        visible: ico.paths[ico.name] !== undefined

        ShapePath {
            fillColor: "transparent"
            strokeColor: ico.color
            strokeWidth: ico.weight
            capStyle: ShapePath.RoundCap
            joinStyle: ShapePath.RoundJoin
            PathSvg { path: ico.paths[ico.name] === undefined ? "" : ico.paths[ico.name] }
        }
    }
}
