import QtQuick
import QtQuick.Shapes

// A line icon drawn on a 24 x 24 grid (paths in SVG notation), so it is
// sharp at any size and takes the colour it is given.
Shape {
    id: icon
    property string path
    property string filled: ""
    property color colour: "#1f1f1f"
    width: 24; height: 24
    preferredRendererType: Shape.CurveRenderer
    ShapePath {
        strokeColor: icon.colour; strokeWidth: 2; fillColor: "transparent"
        capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
        PathSvg { path: icon.path }
    }
    ShapePath {
        strokeColor: "transparent"; fillColor: icon.filled ? icon.colour : "transparent"
        PathSvg { path: icon.filled || "M0 0" }
    }
}
