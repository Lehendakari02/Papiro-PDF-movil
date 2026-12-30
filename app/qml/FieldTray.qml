import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// The kinds of field «Crear formulario» can put, to choose with one touch.
Popup {
    id: tray
    required property var app
    objectName: "fieldTray"
    modal: true
    dim: false
    x: (app.width - width) / 2
    y: app.height - app.barHeight - height - 8
    padding: 8
    background: Rectangle { color: tray.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onOpened: places.restart()
    Timer {
        id: places
        interval: 300
        onTriggered: { for (var i = 0; i < choices.count; i++) tray.app.report(choices.itemAt(i).objectName, choices.itemAt(i)) }
    }
    contentItem: Grid {
        id: grid
        width: Math.min(tray.app.width - 32, 400)
        columns: 4
        Repeater {
            id: choices
            model: tray.app.fieldKinds
            delegate: ToolButton {
                id: choice
                required property string modelData
                objectName: "tipo-" + modelData
                width: Math.floor(Math.min(tray.app.width - 32, 400) / 4); height: 68
                Accessible.name: tray.app.fieldNames[modelData]
                Rectangle {
                    visible: tray.app.fieldKind === choice.modelData
                    anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 4 }
                    width: 56; height: 32; radius: 16
                    color: tray.app.accentColor
                    opacity: 0.25
                }
                contentItem: Item {
                    LineIcon {
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                        path: tray.app.fieldIcons[choice.modelData]
                        colour: tray.app.inkColor
                    }
                    Label {
                        anchors { bottom: parent.bottom; bottomMargin: 6; left: parent.left; right: parent.right; margins: 2 }
                        text: tray.app.fieldNames[choice.modelData]
                        horizontalAlignment: Text.AlignHCenter
                        fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
                        font.pixelSize: 13
                        color: tray.app.inkColor
                    }
                }
                onClicked: { tray.close(); tray.app.takeField(modelData) }
            }
        }
    }
}
