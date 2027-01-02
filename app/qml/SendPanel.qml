import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Preparar para enviar: what the copy will be like and, once made, where it
// goes. The work is done in app/enviar.py; the open PDF never changes.
Popup {
    id: panel
    objectName: "sendPanel"
    parent: Overlay.overlay
    required property var app
    readonly property var work: app.reader.sending
    readonly property var found: work.found
    readonly property bool known: found.size !== undefined
    readonly property bool held: work.busy
    property var done: null        // the copy, once made
    property string trouble: ""
    property bool form: true
    property bool notes: true
    property bool hidden: true
    property bool attachments: false
    property bool pdfa: false
    property int weight: -1        // 0 as it is, -1 lighter, else its most megabytes
    property int lock: 0           // 0 no password, 1 to open it, 2 to change it
    property var forbidden: ["copy", "change"]
    readonly property bool lockable: !pdfa && found.protection !== "restricted"
    readonly property bool short: lock > 0 && lockable && word.text.length < 4
    signal kept()
    function ask() {
        var last = work.options()
        form = last.form !== false; notes = last.notes !== false; hidden = last.hidden !== false
        attachments = last.attachments === true; pdfa = last.pdfa === true
        weight = last.weight === undefined ? -1 : last.weight
        lock = 0; word.text = ""; trouble = ""; done = null
        open()
        work.look()
    }
    function make() {
        Qt.inputMethod.hide()
        trouble = ""
        work.prepare({ form: form, notes: notes, hidden: hidden, attachments: attachments, pdfa: pdfa, weight: weight },
                     lock > 0 && lockable ? word.text : "", lock === 2 ? forbidden : [])
    }
    Connections {
        target: panel.work
        function onReady(how) { panel.done = how; body.contentY = 0; places.restart() }
        function onFailed(why) {
            panel.trouble = why === "form" ? qsTr("Es un formulario que solo abre Adobe Reader: desde aquí no se puede preparar.")
                          : why === "protected" ? qsTr("Quien hizo este PDF lo protegió, y así no se puede.")
                          : qsTr("No se ha podido hacer la copia.")
        }
        function onFoundChanged() { places.restart() }
    }
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); word.text = ""; work.forget() }
    Timer {
        id: places
        interval: 400
        onTriggered: [make, share, keep].forEach((one) => panel.app.report(one.objectName, one))
        property alias make: make
        property alias share: share
        property alias keep: keep
    }
    modal: true
    closePolicy: work.busy ? Popup.NoAutoClose : Popup.CloseOnEscape | Popup.CloseOnPressOutside
    x: (app.width - width) / 2
    // While the password is written, at the top: clear of the keyboard.
    y: word.activeFocus ? app.statusBar + 8 : app.height - height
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
    component Go: Button {
        height: 52
        flat: true
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }

    contentItem: Item {
        implicitHeight: body.contentHeight + buttons.height
        Flickable {
            id: body
            objectName: "enviar-cuerpo"
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: buttons.top }
            contentHeight: panel.done ? ready.height : sheet.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: sheet
                width: body.width
                visible: panel.done === null
                enabled: !panel.work.busy
                opacity: enabled ? 1 : 0.5
                Label { leftPadding: 8; text: qsTr("Preparar para enviar"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Told {
                    text: panel.known ? qsTr("Ahora ocupa %1. Se hace una copia: tu PDF no cambia.").arg(panel.app.sizeText(panel.found.size))
                                      : qsTr("Mirando el documento…")
                }
                Told {
                    visible: panel.found.signed === true
                    color: panel.app.inkColor
                    text: qsTr("Este PDF está firmado con certificado: en la copia, la firma ya no valdrá. Para enviarlo firmado, usa «Compartir».")
                }
                Choice {
                    objectName: "enviar-form"
                    visible: panel.found.fields > 0
                    text: qsTr("Fijar lo rellenado: ya no se podrá cambiar")
                    checked: panel.form
                    onToggled: panel.form = checked
                }
                Choice {
                    objectName: "enviar-notas"
                    visible: panel.found.annotations > 0
                    text: qsTr("Fijar notas, marcas y firmas (%1)").arg(panel.found.annotations || 0)
                    checked: panel.notes
                    onToggled: panel.notes = checked
                }
                Choice {
                    objectName: "enviar-ocultos"
                    text: qsTr("Quitar datos ocultos: autor, fechas, versiones de antes…")
                    checked: panel.hidden
                    onToggled: panel.hidden = checked
                }
                Choice {
                    objectName: "enviar-adjuntos"
                    visible: panel.found.attachments > 0
                    text: qsTr("Quitar los archivos adjuntos (%1)").arg(panel.found.attachments || 0)
                    checked: panel.attachments || panel.pdfa
                    enabled: !panel.pdfa
                    onToggled: panel.attachments = checked
                }
                Heading { text: qsTr("Cuánto puede ocupar") }
                Flow {
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    spacing: 8
                    Repeater {
                        model: [0, -1, 10, 5, 2, 1]
                        Chip {
                            required property int modelData
                            objectName: "enviar-peso-" + modelData
                            text: modelData === 0 ? qsTr("Lo de ahora") : modelData < 0 ? qsTr("Menos") : modelData + " MB"
                            chosen: panel.weight === modelData
                            onClicked: panel.weight = modelData
                        }
                    }
                }
                Told {
                    visible: panel.weight !== 0
                    text: panel.weight < 0 ? qsTr("Las fotos se aligeran; se leen e imprimen bien.")
                                           : qsTr("Si ocupa más, las fotos pierden nitidez hasta que quepa.")
                }
                Heading { text: qsTr("Contraseña"); visible: panel.lockable }
                Flow {
                    width: parent.width
                    visible: panel.lockable
                    leftPadding: 8; rightPadding: 8
                    spacing: 8
                    Repeater {
                        model: [qsTr("Sin contraseña"), qsTr("Para abrirlo"), qsTr("Para cambiarlo")]
                        Chip {
                            required property string modelData
                            required property int index
                            objectName: "enviar-clave-" + index
                            text: modelData
                            chosen: panel.lock === index
                            onClicked: { panel.lock = index; if (index === 1) word.forceActiveFocus() }
                        }
                    }
                }
                Told {
                    visible: panel.lockable && panel.lock === 0 && panel.found.protection === "password"
                    text: qsTr("La copia se abrirá sin contraseña.")
                }
                Flow {
                    width: parent.width
                    visible: panel.lockable && panel.lock === 2
                    leftPadding: 8; rightPadding: 8; topPadding: 8
                    spacing: 8
                    Repeater {
                        model: [["print", qsTr("No imprimir")], ["copy", qsTr("No copiar")], ["change", qsTr("No cambiar")], ["fill", qsTr("No rellenar")]]
                        Chip {
                            required property var modelData
                            objectName: "enviar-no-" + modelData[0]
                            text: modelData[1]
                            chosen: panel.forbidden.indexOf(modelData[0]) >= 0
                            onClicked: panel.forbidden = chosen ? panel.forbidden.filter((one) => one !== modelData[0])
                                                                : panel.forbidden.concat([modelData[0]])
                        }
                    }
                }
                Item {
                    width: parent.width
                    height: 72
                    visible: panel.lockable && panel.lock > 0
                    TextField {
                        id: word
                        objectName: "enviar-palabra"
                        anchors { left: parent.left; right: parent.right; margins: 8; verticalCenter: parent.verticalCenter }
                        font.pixelSize: 16
                        placeholderText: qsTr("Contraseña, de 4 letras o más")
                        inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhSensitiveData
                        onAccepted: Qt.inputMethod.hide()
                        // Seen while it is written, not under the keyboard.
                        onActiveFocusChanged: if (activeFocus) show.restart()
                        Timer {
                            id: show
                            interval: 400
                            onTriggered: body.contentY = Math.max(0, Math.min(body.contentHeight - body.height,
                                word.parent.y - 60))
                        }
                    }
                }
                Told {
                    visible: panel.lockable && panel.lock > 0
                    text: panel.lock === 1 ? qsTr("Apúntala: sin ella nadie puede abrir la copia, tampoco tú.")
                                           : qsTr("Cualquiera lo abre. Adobe y los navegadores respetan estos límites, pero otros programas pueden no hacerlo.")
                }
                Choice {
                    objectName: "enviar-pdfa"
                    enabled: panel.found.protection !== "restricted"
                    text: qsTr("PDF/A, para archivar: lo piden juzgados y algunas sedes")
                    checked: panel.pdfa
                    onToggled: panel.pdfa = checked
                }
                Told { visible: panel.pdfa; text: qsTr("Un PDF/A no puede llevar contraseña ni adjuntos.") }
                Item { width: 1; height: word.activeFocus ? body.height : 0 }  // room for it to go up
            }
            Column {
                id: ready
                width: body.width
                visible: panel.done !== null
                Label { leftPadding: 8; text: qsTr("La copia está lista"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Told {
                    font.pixelSize: 16
                    color: panel.app.inkColor
                    text: panel.done === null ? "" : panel.done.after < panel.done.before
                          ? qsTr("Ocupa %1; antes, %2.").arg(panel.app.sizeText(panel.done.after)).arg(panel.app.sizeText(panel.done.before))
                          : qsTr("Ocupa %1.").arg(panel.app.sizeText(panel.done.after))
                }
                Told {
                    visible: panel.done !== null && panel.done.over
                    text: qsTr("No se ha podido hacer más pequeña: sigue pasando de %1 MB.").arg(panel.weight)
                }
                Told { visible: panel.done !== null && panel.done.pdfa; text: qsTr("Es un PDF/A.") }
                Told {
                    visible: panel.done !== null && panel.done.missing !== ""
                    text: qsTr("No es un PDF/A: falta la letra %1, que no está en este móvil.").arg(panel.done ? panel.done.missing : "")
                }
                Told { visible: panel.done !== null && panel.done.openFreely; text: qsTr("La copia se abrirá sin contraseña.") }
            }
        }
        Item {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 56 + (warning.visible ? warning.height : 0)
            Told { id: warning; visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
            BusyIndicator {
                anchors { left: parent.left; bottom: parent.bottom; bottomMargin: 4 }
                width: 44; height: 44
                running: panel.work.busy
                visible: running
            }
            Row {
                anchors { right: parent.right; bottom: parent.bottom }
                spacing: 4
                Go {
                    id: make
                    objectName: "enviar-preparar"
                    visible: panel.done === null
                    enabled: panel.known && !panel.work.busy && !panel.short && !(panel.lock === 2 && panel.lockable && panel.forbidden.length === 0)
                    text: panel.work.busy ? qsTr("Preparando…") : qsTr("Preparar")
                    onClicked: panel.make()
                }
                Go {
                    id: keep
                    objectName: "enviar-guardar"
                    visible: panel.done !== null
                    text: qsTr("Guardar")
                    onClicked: where.open()
                }
                Go {
                    id: share
                    objectName: "enviar-compartir"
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
        title: qsTr("Guardar una copia")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "pdf"
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        selectedFile: panel.work.name
        onAccepted: {
            if (panel.work.save(selectedFile.toString())) { panel.close(); panel.kept() }
            else panel.trouble = qsTr("No se ha podido guardar la copia")
        }
    }
}
