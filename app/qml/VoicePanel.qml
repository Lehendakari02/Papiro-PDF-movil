import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// The speed of the voice, and which one reads.
Popup {
    id: panel
    objectName: "voicePanel"
    required property var app
    readonly property var reading: app.reader ? app.reader.reading : null  // (null while the PDF closes)
    readonly property var voices: reading ? reading.voiceList : []
    modal: true
    dim: false
    x: (app.width - app.sheetWidth) / 2
    y: app.height - height
    width: app.sheetWidth
    padding: 12
    bottomPadding: 12 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onOpened: { report.restart(); list.positionViewAtIndex(Math.max(0, voices.findIndex((v) => v[3])), ListView.Contain) }
    Timer {
        id: report
        interval: 300
        onTriggered: { for (var i = 0; i < speeds.count; i++) panel.app.report(speeds.itemAt(i).objectName, speeds.itemAt(i)) }
    }
    component Pick: AbstractButton {
        id: pick
        property bool now: false
        implicitWidth: label.implicitWidth + 24
        height: 48
        background: Rectangle {
            radius: 10
            color: pick.now ? Qt.alpha(panel.app.accentColor, 0.25) : pick.pressed ? "#18000000" : "transparent"
            border.width: pick.now ? 2 : 0; border.color: panel.app.accentColor
        }
        contentItem: Label {
            id: label
            text: pick.text
            font.pixelSize: 16
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: panel.app.inkColor
        }
    }
    contentItem: Column {
        spacing: 8
        Label { leftPadding: 8; text: qsTr("Velocidad"); font.pixelSize: 16; font.bold: true; color: panel.app.inkColor }
        Flow {
            width: parent.width
            Repeater {
                id: speeds
                model: panel.reading ? panel.reading.speeds : []
                delegate: Pick {
                    required property real modelData
                    objectName: "velocidad-" + modelData
                    width: panel.availableWidth / (panel.app.width < panel.app.height ? 5 : 9)
                    text: modelData.toLocaleString(Qt.locale(), "f", modelData * 2 % 1 ? 2 : modelData % 1 ? 1 : 0) + "×"
                    now: panel.reading !== null && panel.reading.speed === modelData
                    onClicked: panel.reading.setSpeed(modelData)
                }
            }
        }
        Label { leftPadding: 8; visible: list.count > 0; text: qsTr("Voz"); font.pixelSize: 16; font.bold: true; color: panel.app.inkColor }
        ListView {
            id: list
            width: parent.width
            height: Math.min(contentHeight, panel.app.height * 0.35)
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: panel.voices
            ScrollIndicator.vertical: ScrollIndicator { }
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "voz-" + index
                width: list.width; height: 52
                // «español (España) 2»: the phone names its voices in code.
                text: {
                    var number = 1
                    for (var i = 0; i < index; i++)
                        if (panel.voices[i][1] === modelData[1] && panel.voices[i][2] === modelData[2]) number++
                    return modelData[1] + (modelData[2] ? " (" + modelData[2] + ")" : "") + " · " + number
                }
                font.bold: modelData[3]
                onClicked: panel.reading.chooseVoice(modelData[0])
                LineIcon {
                    visible: modelData[3]
                    anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    path: "M5 12.5l4.5 4.5L19 7.5"; colour: panel.app.accentColor
                }
            }
        }
        Label {
            width: parent.width
            leftPadding: 8; rightPadding: 8
            text: qsTr("Son las voces de tu móvil: el texto no sale de él. Se añaden más en los ajustes de Android, en «Salida de texto a voz».")
            wrapMode: Text.WordWrap
            font.pixelSize: 13
            color: panel.app.mutedColor
        }
    }
}
