import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Rellenar en serie: a table, where each column goes, and one PDF for each
// row (app/tablas.py).
Popup {
    id: panel
    objectName: "seriesPanel"
    required property var app
    readonly property var work: app.reader.tables
    readonly property bool busy: work.total > 0
    readonly property int placed: work.places.filter((one) => one.column >= 0).length
    readonly property bool held: busy
    readonly property alias chooser: chooser
    property bool together: false
    property bool flatten: true
    property var done: null
    property string trouble: ""
    signal told(string text)
    function ask() { done = null; trouble = ""; open() }
    Connections {
        target: panel.work
        function onFailed(why) {
            if (panel.visible) panel.trouble = why === "file" ? qsTr("Ese archivo no se puede leer. Vale una tabla de Excel o CSV, con los nombres en la primera fila.")
                                                              : qsTr("No se han podido hacer las copias.")
        }
        function onMade(how) { panel.done = how }
    }
    onClosed: work.forget()
    modal: true
    closePolicy: busy ? Popup.NoAutoClose : Popup.CloseOnEscape | Popup.CloseOnPressOutside
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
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
    // One thing, and the column that goes there: a touch chooses another.
    component Placing: ItemDelegate {
        id: placing
        property string title
        property string detail
        property int column: -1
        width: parent ? parent.width : 0
        height: 60
        leftPadding: 8; rightPadding: 8
        text: title
        contentItem: Column {
            anchors.verticalCenter: parent ? parent.verticalCenter : undefined
            Label { width: parent.width; elide: Text.ElideRight; text: placing.title; font.pixelSize: 16; color: panel.app.inkColor }
            Label {
                width: parent.width
                elide: Text.ElideRight
                font.pixelSize: 14
                color: placing.column >= 0 ? panel.app.accentColor : panel.app.mutedColor
                text: placing.column >= 0 ? panel.work.columns[placing.column] + (placing.detail === "" ? "" : " · " + placing.detail) : qsTr("Sin columna")
            }
        }
    }
    contentItem: Item {
        implicitHeight: body.contentHeight + buttons.height
        Flickable {
            id: body
            objectName: "serie-cuerpo"
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: buttons.top }
            contentHeight: sheet.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: sheet
                width: body.width
                enabled: !panel.busy
                Label {
                    leftPadding: 8
                    text: panel.done ? qsTr("Copias hechas") : qsTr("Rellenar en serie")
                    font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
                }
                // ---- The start. ----
                Column {
                    width: parent.width
                    visible: !panel.work.hasTable && panel.done === null
                    Told {
                        font.pixelSize: 15
                        text: qsTr("Hace una copia de este PDF por cada fila de una tabla de Excel o CSV: un contrato por trabajador, una carta por cliente…")
                    }
                    Told {
                        font.pixelSize: 15
                        text: qsTr("Los datos van a los campos del formulario o donde ponga el nombre de la columna entre llaves, como {Nombre}.")
                    }
                }
                // ---- Where each column goes. ----
                Column {
                    width: parent.width
                    visible: panel.work.hasTable && panel.done === null
                    Told { text: qsTr("La tabla tiene %1 filas. Toca un sitio para cambiar su columna.").arg(panel.work.rowCount) }
                    Told {
                        visible: panel.work.places.length === 0
                        color: panel.app.inkColor
                        text: qsTr("Este PDF no tiene campos ni nombres entre llaves, como {Nombre}: no hay dónde poner los datos.")
                    }
                    Repeater {
                        model: panel.work.places
                        Placing {
                            required property var modelData
                            required property int index
                            objectName: "sitio-" + index
                            title: modelData.name
                            detail: modelData.example
                            column: modelData.column
                            onClicked: chooser.ask(modelData.name, column, true, (chosen) => panel.work.setColumn(modelData.id, chosen))
                        }
                    }
                    Placing {
                        objectName: "sitio-nombre"
                        visible: !panel.together && panel.work.places.length > 0
                        title: qsTr("Nombre de cada archivo")
                        column: panel.work.nameColumn
                        onClicked: chooser.ask(title, column, false, (chosen) => panel.work.setNameColumn(chosen))
                    }
                    SwitchDelegate {
                        objectName: "serie-juntos"
                        width: parent.width; height: 52
                        leftPadding: 8; rightPadding: 8
                        font.pixelSize: 16
                        text: qsTr("Todas en un solo PDF")
                        checked: panel.together
                        onToggled: panel.together = checked
                    }
                    SwitchDelegate {
                        objectName: "serie-fijar"
                        width: parent.width; height: 52
                        leftPadding: 8; rightPadding: 8
                        font.pixelSize: 16
                        text: qsTr("Que no se puedan cambiar")
                        checked: panel.flatten
                        onToggled: panel.flatten = checked
                    }
                }
                // ---- How it went. ----
                Column {
                    width: parent.width
                    visible: panel.done !== null
                    Told {
                        font.pixelSize: 16
                        color: panel.app.inkColor
                        text: panel.done === null ? "" : panel.done.written === 0 ? qsTr("No se ha podido hacer ninguna.")
                            : panel.done.together ? qsTr("%1 copias, en un solo PDF.").arg(panel.done.written)
                            : qsTr("%1 PDF, en un archivo .zip.").arg(panel.done.written)
                    }
                    Told {
                        visible: panel.done !== null && panel.done.leftOut > 0
                        text: panel.done ? qsTr("Sin hacer: %1.").arg(panel.done.leftOut) : ""
                    }
                    Repeater {
                        model: panel.done ? panel.done.problems.slice(0, 50) : []
                        Told {
                            required property var modelData
                            text: (modelData.why === "no_cabe" ? qsTr("%1: «%3» no cabe en «%2», y esa copia no se ha hecho.")
                                   : modelData.why === "no_es_opcion" ? qsTr("%1: «%3» no es una opción de «%2»; queda vacío.")
                                   : modelData.why === "no_es_numero" ? qsTr("%1: «%3» no es un número ni una fecha; «%2» se deja como está escrito.")
                                   : qsTr("%1: no se ha podido escribir.")).replace("%1", () => modelData.row).replace("%2", () => modelData.field).replace("%3", () => modelData.value)
                        }
                    }
                }
            }
        }
        Item {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 56 + (warning.visible ? warning.height : 0) + (panel.busy ? 28 : 0)
            Told { id: warning; visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
            ProgressBar {
                anchors { left: parent.left; right: parent.right; margins: 8; bottom: row.top; bottomMargin: 10 }
                visible: panel.busy
                value: panel.busy ? panel.work.done / panel.work.total : 0
            }
            Row {
                id: row
                anchors { right: parent.right; bottom: parent.bottom }
                spacing: 4
                Go {
                    objectName: "serie-tabla"
                    visible: panel.done === null && !panel.busy
                    text: panel.work.hasTable ? qsTr("Otra tabla") : qsTr("Elegir la tabla")
                    onClicked: { panel.trouble = ""; from.open() }
                }
                Go { objectName: "serie-parar"; visible: panel.busy; text: qsTr("Parar"); onClicked: panel.work.stop() }
                Go {
                    objectName: "serie-hacer"
                    visible: panel.done === null && panel.work.hasTable && !panel.busy
                    enabled: panel.placed > 0
                    text: qsTr("Hacer %1 copias").arg(panel.work.rowCount)
                    onClicked: { panel.trouble = ""; panel.work.make(panel.together, panel.flatten) }
                }
                Go {
                    objectName: "serie-guardar"
                    visible: panel.done !== null && panel.done.written > 0
                    text: qsTr("Guardar")
                    onClicked: { where.selectedFile = panel.work.resultName; where.open() }
                }
                Go {
                    objectName: "serie-compartir"
                    visible: panel.done !== null && panel.done.written > 0
                    text: qsTr("Compartir")
                    onClicked: {
                        if (panel.work.shareResult()) panel.close()
                        else panel.trouble = qsTr("No se ha podido compartir")
                    }
                }
            }
        }
    }
    // Which column.
    Popup {
        id: chooser
        objectName: "seriesColumn"
        property string title
        property int column: -1
        property bool none: true
        property var then: null
        function ask(name, now, canBeNone, act) { title = name; column = now; none = canBeNone; then = act; open() }
        function choose(which) { close(); then(which) }
        parent: Overlay.overlay
        modal: true
        x: (panel.app.width - width) / 2
        y: panel.app.height - height
        width: panel.app.sheetWidth
        height: Math.min(implicitHeight, panel.app.height - panel.app.statusBar - 60)
        padding: 12
        bottomPadding: 12 + panel.app.gestureBar
        background: Rectangle { color: panel.app.barColor; radius: 16 }
        contentItem: ListView {
            implicitHeight: contentHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            header: Label { leftPadding: 8; bottomPadding: 8; width: ListView.view.width; elide: Text.ElideRight; text: chooser.title; font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
            model: (chooser.none ? [qsTr("Sin columna")] : []).concat(panel.work.columns)
            delegate: RadioDelegate {
                required property string modelData
                required property int index
                readonly property int column: chooser.none ? index - 1 : index
                objectName: "columna-" + column
                width: ListView.view.width
                height: 52
                leftPadding: 8; rightPadding: 8
                font.pixelSize: 16
                text: modelData
                checked: chooser.column === column
                onClicked: chooser.choose(column)
            }
        }
    }
    FileDialog {
        id: from
        title: qsTr("Elegir la tabla")
        onAccepted: panel.work.openTable(selectedFile.toString())
    }
    FileDialog {
        id: where
        title: qsTr("Guardar")
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (panel.work.saveResult(selectedFile.toString())) { panel.close(); panel.told(qsTr("Guardado")) }
            else panel.trouble = qsTr("No se ha podido guardar")
        }
    }
}
