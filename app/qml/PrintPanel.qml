import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Imprimir: which pages and how they go on the paper. The printer, the
// copies and the colour, in Android's own screen (app/imprimir.py).
Popup {
    id: panel
    objectName: "printPanel"
    required property var app
    readonly property var work: app.reader.printing
    property int page: 0            // the one being read
    property bool notes: true
    property bool frame: false
    property int which: 0           // all, the one being read, some, the odd ones, the even ones
    property int perSheet: 1        // 0: a booklet; -1: a poster
    property int across: 2          // the poster: so many sheets across, and down
    property string trouble: ""
    readonly property var wanted: ({ pages: ["", String(page + 1), range.text, "", ""][which], subset: ["", "", "", "impares", "pares"][which],
                                     notes: notes, frame: frame, perSheet: perSheet, across: across, trouble: qsTr("Este móvil no puede imprimir.") })
    readonly property int sides: visible ? work.sheetsFor(wanted) : 0
    function ask(at) {
        page = at
        var last = work.options()
        notes = last.notes !== false; frame = last.frame === true
        perSheet = last.perSheet !== undefined ? last.perSheet : 1
        across = last.across || 2
        which = 0; range.text = ""; trouble = ""
        body.contentY = 0
        open()
    }
    Connections {
        target: panel.work
        function onReady() { panel.close() }
        function onFailed(why) {
            panel.trouble = why === "pages" ? qsTr("Escribe las páginas así: 1-3, 7. Tiene %1.").arg(panel.app.reader.pageCount)
                          : why === "none" ? qsTr("No hay ninguna página que imprimir.") : qsTr("No se ha podido imprimir.")
        }
    }
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); if (work.busy) work.stop() }
    Timer { id: places; interval: 400; onTriggered: [make, two].forEach((one) => { if (one.visible) panel.app.report(one.objectName, one) }) }
    modal: true
    x: (app.width - width) / 2
    // While the pages are written, at the top: clear of the keyboard.
    y: range.activeFocus ? app.statusBar + 8 : app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }

    component Heading: Label {
        leftPadding: 8; topPadding: 12; bottomPadding: 4
        font.pixelSize: 14; font.bold: true
        color: panel.app.mutedColor
    }
    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 4
        wrapMode: Text.WordWrap
        font.pixelSize: 14
        color: panel.app.mutedColor
    }
    component Choice: SwitchDelegate {
        width: parent ? parent.width : 0
        height: Math.max(52, implicitContentHeight + 16)
        leftPadding: 8; rightPadding: 8
        font.pixelSize: 16
        contentItem: Label {
            rightPadding: parent.indicator.width + 8
            text: parent.text
            font: parent.font
            wrapMode: Text.WordWrap
            verticalAlignment: Text.AlignVCenter
            color: panel.app.inkColor
        }
    }
    component Chip: Button {
        id: chip
        property bool chosen: false
        width: Math.max(48, implicitWidth); height: 48
        leftPadding: 14; rightPadding: 14
        font.pixelSize: 15; font.capitalization: Font.MixedCase
        focusPolicy: Qt.NoFocus
        Material.foreground: !chosen ? panel.app.inkColor : panel.app.night ? "#121316" : "white"
        background: Rectangle {
            radius: height / 2
            color: chip.chosen ? panel.app.accentColor : "transparent"
            border { width: chip.chosen ? 0 : 1; color: panel.app.mutedColor }
        }
    }
    component Chips: Flow {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8
        spacing: 8
    }

    component Go: Button {
        height: 52
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }

    contentItem: Item {
        implicitHeight: sheet.height + buttons.height
        Flickable {
            id: body
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: buttons.top }
            contentHeight: sheet.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: sheet
                width: body.width
                enabled: !panel.work.busy
                opacity: enabled ? 1 : 0.5
                Label { leftPadding: 8; text: qsTr("Imprimir"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Heading { text: qsTr("Páginas") }
                Chips {
                    Repeater {
                        model: [["todas", qsTr("Todas (%1)").arg(panel.app.reader.pageCount)], ["esta", qsTr("Esta")], ["algunas", qsTr("Algunas")],
                                ["impares", qsTr("Impares")], ["pares", qsTr("Pares")]]
                        Chip {
                            required property var modelData
                            required property int index
                            objectName: "imprimir-" + modelData[0]
                            text: modelData[1]
                            chosen: panel.which === index
                            onClicked: {
                                panel.which = index
                                panel.trouble = ""
                                if (index === 2) { range.forceActiveFocus(); Qt.inputMethod.show() }
                                else Qt.inputMethod.hide()
                            }
                        }
                    }
                }
                TextField {
                    id: range
                    objectName: "imprimir-paginas"
                    visible: panel.which === 2
                    x: 8
                    width: parent.width - 16
                    font.pixelSize: 16
                    placeholderText: qsTr("Por ejemplo: 1-3, 7")
                    inputMethodHints: Qt.ImhPreferNumbers | Qt.ImhNoPredictiveText
                    onAccepted: { focus = false; Qt.inputMethod.hide() }
                }
                Heading { text: qsTr("En cada cara de papel") }
                Chips {
                    Repeater {
                        id: many
                        model: [1, 2, 4, 6, 9, 16]
                        Chip {
                            required property int modelData
                            objectName: "imprimir-caben-" + modelData
                            text: String(modelData)
                            chosen: panel.perSheet === modelData
                            onClicked: panel.perSheet = modelData
                        }
                    }
                    Chip { id: two; objectName: "imprimir-folleto"; text: qsTr("Folleto"); chosen: panel.perSheet === 0; onClicked: panel.perSheet = 0 }
                    Chip { objectName: "imprimir-poster"; text: qsTr("Póster"); chosen: panel.perSheet === -1; onClicked: panel.perSheet = -1 }
                }
                Told { visible: panel.perSheet === 0; text: qsTr("Imprímelo por las dos caras, girando por el lado corto; se dobla por la mitad y se grapa.") }
                Told { visible: panel.perSheet === -1; text: qsTr("Cada página, muy grande, en varias hojas para recortar y pegar.") }
                Chips {
                    visible: panel.perSheet === -1
                    Repeater {
                        model: [2, 3, 4]
                        Chip {
                            required property int modelData
                            objectName: "imprimir-hojas-" + modelData
                            text: qsTr("%1 × %1 hojas").arg(modelData)
                            chosen: panel.across === modelData
                            onClicked: panel.across = modelData
                        }
                    }
                }
                Choice {
                    objectName: "imprimir-marco"
                    visible: panel.perSheet !== 1 && panel.perSheet !== -1
                    text: qsTr("Con un marco en cada página")
                    checked: panel.frame
                    onToggled: panel.frame = checked
                }
                Choice {
                    objectName: "imprimir-notas"
                    text: qsTr("Con mis marcas y lo que he escrito")
                    checked: panel.notes
                    onToggled: panel.notes = checked
                }
            }
        }
        Column {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Told {
                objectName: "imprimir-dice"
                color: panel.app.inkColor
                text: panel.trouble !== "" ? panel.trouble : panel.sides === 0 ? "" : panel.sides === 1 ? qsTr("Sale 1 cara de papel.") : qsTr("Salen %1 caras de papel.").arg(panel.sides)
            }
            ProgressBar { x: 8; width: parent.width - 16; visible: panel.work.busy; indeterminate: true }
            Go {
                id: make
                objectName: "imprimir-ya"
                anchors.right: parent.right
                enabled: panel.work.busy || panel.which !== 2 || range.text.trim() !== ""
                text: panel.work.busy ? qsTr("Parar") : qsTr("Elegir impresora")
                onClicked: {
                    if (panel.work.busy) { panel.work.stop(); return }
                    Qt.inputMethod.hide()
                    range.focus = false
                    panel.trouble = ""
                    panel.work.make(panel.wanted)
                }
            }
        }
    }
}
