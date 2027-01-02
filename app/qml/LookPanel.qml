import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// How something is drawn: its colour, thickness, how much shows through it, a
// broken line and a fill. For the tool in hand and for what is already on the
// page; it only offers what the thing has.
Popup {
    id: panel
    required property var app
    property var colours: []
    property string colour
    property var look: ({})         // width, opacity, dashed, fill: only those it has
    property string names: "lapiz"  // of its buttons, for the tests: "lapiz-0"…
    signal coloured(string value)
    signal chosen(string name, var value)
    readonly property var widths: [1, 2, 4, 8]
    modal: true
    dim: false
    property bool atRight: false  // on a phone on its side: clear of what it changes
    x: app.width < app.height ? (app.width - width) / 2 : atRight ? app.width - width - 8 : 8
    y: app.height - app.barHeight - height - 8
    width: Math.min(app.width - 16, 404)
    padding: 12
    background: Rectangle { color: panel.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onOpened: { opacityBar.value = look.opacity !== undefined ? look.opacity : 1; reportLook.restart() }
    Timer {
        id: reportLook
        interval: 300
        onTriggered: {
            for (var i = 0; i < swatches.count; i++) panel.app.report(panel.names + "-" + i, swatches.itemAt(i))
            for (i = 0; i < thicknesses.count; i++) panel.app.report("grosor-" + i, thicknesses.itemAt(i))
        }
    }
    component Swatch: ToolButton {
        id: swatch
        property string shown
        Accessible.name: panel.app.colourName(shown)
        property bool now: false
        width: Math.min(panel.app.touch + 8, panel.availableWidth / 6); height: panel.app.touch + 8
        contentItem: Item {
            Rectangle {
                anchors.centerIn: parent
                width: 32; height: 32; radius: 16
                color: swatch.shown
                border.width: swatch.now ? 3 : 1
                border.color: swatch.now ? panel.app.accentColor : "#33000000"
            }
        }
    }
    contentItem: Column {
        spacing: 6
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: panel.colours.length > 0
            Repeater {
                id: swatches
                model: panel.colours
                delegate: Swatch {
                    required property string modelData
                    required property int index
                    objectName: panel.names + "-" + index
                    shown: modelData
                    now: panel.colour === modelData
                    onClicked: panel.coloured(modelData)
                }
            }
            // Any other colour.
            Swatch {
                id: other
                objectName: panel.names + "-otro"
                readonly property bool own: panel.colours.indexOf(panel.colour) < 0
                shown: own ? panel.colour : "transparent"
                now: own
                Accessible.name: qsTr("Otro color")
                LineIcon {
                    anchors.centerIn: parent
                    width: 24; height: 24
                    path: "M12 7v10 M7 12h10"
                    colour: other.own ? panel.app.clearOn(panel.colour) : panel.app.inkColor
                }
                onClicked: panel.app.askColour(panel.colour, function (value) { panel.coloured(value) })
            }
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: panel.look.width !== undefined
            Repeater {
                id: thicknesses
                model: [qsTr("Fino"), qsTr("Medio"), qsTr("Grueso"), qsTr("Muy grueso")]
                delegate: ToolButton {
                    id: thick
                    required property string modelData
                    required property int index
                    readonly property bool now: panel.look.width !== undefined
                                                && Math.abs(panel.look.width - panel.widths[index]) < 0.3
                    objectName: "grosor-" + index
                    width: panel.availableWidth / 4; height: 56
                    Accessible.name: modelData
                    Rectangle {
                        anchors.centerIn: parent
                        visible: thick.now
                        width: parent.width - 8; height: 48; radius: 12
                        color: panel.app.accentColor; opacity: 0.25
                    }
                    contentItem: Item {
                        Rectangle {
                            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 14 - height / 2 }
                            width: 36; height: [2, 4, 7, 12][thick.index]; radius: height / 2
                            color: panel.app.inkColor
                        }
                        Label {
                            anchors { bottom: parent.bottom; bottomMargin: 6; left: parent.left; right: parent.right }
                            horizontalAlignment: Text.AlignHCenter
                            text: thick.modelData
                            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
                            font.pixelSize: 12
                            color: panel.app.inkColor
                        }
                    }
                    onClicked: panel.chosen("width", panel.widths[index])
                }
            }
        }
        Row {
            visible: panel.look.opacity !== undefined
            width: parent.width
            Label {
                id: opacityName
                anchors.verticalCenter: parent.verticalCenter
                leftPadding: 8
                text: qsTr("Opacidad")
                font.pixelSize: 15
                color: panel.app.inkColor
            }
            Slider {
                id: opacityBar
                objectName: "opacidad"
                width: parent.width - opacityName.width - opacityValue.width; height: 48
                from: 0.1; to: 1; stepSize: 0.05
                Accessible.name: qsTr("Opacidad")
                onPressedChanged: if (!pressed) panel.chosen("opacity", Math.round(value * 100) / 100)
            }
            Label {
                id: opacityValue
                anchors.verticalCenter: parent.verticalCenter
                width: 52
                horizontalAlignment: Text.AlignRight; rightPadding: 8
                text: Math.round(opacityBar.value * 100) + " %"
                font.pixelSize: 14
                color: panel.app.mutedColor
            }
        }
        component Choice: Item {
            id: line
            property string name
            property string words
            visible: panel.look[name] !== undefined
            width: parent.width; height: 48
            Label {
                anchors { left: parent.left; leftMargin: 8; right: turn.left; verticalCenter: parent.verticalCenter }
                text: line.words
                font.pixelSize: 15
                elide: Text.ElideRight
                color: panel.app.inkColor
            }
            Switch {
                id: turn
                objectName: line.name
                height: parent.height
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                checked: panel.look[line.name] === true
                Accessible.name: line.words
                onToggled: panel.chosen(line.name, checked)
            }
        }
        Choice { name: "dashed"; words: qsTr("Línea discontinua") }
        Choice { name: "fill"; words: qsTr("Con relleno") }
        Choice { name: "arrow"; words: qsTr("Con una flecha") }
    }
}
