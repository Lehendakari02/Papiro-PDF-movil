import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Datos del formulario: emptying it, and its data to a file and back
// (app/tablas.py).
Popup {
    id: panel
    objectName: "formPanel"
    required property var app
    readonly property var work: app.reader.tables
    property int fields: 0
    property int full: 0
    property string kind: "xlsx"
    property var rows: []          // a table of several: which one?
    property var left: null        // what did not go in
    property string trouble: ""
    signal told(string text)
    function ask() {
        rows = []; left = null; trouble = ""
        open()
        work.count()
    }
    Connections {
        target: panel.work
        function onCounted(total, full) { panel.fields = total; panel.full = full }
        function onRowsFound(rows) { panel.rows = rows }
        function onFailed(why) {
            if (!panel.visible) return
            panel.trouble = why === "empty" ? qsTr("Ese archivo no tiene datos.") : why === "file" ? qsTr("Ese archivo no se puede leer. Vale una tabla de Excel o CSV, o un FDF.")
                                            : qsTr("No se han podido poner los datos.")
        }
        function onBrought(what) {
            panel.rows = []
            if (what.problems.length === 0 && what.unknown.length === 0) {
                panel.close()
                panel.told(what.changed === 0 ? qsTr("El formulario ya tenía esos datos.")
                         : what.changed === 1 ? qsTr("Relleno 1 campo.") : qsTr("Rellenos %1 campos.").arg(what.changed))
            } else panel.left = what
        }
    }
    Connections {
        target: panel.visible ? panel.app.reader.pageWork : null
        function onDone(what) {
            if (what !== "vaciado") return
            panel.close()
            panel.told(qsTr("Formulario vacío. «Deshacer» lo devuelve."))
        }
    }
    onOpened: places.restart()
    Timer { id: places; interval: 500; onTriggered: panel.app.report("datos-compartir", share) }
    onClosed: work.forget()
    modal: true
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 12 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }

    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 4
        wrapMode: Text.WordWrap
        font.pixelSize: 14
        color: panel.app.mutedColor
    }
    component Heading: Label {
        leftPadding: 8; topPadding: 12; bottomPadding: 4
        font.pixelSize: 14; font.bold: true
        color: panel.app.mutedColor
    }
    component Go: Button {
        height: 48
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }
    contentItem: Flickable {
        id: body
        implicitHeight: sheet.implicitHeight
        contentHeight: sheet.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: sheet
            width: body.width
            Label {
                leftPadding: 8
                text: panel.rows.length ? qsTr("¿Qué fila de la tabla?") : panel.left ? qsTr("Datos puestos") : qsTr("Datos del formulario")
                font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
            }
            // ---- Which row. ----
            Repeater {
                model: panel.rows
                ItemDelegate {
                    required property string modelData
                    required property int index
                    objectName: "fila-" + index
                    width: sheet.width
                    height: 48
                    leftPadding: 8
                    text: modelData
                    onClicked: panel.work.bringRow(index)
                }
            }
            // ---- What did not go in. ----
            Column {
                width: parent.width
                visible: panel.left !== null
                Told {
                    font.pixelSize: 16
                    color: panel.app.inkColor
                    text: panel.left === null ? "" : panel.left.changed === 1 ? qsTr("Relleno 1 campo.") : qsTr("Rellenos %1 campos.").arg(panel.left.changed)
                }
                Repeater {
                    model: panel.left ? panel.left.problems : []
                    Told {
                        required property var modelData
                        text: (modelData.why === "too_long" ? qsTr("«%1»: no cabe «%2».")
                               : modelData.why === "locked" ? qsTr("«%1»: el formulario no deja cambiarlo.")
                               : modelData.why === "not_a_choice" ? qsTr("«%1»: «%2» no es una de sus opciones.")
                               : qsTr("«%1»: «%2» no vale ahí.")).replace("%1", () => modelData.field).replace("%2", () => modelData.value)
                    }
                }
                Told {
                    visible: panel.left !== null && panel.left.unknown.length > 0
                    text: panel.left ? qsTr("Sin sitio en este formulario: %1").arg(panel.left.unknown.slice(0, 12).join(", ")) : ""
                }
                Go { objectName: "datos-vale"; anchors.right: parent.right; text: qsTr("Vale"); onClicked: panel.close() }
            }
            // ---- What can be done. ----
            Column {
                width: parent.width
                visible: panel.rows.length === 0 && panel.left === null
                Told { text: qsTr("%1 de %2 campos rellenos.").arg(panel.full).arg(panel.fields) }
                Heading { text: qsTr("Sacar los datos a un archivo") }
                Row {
                    leftPadding: 8
                    spacing: 8
                    Repeater {
                        model: [["xlsx", "Excel"], ["csv", "CSV"], ["fdf", "FDF"]]
                        Button {
                            id: chip
                            required property var modelData
                            readonly property bool chosen: panel.kind === modelData[0]
                            objectName: "datos-" + modelData[0]
                            height: 48
                            leftPadding: 16; rightPadding: 16
                            text: modelData[1]
                            font.pixelSize: 15; font.capitalization: Font.MixedCase
                            Material.foreground: !chosen ? panel.app.inkColor : panel.app.night ? "#121316" : "white"
                            background: Rectangle {
                                radius: height / 2
                                color: chip.chosen ? panel.app.accentColor : "transparent"
                                border { width: chip.chosen ? 0 : 1; color: panel.app.mutedColor }
                            }
                            onClicked: panel.kind = modelData[0]
                        }
                    }
                }
                Row {
                    anchors.right: parent.right
                    Go {
                        objectName: "datos-guardar"
                        text: qsTr("Guardar")
                        enabled: panel.full > 0
                        onClicked: { where.selectedFile = panel.work.fileName(panel.kind); where.open() }
                    }
                    Go {
                        id: share
                        objectName: "datos-compartir"
                        text: qsTr("Compartir")
                        enabled: panel.full > 0
                        onClicked: {
                            if (panel.work.shareData(panel.kind)) panel.close()
                            else panel.trouble = qsTr("No se ha podido compartir")
                        }
                    }
                }
                Heading { text: qsTr("Traer datos de un archivo") }
                Told { text: qsTr("De una tabla con los nombres de los campos en la primera fila, o de un FDF.") }
                Go { objectName: "datos-traer"; anchors.right: parent.right; text: qsTr("Elegir archivo"); onClicked: { panel.trouble = ""; from.open() } }
                Heading { text: qsTr("Empezar de nuevo") }
                Go {
                    objectName: "datos-vaciar"
                    anchors.right: parent.right
                    text: qsTr("Vaciar el formulario")
                    enabled: panel.full > 0
                    onClicked: panel.work.empty()
                }
            }
            Told { visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
        }
    }
    FileDialog {
        id: from
        title: qsTr("Traer datos de un archivo")
        onAccepted: panel.work.bring(selectedFile.toString())
    }
    FileDialog {
        id: where
        title: qsTr("Sacar los datos a un archivo")
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (panel.work.saveData(panel.kind, selectedFile.toString())) { panel.close(); panel.told(qsTr("Datos guardados")) }
            else panel.trouble = qsTr("No se han podido guardar los datos")
        }
    }
}
