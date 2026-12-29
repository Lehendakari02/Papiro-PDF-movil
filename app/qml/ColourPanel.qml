import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Any colour, with the finger: the bar chooses which, the square how light
// and how strong.
Popup {
    id: panel
    required property var app
    property var answer: null
    property real hue: 0
    property real strength: 1
    property real light: 1
    readonly property color colour: Qt.hsva(hue, strength, light, 1)
    objectName: "colourPanel"
    function ask(now, then) {
        var c = Qt.color(now || "#d32f2f")
        hue = Math.max(0, c.hsvHue); strength = c.hsvSaturation; light = c.hsvValue
        answer = then
        open()
    }
    modal: true
    anchors.centerIn: parent
    padding: 16
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    contentItem: Column {
        spacing: 14
        width: Math.min(panel.app.width - 64, 320)
        Rectangle {
            id: square
            objectName: "color-cuadro"
            width: parent.width; height: Math.min(200, panel.app.height * 0.35)
            color: Qt.hsva(panel.hue, 1, 1, 1)
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "white" }
                    GradientStop { position: 1; color: "#00ffffff" }
                }
            }
            Rectangle {
                anchors.fill: parent
                gradient: Gradient {
                    GradientStop { position: 0; color: "#00000000" }
                    GradientStop { position: 1; color: "black" }
                }
            }
            Rectangle {
                width: 26; height: 26; radius: 13
                x: panel.strength * parent.width - 13; y: (1 - panel.light) * parent.height - 13
                color: panel.colour
                border.width: 3; border.color: "white"
            }
            MouseArea {
                anchors.fill: parent
                preventStealing: true
                function take(mouse) {
                    panel.strength = Math.max(0, Math.min(1, mouse.x / width))
                    panel.light = 1 - Math.max(0, Math.min(1, mouse.y / height))
                }
                onPressed: (mouse) => take(mouse)
                onPositionChanged: (mouse) => take(mouse)
            }
        }
        Rectangle {
            objectName: "color-tono"
            width: parent.width; height: 32; radius: 16
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#ff0000" }
                GradientStop { position: 0.167; color: "#ffff00" }
                GradientStop { position: 0.333; color: "#00ff00" }
                GradientStop { position: 0.5; color: "#00ffff" }
                GradientStop { position: 0.667; color: "#0000ff" }
                GradientStop { position: 0.833; color: "#ff00ff" }
                GradientStop { position: 1; color: "#ff0000" }
            }
            Rectangle {
                width: 32; height: 32; radius: 16
                x: panel.hue * (parent.width - 32)
                color: Qt.hsva(panel.hue, 1, 1, 1)
                border.width: 3; border.color: "white"
            }
            MouseArea {
                anchors { fill: parent; topMargin: -8; bottomMargin: -8 }
                preventStealing: true
                function take(mouse) { panel.hue = Math.max(0, Math.min(0.999, (mouse.x - 16) / (width - 32))) }
                onPressed: (mouse) => take(mouse)
                onPositionChanged: (mouse) => take(mouse)
            }
        }
        Item {
            width: parent.width; height: 48
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: 40; height: 40; radius: 20
                color: panel.colour
                border.width: 1; border.color: "#33000000"
            }
            Row {
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    font.capitalization: Font.MixedCase
                    onClicked: panel.close()
                }
                Button {
                    objectName: "color-usar"
                    text: qsTr("Usar"); flat: true; focusPolicy: Qt.NoFocus
                    font.capitalization: Font.MixedCase
                    onClicked: {
                        var then = panel.answer
                        panel.close()
                        if (then) then(panel.colour.toString())
                    }
                }
            }
        }
    }
}
