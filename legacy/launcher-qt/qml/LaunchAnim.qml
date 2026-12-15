import QtQuick

Item {
    id: anim
    width: 112
    height: 112
    implicitWidth: 112
    implicitHeight: 112

    property bool spinning: true
    property real fillT: 0.0      // 0..1 补缺口
    property real morphT: 0.0     // 0..1 摊成对勾
    property bool done: morphT > 0.999

    readonly property var checkPts: [[37.5, 57.5], [49.0, 70.5], [74.5, 38.5]]
    readonly property real circOut: 201.06
    readonly property real circIn: 131.95

    property real ang: 0

    Timer {
        interval: 16; running: anim.spinning; repeat: true
        onTriggered: { anim.ang += 0.016 * 240; canvas.requestPaint() }
    }
    onFillTChanged: canvas.requestPaint()
    onMorphTChanged: canvas.requestPaint()

    function poly(pts, n) {            // 折线按总长等距重采样 n 点
        var seg = [], total = 0, i
        for (i = 0; i < pts.length - 1; i++) {
            var dx = pts[i + 1][0] - pts[i][0], dy = pts[i + 1][1] - pts[i][1]
            var d = Math.sqrt(dx * dx + dy * dy)
            seg.push(d); total += d
        }
        var out = []
        for (var k = 0; k < n; k++) {
            var target = total * k / (n - 1), acc = 0, j = 0
            while (j < seg.length - 1 && acc + seg[j] < target) { acc += seg[j]; j++ }
            var f = seg[j] === 0 ? 0 : (target - acc) / seg[j]
            out.push([pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f,
                      pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f])
        }
        return out
    }

    Canvas {
        id: canvas
        anchors.fill: parent
        width: 112; height: 112

        onPaint: {
            var ctx = getContext("2d")
            ctx.reset()
            var cx = 56, cy = 56
            var R = 32, r = 21
            var col = "#3fa8b8"

            if (anim.morphT <= 0) {
                // 外圈
                ctx.lineWidth = 4
                ctx.lineCap = "round"
                ctx.strokeStyle = col
                ctx.globalAlpha = 1
                var dashOut = 58 + anim.fillT * (201.06 - 58)
                var a0 = (anim.ang % 360) * Math.PI / 180
                var sw = dashOut / R
                ctx.beginPath()
                ctx.arc(cx, cy, R, a0, a0 + sw, false)
                ctx.stroke()

                // 内圈（反向，补缺口时淡出）
                ctx.strokeStyle = "#9ed9e4"
                ctx.globalAlpha = 1 - anim.fillT
                var dashIn = 40 + anim.fillT * (131.95 - 40)
                var b0 = (-anim.ang * 327 / 240) * Math.PI / 180
                var sw2 = dashIn / r
                ctx.beginPath()
                ctx.arc(cx, cy, r, b0, b0 + sw2, false)
                ctx.stroke()
                ctx.globalAlpha = 1
            } else {
                // 摊成对勾
                var pts = anim.poly(anim.checkPts, 96)
                var t = anim.morphT
                var ease = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2
                ctx.lineWidth = 5.4 + (9.2 - 5.4) * ease
                ctx.lineCap = "round"
                ctx.lineJoin = "round"
                ctx.strokeStyle = "#33a06b"
                ctx.beginPath()
                for (var i = 0; i < pts.length; i++) {
                    // 从圆环轮廓向对勾插值
                    var ang0 = (anim.ang % 360) * Math.PI / 180
                    var ra = ang0 + Math.PI * 2 * i / pts.length
                    var px = cx + Math.cos(ra) * R
                    var py = cy + Math.sin(ra) * R
                    var x = px + (pts[i][0] - px) * ease
                    var y = py + (pts[i][1] - py) * ease
                    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y)
                }
                ctx.stroke()
            }
        }
    }

    function startSpin() { spinning = true; fillT = 0; morphT = 0 }
    function succeed() {
        spinning = false
        fillAnim.restart()
    }
    function reset() { spinning = false; fillT = 0; morphT = 0; canvas.requestPaint() }

    NumberAnimation {
        id: fillAnim
        target: anim; property: "fillT"; from: 0; to: 1; duration: 250
        onFinished: morphAnim.restart()
    }
    NumberAnimation {
        id: morphAnim
        target: anim; property: "morphT"; from: 0; to: 1; duration: 850
    }
}
