import QtQuick
import QtQuick.Shapes

// ✓, ✗ or ● as they are drawn on the page (app/core/stamps.py of the desktop
// program, mark_order): the same shape on the screen and on the paper.
Shape {
    id: mark
    property string kind: "check"
    property color colour: "#1a1a1a"
    readonly property real half: Math.min(width, height) / 2
    readonly property real pen: Math.max(1, half * 0.28)
    preferredRendererType: Shape.CurveRenderer
    function at(x, y) { return Qt.point(width / 2 + half * x, height / 2 + half * y) }
    readonly property var first: kind === "check" ? [at(-0.8, 0), at(-0.2, 0.7), at(0.9, -0.8)]
                                 : kind === "cross" ? [at(-0.75, -0.75), at(0.75, 0.75)] : []
    readonly property var second: kind === "cross" ? [at(-0.75, 0.75), at(0.75, -0.75)] : []
    ShapePath {
        strokeColor: mark.first.length ? mark.colour : "transparent"; strokeWidth: mark.pen; fillColor: "transparent"
        capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
        PathPolyline { path: mark.first }
    }
    ShapePath {
        strokeColor: mark.second.length ? mark.colour : "transparent"; strokeWidth: mark.pen; fillColor: "transparent"
        capStyle: ShapePath.RoundCap
        PathPolyline { path: mark.second }
    }
    Rectangle {
        visible: mark.kind === "dot"
        anchors.centerIn: parent
        width: mark.half * 1.1; height: width; radius: width / 2
        color: mark.colour
    }
}
