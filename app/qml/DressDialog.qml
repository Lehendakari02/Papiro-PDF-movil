import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Page numbers, a text at the top or at the bottom, and a watermark, on every page.
Popup {
    id: panel
    required property var app
    required property var work
    objectName: "dressDialog"
    parent: Overlay.overlay
    modal: true
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 16
    bottomPadding: 12 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    readonly property var places: [["bottom-center", qsTr("Abajo")], ["bottom-right", qsTr("Abajo, derecha")],
                                   ["top-center", qsTr("Arriba")], ["top-right", qsTr("Arriba, derecha")]]
    readonly property var styles: ["", "{página}", "{página} / {total}"]
    property int style: 1
    property int place: 0
    property int strength: 1
    property bool diagonal: true
    property string colour: "#8c8c8c"
    property bool there: false  // there are some already
    onAboutToShow: there = work.dressed()
    onClosed: Qt.inputMethod.hide()
    component Choice: AbstractButton {
        id: choice
        property bool now
        focusPolicy: Qt.NoFocus
        font.capitalization: Font.MixedCase
        font.pixelSize: 14
        height: 48; width: Math.max(48, implicitWidth)
        leftPadding: 14; rightPadding: 14
        contentItem: Label {
            text: choice.text
            font: choice.font
            horizontalAlignment: Text.AlignHCenter
            color: panel.app.inkColor
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 10
            color: choice.now ? Qt.alpha(panel.app.accentColor, 0.25) : "transparent"
            border.width: choice.now ? 2 : 0; border.color: panel.app.accentColor
        }
    }
    component Head: Label { font.pixelSize: 14; color: panel.app.mutedColor; topPadding: 6; bottomPadding: 4 }
    contentItem: Item {
        implicitHeight: all.implicitHeight + 6 + buttons.height
        ScrollView {
            id: scroll
            anchors { left: parent.left; right: parent.right; top: parent.top; bottom: buttons.top; bottomMargin: 6 }
            contentWidth: availableWidth
            clip: true
            Column {
                id: all
                width: scroll.availableWidth
                spacing: 6
                Label { text: qsTr("Números, textos y marca de agua"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Head { text: qsTr("Número de página") }
                Flow {
                    width: parent.width
                    Repeater {
                        model: [qsTr("Sin número"), "1", "1 / %1".arg(panel.app.pageCount)]
                        delegate: Choice {
                            required property string modelData
                            required property int index
                            objectName: "numero-" + index
                            text: modelData
                            now: panel.style === index
                            onClicked: panel.style = index
                        }
                    }
                }
                Flow {
                    width: parent.width
                    visible: panel.style > 0
                    Repeater {
                        model: panel.places
                        delegate: Choice {
                            required property var modelData
                            required property int index
                            objectName: "numero-sitio-" + index
                            text: modelData[1]
                            now: panel.place === index
                            onClicked: panel.place = index
                        }
                    }
                }
                Head { text: qsTr("Texto en todas las páginas") }
                TextField {
                    id: header
                    objectName: "texto-arriba"
                    width: parent.width
                    placeholderText: qsTr("Arriba")
                    font.pixelSize: 17
                }
                TextField {
                    id: footer
                    objectName: "texto-abajo"
                    width: parent.width
                    placeholderText: qsTr("Abajo")
                    font.pixelSize: 17
                }
                Head { text: qsTr("Marca de agua") }
                TextField {
                    id: words
                    objectName: "marca-texto"
                    width: parent.width
                    placeholderText: qsTr("Sin marca. Por ejemplo, COPIA")
                    font.pixelSize: 17
                }
                Flow {
                    width: parent.width
                    visible: words.text.trim() !== ""
                    Repeater {
                        model: [qsTr("Suave"), qsTr("Normal"), qsTr("Fuerte")]
                        delegate: Choice {
                            required property string modelData
                            required property int index
                            objectName: "marca-fuerza-" + index
                            text: modelData
                            now: panel.strength === index
                            onClicked: panel.strength = index
                        }
                    }
                    Choice {
                        objectName: "marca-inclinada"
                        text: qsTr("Inclinada")
                        now: panel.diagonal
                        onClicked: panel.diagonal = !panel.diagonal
                    }
                    Choice {
                        objectName: "marca-color"
                        text: qsTr("Color")
                        now: false
                        contentItem: Row {
                            spacing: 8
                            Rectangle { width: 20; height: 20; radius: 10; color: panel.colour; anchors.verticalCenter: parent.verticalCenter }
                            Label { text: qsTr("Color"); font.pixelSize: 14; anchors.verticalCenter: parent.verticalCenter; color: panel.app.inkColor }
                        }
                        onClicked: panel.app.askColour(panel.colour, (c) => panel.colour = c)
                    }
                }
            }
        }
        Row {
            id: buttons
            anchors { right: parent.right; bottom: parent.bottom }
            Button {
                objectName: "vestir-quitar"
                visible: panel.there
                text: qsTr("Quitar los que hay"); flat: true; focusPolicy: Qt.NoFocus
                font.capitalization: Font.MixedCase
                onClicked: { panel.close(); panel.work.dress({}) }
            }
            Button {
                text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                font.capitalization: Font.MixedCase
                onClicked: panel.close()
            }
            Button {
                objectName: "vestir-poner"
                text: qsTr("Poner"); flat: true; focusPolicy: Qt.NoFocus
                Material.foreground: Material.accent
                font.capitalization: Font.MixedCase
                enabled: panel.style > 0 || (words.text + header.text + footer.text).trim() !== ""
                onClicked: {
                    panel.close()
                    panel.work.dress({ place: panel.places[panel.place][0], style: panel.styles[panel.style],
                                       text: words.text, header: header.text, footer: footer.text, color: panel.colour, diagonal: panel.diagonal,
                                       strength: [0.15, 0.3, 0.6][panel.strength] })
                }
            }
        }
    }
}
