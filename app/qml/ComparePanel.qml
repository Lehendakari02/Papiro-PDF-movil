import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Comparar: the other version, and the list of what changed (app/comparar.py).
// A touch on a change shows it on its page.
Popup {
    id: panel
    objectName: "comparePanel"
    required property var app
    readonly property var work: app.reader.comparing
    property bool older: true      // the other one is the version of before
    property bool locked: false    // it asks for a password
    property var found: null       // how many changes of each kind
    property string trouble: ""
    property bool showing: false   // closed to see a change
    function ask() {
        found = null; trouble = ""; locked = false; word.text = ""; showing = false
        open()
    }
    function list() {
        showing = false
        open()
        rows.positionViewAtIndex(app.changeNow, ListView.Center)
    }
    function go(i) { showing = true; close(); app.showChange(i) }
    Connections {
        target: panel.work
        function onReady(what) { panel.found = what; panel.locked = false; places.restart() }
        function onFailed(why) {
            panel.locked = why === "password" || why === "wrong"
            panel.trouble = why === "password" ? qsTr("Ese PDF pide contraseña.") : why === "wrong" ? qsTr("Esa no es la contraseña.")
                          : why === "scan" ? qsTr("Este PDF es un escaneado sin texto. Pasa antes «Reconocer texto».")
                          : why === "scanOther" ? qsTr("El otro PDF es un escaneado sin texto: ábrelo y pasa antes «Reconocer texto».")
                          : why === "file" ? qsTr("Ese archivo no se puede leer. Tiene que ser un PDF.") : qsTr("No se han podido comparar.")
        }
    }
    onOpened: places.restart()
    onClosed: {
        Qt.inputMethod.hide()
        if (!showing && !app.comparing) work.forget()
        else if (!showing) app.reader.log("Lista de cambios: cerrada")
    }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            if (choose.visible) panel.app.report("comparar-elegir", choose)
            var first = rows.itemAtIndex(0)
            if (rows.visible && first) panel.app.report("comparar-cambio", first)
        }
    }
    modal: true
    x: (app.width - width) / 2
    y: word.activeFocus ? app.statusBar + 8 : app.height - height
    width: app.sheetWidth
    height: found !== null && found.total > 0 ? app.height * (app.width > app.height ? 0.86 : 0.7) : Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }

    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 4
        wrapMode: Text.WordWrap
        font.pixelSize: 14
        color: panel.app.mutedColor
    }
    component Go: Button {
        height: 52
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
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
    contentItem: Item {
        implicitHeight: top.height
        Column {
            id: top
            width: parent.width
            Label {
                leftPadding: 8
                text: panel.found === null ? qsTr("Comparar con otro") : panel.found.total === 0 ? qsTr("Dicen lo mismo")
                    : panel.found.total === 1 ? qsTr("1 cambio") : qsTr("%1 cambios").arg(panel.found.total)
                font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
            }
            // ---- Which one. ----
            Column {
                width: parent.width
                visible: panel.found === null
                enabled: !panel.work.busy
                opacity: enabled ? 1 : 0.5
                Told { text: qsTr("Elige otra versión de este documento y verás qué se ha añadido, quitado o cambiado.") }
                Label { leftPadding: 8; topPadding: 12; bottomPadding: 4; text: qsTr("El otro es…"); font.pixelSize: 14; font.bold: true; color: panel.app.mutedColor }
                Flow {
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    spacing: 8
                    Chip { objectName: "comparar-antes"; text: qsTr("El de antes"); chosen: panel.older; onClicked: panel.older = true }
                    Chip { objectName: "comparar-nuevo"; text: qsTr("El nuevo"); chosen: !panel.older; onClicked: panel.older = false }
                }
                TextField {
                    id: word
                    objectName: "comparar-clave"
                    visible: panel.locked
                    x: 8; width: parent.width - 16
                    font.pixelSize: 16
                    placeholderText: qsTr("Contraseña")
                    echoMode: TextInput.Password
                    inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhSensitiveData
                    onAccepted: panel.again()
                }
            }
            Told { visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
            Told {
                visible: panel.found !== null && panel.found.total === 0
                text: qsTr("Todas las palabras son iguales. Las fotos y los dibujos no se comparan.")
            }
            Row {
                anchors.right: parent.right
                visible: panel.found === null || panel.found.total === 0
                BusyIndicator { width: 44; height: 44; anchors.verticalCenter: parent.verticalCenter; running: panel.work.busy; visible: running }
                Go { objectName: "comparar-seguir"; visible: panel.locked && !panel.work.busy; text: qsTr("Abrir"); onClicked: panel.again() }
                Go {
                    id: choose
                    objectName: "comparar-elegir"
                    text: panel.work.busy ? qsTr("Parar") : panel.found !== null ? qsTr("Vale") : qsTr("Elegir el otro PDF")
                    onClicked: {
                        if (panel.work.busy) panel.work.stop()
                        else if (panel.found !== null) panel.close()
                        else other.open()
                    }
                }
            }
        }
        // ---- What changed. ----
        ListView {
            id: rows
            objectName: "cambios"
            anchors { top: top.bottom; topMargin: 4; left: parent.left; right: parent.right; bottom: parent.bottom }
            visible: panel.found !== null && panel.found.total > 0
            clip: true
            model: panel.visible && visible ? panel.work.changes : []
            ScrollIndicator.vertical: ScrollIndicator { }
            delegate: ItemDelegate {
                id: row
                required property var modelData
                required property int index
                objectName: "cambio-" + index
                Accessible.name: panel.app.spoken(contentItem)
                width: rows.width
                highlighted: panel.app.comparing && index === panel.app.changeNow
                leftPadding: 12; rightPadding: 8
                Rectangle {
                    x: 0; y: 8; width: 4; height: row.height - 16; radius: 2
                    color: panel.app.changeColours[row.modelData.kind]
                }
                contentItem: Column {
                    spacing: 2
                    Label {
                        text: qsTr("Página %1").arg(row.modelData.page + 1) + " · " + ({ added: qsTr("Añadido"), removed: qsTr("Quitado"), changed: qsTr("Cambiado") })[row.modelData.kind]
                        font.pixelSize: 13
                        color: panel.app.mutedColor
                    }
                    Label {
                        function safe(text) { return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
                        width: parent.width
                        textFormat: Text.StyledText
                        text: (row.modelData.before ? "…" + safe(row.modelData.before) + " " : "")
                            + (row.modelData.old ? "<s>" + safe(row.modelData.old) + "</s> " : "")
                            + (row.modelData.new ? "<b>" + safe(row.modelData.new) + "</b> " : "")
                            + (row.modelData.after ? safe(row.modelData.after) + "…" : "")
                        wrapMode: Text.WordWrap
                        maximumLineCount: 5
                        elide: Text.ElideRight
                        font.pixelSize: 15
                        color: panel.app.inkColor
                    }
                }
                onClicked: panel.go(index)
            }
        }
    }
    function again() { trouble = ""; Qt.inputMethod.hide(); work.start("", older, word.text) }
    FileDialog {
        id: other
        title: qsTr("Elegir el otro PDF")
        nameFilters: ["PDF (*.pdf)"]
        onAccepted: { panel.trouble = ""; panel.locked = false; word.text = ""; panel.work.start(selectedFile.toString(), panel.older, "") }
    }
}
