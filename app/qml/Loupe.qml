import QtQuick
import QtQuick.Controls

// What the finger hides, bigger, over it: to measure to the very corner of a
// wall. It says how much it goes, and turns its cross when it has stuck to a
// line of the plan.
Rectangle {
    id: loupe
    required property var app
    required property var pages   // what it looks at
    property var spot: null       // {x, y} in the window, or null: nothing
    property bool stuck: false
    property string text
    readonly property real power: 2.5
    objectName: "lupa"
    visible: spot !== null
    width: 132; height: 132; radius: 12
    // Over the finger; near the top, on the side that is free.
    readonly property bool over: spot !== null && spot.y - height - 56 >= app.topCover + 4
    x: spot === null ? 0 : over ? Math.max(8, Math.min(app.width - width - 8, spot.x - width / 2))
                                : spot.x < app.width / 2 ? app.width - width - 8 : 8
    y: spot === null ? 0 : over ? spot.y - height - 56 : app.topCover + 8
    color: app.paperColor
    border { width: 2; color: stuck ? app.accentColor : app.mutedColor }
    ShaderEffectSource {
        anchors { fill: parent; margins: 2 }
        sourceItem: loupe.visible ? loupe.pages : null
        sourceRect: {
            if (loupe.spot === null) return Qt.rect(0, 0, 1, 1)
            var at = loupe.pages.mapFromItem(null, loupe.spot.x, loupe.spot.y)
            var wide = width / loupe.power, high = height / loupe.power
            return Qt.rect(at.x - wide / 2, at.y - high / 2, wide, high)
        }
    }
    component Hair: Rectangle { anchors.centerIn: parent; color: loupe.stuck ? loupe.app.accentColor : "#d92626" }
    Hair { width: 30; height: 1.5 }
    Hair { width: 1.5; height: 30 }
    Rectangle {
        visible: loupe.stuck
        anchors.centerIn: parent
        width: 14; height: 14
        color: "transparent"
        border { width: 2; color: loupe.app.accentColor }
    }
    Rectangle {
        visible: loupe.text !== ""
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 6 }
        width: Math.min(loupe.width - 8, said.implicitWidth + 16); height: said.implicitHeight + 6; radius: height / 2
        color: "#1f1f1f"
        Label {
            id: said
            anchors.centerIn: parent
            width: Math.min(implicitWidth, loupe.width - 20)
            text: loupe.text
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
            font.pixelSize: 16; font.bold: true
            color: "white"
        }
    }
}
