import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// What «Anotar» can put on the page, to choose with one touch: over the
// bottom bar, near the thumb.
Popup {
    id: tray
    required property var app
    objectName: "toolTray"
    modal: true
    dim: false
    x: (app.width - width) / 2
    y: app.height - app.barHeight - height - 8
    padding: 8
    background: Rectangle { color: tray.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onOpened: reportTray.restart()
    Timer {
        id: reportTray
        interval: 300
        onTriggered: { for (var i = 0; i < choices.count; i++) tray.app.report(choices.itemAt(i).objectName, choices.itemAt(i)) }
    }
    contentItem: ScrollView {
        contentWidth: availableWidth
        implicitWidth: Math.min(tray.app.width - 32, tray.app.width < tray.app.height ? 400 : 520)  // on its side, room for the longest names
        implicitHeight: Math.min(grid.implicitHeight, tray.app.height - tray.app.barHeight - tray.app.topCover - 40)
        Grid {
            id: grid
            width: parent.width
            columns: tray.app.width < tray.app.height ? 4 : 5
            Repeater {
                id: choices
                model: tray.app.toolKinds
                delegate: ToolButton {
                    id: choice
                    required property string modelData
                    readonly property bool now: tray.app.tool === modelData
                    objectName: "herramienta-" + modelData
                    width: grid.width / grid.columns; height: 68
                    Accessible.name: tray.app.toolNames[modelData]
                    Rectangle {
                        visible: choice.now
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 4 }
                        width: 56; height: 32; radius: 16
                        color: tray.app.accentColor
                        opacity: 0.25
                    }
                    contentItem: Item {
                        LineIcon {
                            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                            path: tray.app.toolIcons[choice.modelData]
                            colour: tray.app.inkColor
                        }
                        Label {
                            anchors { bottom: parent.bottom; bottomMargin: 6; left: parent.left; right: parent.right; margins: 2 }
                            text: tray.app.toolNames[choice.modelData]
                            horizontalAlignment: Text.AlignHCenter
                            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
                            font.pixelSize: 13
                            color: tray.app.inkColor
                        }
                    }
                    onClicked: {
                        tray.close()
                        tray.app.takeTool(modelData)
                    }
                }
            }
        }
    }
}
