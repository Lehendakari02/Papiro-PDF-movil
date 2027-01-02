import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Convertir: what to, which pages, and what came out, to save or to share
// (app/convertir.py).
Popup {
    id: panel
    objectName: "convertPanel"
    required property var app
    readonly property var work: app.reader.converting
    readonly property bool busy: work.total > 0
    property string kind: "word"
    property int page: 0            // the one being read
    property bool notes: true
    property bool keepPages: false
    property string format: "jpg"
    property int sharp: 150
    property int which: 0          // the pages: all, the one being read, or some
    property var done: null        // what came out
    property string trouble: ""
    property bool scanned: false   // it has no text yet: to be recognised
    signal kept()
    signal recognize()
    readonly property var kinds: [["word", "Word"], ["powerpoint", "PowerPoint"], ["excel", qsTr("Excel, solo las tablas")], ["text", qsTr("Texto")],
                                  ["images", qsTr("Cada página, una imagen")], ["photos", qsTr("Sacar sus fotos")]]
    function ask(at) {
        page = at
        var last = work.options()
        notes = last.notes !== false; keepPages = last.keepPages === true
        format = last.format || "jpg"; sharp = last.sharp || 150
        which = 0; range.text = ""; trouble = ""; done = null; scanned = false
        open()
    }
    Connections {
        target: panel.work
        function onMade(what) { panel.done = what; body.contentY = 0; places.restart() }
        function onFailed(why) {
            panel.scanned = why === "scan"
            panel.trouble = why === "pages" ? qsTr("Escribe las páginas así: 1-3, 7. Tiene %1.").arg(panel.app.reader.pageCount)
                          : why === "scan" ? qsTr("Esas páginas son fotos, sin texto. Pasa antes «Reconocer texto».")
                          : why === "nothing" ? (panel.kind === "excel" ? qsTr("No se ha encontrado ninguna tabla.") : qsTr("No hay ninguna foto en esas páginas."))
                          : qsTr("No se ha podido convertir.")
        }
    }
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); work.forget() }
    Timer {
        id: places
        interval: 400
        onTriggered: [make, keep, share].forEach((one) => { if (one.visible) panel.app.report(one.objectName, one) })
    }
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
        implicitHeight: body.contentHeight + buttons.height
        Flickable {
            id: body
            objectName: "convertir-cuerpo"
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: buttons.top }
            contentHeight: panel.done ? ready.height : sheet.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: sheet
                width: body.width
                visible: panel.done === null
                enabled: !panel.busy
                opacity: enabled ? 1 : 0.5
                Label { leftPadding: 8; bottomPadding: 8; text: qsTr("Convertir"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Chips {
                    Repeater {
                        model: panel.kinds
                        Chip {
                            required property var modelData
                            objectName: "convertir-" + modelData[0]
                            text: modelData[1]
                            chosen: panel.kind === modelData[0]
                            onClicked: { panel.kind = modelData[0]; panel.trouble = ""; panel.scanned = false }
                        }
                    }
                }
                Heading { text: qsTr("Páginas") }
                Chips {
                    Chip {
                        objectName: "convertir-todas"
                        text: qsTr("Todas (%1)").arg(panel.app.reader.pageCount)
                        chosen: panel.which === 0
                        onClicked: { panel.which = 0; Qt.inputMethod.hide() }
                    }
                    Chip {
                        objectName: "convertir-esta"
                        text: qsTr("Esta")
                        chosen: panel.which === 1
                        onClicked: { panel.which = 1; Qt.inputMethod.hide() }
                    }
                    Chip {
                        objectName: "convertir-algunas"
                        text: qsTr("Algunas")
                        chosen: panel.which === 2
                        onClicked: { panel.which = 2; range.forceActiveFocus(); Qt.inputMethod.show() }
                    }
                }
                TextField {
                    id: range
                    objectName: "convertir-paginas"
                    visible: panel.which === 2
                    x: 8
                    width: parent.width - 16
                    font.pixelSize: 16
                    placeholderText: qsTr("Por ejemplo: 1-3, 7")
                    inputMethodHints: Qt.ImhPreferNumbers | Qt.ImhNoPredictiveText
                    onAccepted: { focus = false; Qt.inputMethod.hide() }
                }
                Column {
                    width: parent.width
                    visible: panel.kind === "images"
                    Heading { text: qsTr("Tipo de imagen") }
                    Chips {
                        Chip { objectName: "convertir-jpg"; text: "JPG"; chosen: panel.format === "jpg"; onClicked: panel.format = "jpg" }
                        Chip { objectName: "convertir-png"; text: "PNG"; chosen: panel.format === "png"; onClicked: panel.format = "png" }
                    }
                    Heading { text: qsTr("Nitidez") }
                    Chips {
                        Repeater {
                            model: [[96, qsTr("Ligera")], [150, qsTr("Normal")], [300, qsTr("Para imprimir")]]
                            Chip {
                                required property var modelData
                                objectName: "convertir-" + modelData[0]
                                text: modelData[1]
                                chosen: panel.sharp === modelData[0]
                                onClicked: panel.sharp = modelData[0]
                            }
                        }
                    }
                }
                Choice {
                    objectName: "convertir-hojas"
                    visible: panel.kind === "word"
                    text: qsTr("Cada página, en su propia hoja")
                    checked: panel.keepPages
                    onToggled: panel.keepPages = checked
                }
                Choice {
                    objectName: "convertir-notas"
                    visible: panel.kind !== "text" && panel.kind !== "photos"
                    text: qsTr("Con mis marcas y lo que he escrito")
                    checked: panel.notes
                    onToggled: panel.notes = checked
                }
                Item { width: 1; height: 8 }
            }
            Column {
                id: ready
                width: body.width
                visible: panel.done !== null
                Label { leftPadding: 8; text: qsTr("Convertido"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Told {
                    font.pixelSize: 16
                    color: panel.app.inkColor
                    text: panel.done === null ? "" : panel.done.name + " · " + panel.app.sizeText(panel.done.size)
                    wrapMode: Text.Wrap
                }
                Told { visible: panel.done !== null && panel.done.files > 1; text: qsTr("Son %1 imágenes, juntas en un .zip.").arg(panel.done ? panel.done.files : 0) }
                Told {
                    visible: panel.done !== null && panel.done.tables > 0
                    text: panel.done === null ? "" : panel.done.tables === 1 ? qsTr("Tiene 1 tabla.") : qsTr("Tiene %1 tablas, cada una en su hoja.").arg(panel.done.tables)
                }
                Told {
                    visible: panel.done !== null && panel.done.empty > 0
                    text: panel.done === null ? "" : panel.done.empty === 1 ? qsTr("1 página es una foto, sin texto: pasa antes «Reconocer texto» para tenerla escrita.")
                                              : qsTr("%1 páginas son fotos, sin texto: pasa antes «Reconocer texto» para tenerlas escritas.").arg(panel.done.empty)
                }
                Told { text: qsTr("Tu PDF no ha cambiado.") }
            }
        }
        Column {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Told { visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
            Column {
                width: parent.width
                visible: panel.busy
                Told { text: qsTr("Página %1 de %2").arg(Math.min(panel.work.done + 1, Math.max(1, panel.work.total - 1))).arg(Math.max(1, panel.work.total - 1)) }
                ProgressBar { x: 8; width: parent.width - 16; from: 0; to: Math.max(1, panel.work.total); value: panel.work.done }
            }
            Row {
                anchors.right: parent.right
                spacing: 4
                Go {
                    objectName: "convertir-reconocer"
                    visible: panel.scanned && panel.done === null && !panel.busy
                    text: qsTr("Reconocer texto")
                    onClicked: { panel.close(); panel.recognize() }
                }
                Go {
                    id: make
                    objectName: "convertir-ya"
                    visible: panel.done === null
                    enabled: panel.busy || panel.which < 2 || range.text.trim() !== ""
                    text: panel.busy ? qsTr("Parar") : qsTr("Convertir")
                    onClicked: {
                        if (panel.busy) { panel.work.stop(); return }
                        Qt.inputMethod.hide()
                        range.focus = false
                        panel.trouble = ""; panel.scanned = false
                        panel.work.make({ kind: panel.kind, notes: panel.notes, keepPages: panel.keepPages, format: panel.format, sharp: panel.sharp },
                                        ["", String(panel.page + 1), range.text][panel.which])
                    }
                }
                Go { objectName: "convertir-otra"; visible: panel.done !== null; text: qsTr("Otra vez"); onClicked: panel.done = null }
                Go {
                    id: keep
                    objectName: "convertir-guardar"
                    visible: panel.done !== null
                    text: qsTr("Guardar")
                    onClicked: { where.selectedFile = panel.work.resultName; where.open() }
                }
                Go {
                    id: share
                    objectName: "convertir-compartir"
                    visible: panel.done !== null
                    text: qsTr("Compartir")
                    onClicked: {
                        if (panel.work.share()) panel.close()
                        else panel.trouble = qsTr("No se ha podido compartir")
                    }
                }
            }
        }
    }
    FileDialog {
        id: where
        title: qsTr("Guardar")
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (panel.work.save(selectedFile.toString())) { panel.close(); panel.kept() }
            else panel.trouble = qsTr("No se ha podido guardar")
        }
    }
}
