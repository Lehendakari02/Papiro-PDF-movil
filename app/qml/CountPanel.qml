import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// «Contar palabras»: the document, the page and, if there is one, the selection.
Popup {
    id: panel
    objectName: "countPanel"
    required property var app
    readonly property var reading: app.reader.reading
    property var counts: ({})
    property int page: 0
    modal: true
    x: (app.width - width) / 2
    y: Math.max(app.statusBar, (app.height - height) / 2)
    width: Math.min(app.width - 32, 420)
    padding: 20
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    function ask(selection) {
        counts = ({})
        page = app.currentPage
        reading.count(page, selection)
        open()
    }
    onClosed: reading.stopCounting()
    Connections {
        target: panel.reading
        function onCounted(what, found) {
            var copy = Object.assign({}, panel.counts)
            copy[what] = found
            panel.counts = copy
        }
    }
    component Part: Column {
        id: part
        property string title
        property var found
        width: parent.width
        spacing: 2
        Label { text: part.title; font.pixelSize: 14; color: panel.app.mutedColor }
        Label {
            text: part.found ? qsTr("%1 palabras").arg(part.found.words.toLocaleString(Qt.locale(), "f", 0)) : qsTr("Contando…")
            font.pixelSize: 20; font.bold: true; color: panel.app.inkColor
        }
        Label {
            visible: part.found !== undefined && part.found.words > 0
            width: parent.width
            wrapMode: Text.WordWrap
            text: part.found ? qsTr("%1 caracteres, %2 sin espacios").arg(part.found.letters.toLocaleString(Qt.locale(), "f", 0))
                                 .arg(part.found.alone.toLocaleString(Qt.locale(), "f", 0)) : ""
            font.pixelSize: 14; color: panel.app.inkColor
        }
        Label {
            visible: part.found !== undefined && part.found.minutes > 0
            text: !part.found ? "" : part.found.minutes < 60 ? qsTr("Se lee en unos %1 min").arg(part.found.minutes)
                  : qsTr("Se lee en unas %1 h").arg(Math.round(part.found.minutes / 60))
            font.pixelSize: 14; color: panel.app.inkColor
        }
    }
    contentItem: Column {
        spacing: 14
        Label { text: qsTr("Contar palabras"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
        Part { visible: found !== undefined; title: qsTr("Lo seleccionado"); found: panel.counts.seleccion }
        Part { title: qsTr("Página %1").arg(panel.page + 1); found: panel.counts.pagina }
        Part { title: qsTr("Todo el documento"); found: panel.counts.documento }
        Label {
            visible: panel.counts.documento !== undefined && panel.counts.documento.empty > 0
            width: parent.width
            wrapMode: Text.WordWrap
            text: panel.counts.documento ? qsTr("Páginas sin texto, que no se cuentan: %1").arg(panel.counts.documento.empty) : ""
            font.pixelSize: 13; color: panel.app.mutedColor
        }
    }
}
