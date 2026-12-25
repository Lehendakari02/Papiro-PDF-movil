import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Shapes

// Drawing one's signature (or initials) with the finger, once: it is kept in
// the app and then put on any PDF with a touch.
Popup {
    id: pad
    required property var app
    property string kind: "firma"        // or "iniciales"
    signal kept()
    objectName: "signaturePad"
    modal: true
    closePolicy: Popup.NoAutoClose       // a slip outside must not lose the drawing
    width: Math.min(app.width - 24, 640)
    x: (app.width - width) / 2
    y: Math.max(app.statusBar + 8, (app.height - height) / 2)
    padding: 16
    background: Rectangle { color: pad.app.barColor; radius: 16 }
    property var strokes: []
    onAboutToShow: strokes = []
    onOpened: places.restart()
    Timer {
        id: places
        interval: 400
        onTriggered: {
            pad.app.report("papel-firma", paper)
            pad.app.report("guardar-firma", keepButton)
            pad.app.report("borrar-firma", againButton)
        }
    }
    Column {
        width: parent.width
        spacing: 10
        Label {
            text: pad.kind === "iniciales" ? qsTr("Iniciales con el dedo") : qsTr("Firma con el dedo")
            font.pixelSize: 20
            color: pad.app.inkColor
        }
        Rectangle {
            id: paper
            objectName: "papel-firma"
            width: parent.width
            height: Math.min(width * 0.5, pad.app.height - pad.app.statusBar - 190)
            color: "white"
            radius: 8
            border.width: 1; border.color: "#c9c4ba"
            clip: true
            Rectangle {  // the line to sign on
                x: 24; width: parent.width - 48; height: 1
                y: parent.height * 0.75
                color: "#c9c4ba"
            }
            Repeater {
                model: pad.strokes
                Shape {
                    required property var modelData
                    anchors.fill: parent
                    preferredRendererType: Shape.CurveRenderer
                    ShapePath {
                        strokeColor: "#1a237e"; strokeWidth: 3.2; fillColor: "transparent"
                        capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                        PathPolyline { path: modelData.map(function (p) { return Qt.point(p[0], p[1]) }) }
                    }
                }
            }
            MouseArea {
                anchors.fill: parent
                preventStealing: true
                function add(mouse, fresh) {
                    var all = pad.strokes.slice()
                    var point = [Math.max(0, Math.min(width, mouse.x)), Math.max(0, Math.min(height, mouse.y))]
                    if (fresh || !all.length) all.push([point])
                    else all[all.length - 1] = all[all.length - 1].concat([point])
                    pad.strokes = all
                }
                onPressed: (mouse) => add(mouse, true)
                onPositionChanged: (mouse) => add(mouse, false)
            }
        }
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            text: pad.kind === "iniciales" ? qsTr("Se guardan solo en este móvil.")
                  : qsTr("Se guarda solo en este móvil. Es una firma dibujada, no un certificado digital.")
            font.pixelSize: 13
            color: pad.app.mutedColor
        }
        Row {
            anchors.right: parent.right
            Button {
                text: qsTr("Cancelar"); flat: true; font.capitalization: Font.MixedCase
                objectName: "cancelar-firma"
                onClicked: pad.close()
            }
            Button {
                id: againButton
                objectName: "borrar-firma"
                text: qsTr("Otra vez"); flat: true; font.capitalization: Font.MixedCase
                enabled: pad.strokes.length > 0
                onClicked: pad.strokes = []
            }
            Button {
                id: keepButton
                objectName: "guardar-firma"
                text: qsTr("Guardar"); flat: true; font.capitalization: Font.MixedCase
                enabled: pad.strokes.length > 0
                Material.foreground: Material.accent
                onClicked: {
                    if (!pad.app.reader.forms.keepSignature(pad.kind, pad.strokes, paper.width, paper.height)) return
                    pad.close()
                    pad.kept()
                }
            }
        }
    }
}
