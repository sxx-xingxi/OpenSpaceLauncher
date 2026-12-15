pragma Singleton
import QtQuick

QtObject {
    // 颜色：与网页版 index.html 的 :root 一致
    readonly property color brand:       "#5cc4d2"
    readonly property color brandDk:     "#257785"
    readonly property color brandLt:     "#3fa8b8"
    readonly property color brandInk:    "#1f6f7c"
    readonly property color act:         "#2f93a1"
    readonly property color actH:        "#2a8491"
    readonly property color actP:        "#257480"
    readonly property color pageBg:      "#f2f6f9"
    readonly property color cardBg:      "#ffffff"
    readonly property color ink:         "#1d2733"
    readonly property color sub:         "#4a5a6b"
    readonly property color muted:       "#8494a6"
    readonly property color line:        "#e3ebf1"
    readonly property color ok:          "#2fa36b"
    readonly property color warn:        "#d98b2b"
    readonly property color bad:         "#c04b4b"
    readonly property color off:         "#c2ccd6"

    // 尺寸
    readonly property int radius: 8
    readonly property int radiusSm: 6
    readonly property int gap: 12
    readonly property int pad: 14

    // 字号（网页 13 / 12.5 / 12 / 11.5）
    readonly property int fsBtn: 13
    readonly property int fsBody: 12
    readonly property int fsSmall: 11

    readonly property string uiFont: "Microsoft YaHei UI"
}
