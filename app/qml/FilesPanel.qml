import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Archivos adjuntos: what the PDF carries inside; take it out, attach
// another or take it away (app/adjuntos.py).
Popup {
    id: panel
    objectName: "filesPanel"
    required property var app
    readonly property var work: app.reader.attached
    readonly property var files: visible ? work.files : []
    property int chosen: -1        // its buttons are in sight
    property string trouble: ""
    signal told(string text)
    function ask() { chosen = -1; trouble = ""; open() }
    Connections {
        target: panel.work
        function onAdded(why) {
            if (!panel.visible) return
            panel.trouble = why === "" ? "" : why === "big" ? qsTr("Es demasiado grande: como mucho, 100 MB.")
                          : why === "file" ? qsTr("Ese archivo no se puede leer.") : qsTr("No se ha podido adjuntar.")
            if (why === "") panel.told(qsTr("Adjuntado. Guarda para que quede en el PDF."))
        }
    }
    onOpened: places.restart()
    Timer { id: places; interval: 400; onTriggered: panel.app.report("adjunto-poner", put) }
    modal: true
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
    contentItem: Item {
        implicitHeight: title.height + about.height + list.contentHeight + foot.height
        Label { id: title; leftPadding: 8; text: qsTr("Archivos adjuntos"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
        Told {
            id: about
            anchors.top: title.bottom
            text: panel.files.length === 0 ? qsTr("Este PDF no lleva ninguno. Puedes meterle un Excel, una foto u otro PDF, y viajan juntos.")
                                           : qsTr("Vienen dentro de este PDF. Abre solo los de quien te fíes.")
        }
        ListView {
            id: list
            anchors { top: about.bottom; left: parent.left; right: parent.right; bottom: foot.top }
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: panel.files
            delegate: Column {
                id: one
                required property var modelData
                required property int index
                width: list.width
                ItemDelegate {
                    objectName: "adjunto-" + one.index
                    Accessible.name: panel.app.spoken(contentItem)
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    contentItem: Column {
                        Label { width: parent.width; text: one.modelData.name; elide: Text.ElideMiddle; font.pixelSize: 16; color: panel.app.inkColor }
                        Label {
                            width: parent.width
                            text: panel.app.sizeText(one.modelData.size) + (one.modelData.page >= 0 ? " · " + qsTr("Página %1").arg(one.modelData.page + 1) : "")
                                + (one.modelData.about && one.modelData.about !== one.modelData.name ? " · " + one.modelData.about : "")
                            elide: Text.ElideRight
                            font.pixelSize: 13; color: panel.app.mutedColor
                        }
                    }
                    onClicked: panel.chosen = panel.chosen === one.index ? -1 : one.index
                }
                Told {
                    visible: panel.chosen === one.index && one.modelData.program
                    color: panel.app.inkColor
                    text: qsTr("Es un programa. No lo abras si no sabes quién lo ha metido ahí.")
                }
                Flow {
                    visible: panel.chosen === one.index
                    width: parent.width
                    Go {
                        objectName: "adjunto-compartir"
                        text: qsTr("Abrir o compartir")
                        onClicked: {
                            if (panel.work.share(one.index)) panel.close()
                            else panel.trouble = qsTr("No se ha podido compartir")
                        }
                    }
                    Go {
                        objectName: "adjunto-guardar"
                        text: qsTr("Guardar")
                        onClicked: { where.index = one.index; where.selectedFile = one.modelData.name; where.open() }
                    }
                    Go {
                        objectName: "adjunto-quitar"
                        visible: one.modelData.page < 0
                        text: qsTr("Quitar")
                        onClicked: {
                            panel.chosen = -1
                            if (panel.work.remove(one.index)) panel.told(qsTr("Quitado. «Deshacer» lo devuelve."))
                            else panel.trouble = qsTr("No se ha podido quitar")
                        }
                    }
                }
            }
        }
        Column {
            id: foot
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Told { visible: panel.trouble !== ""; color: panel.app.inkColor; text: panel.trouble }
            Go { id: put; objectName: "adjunto-poner"; anchors.right: parent.right; text: qsTr("Adjuntar un archivo"); onClicked: { panel.trouble = ""; from.open() } }
        }
    }
    FileDialog {
        id: from
        title: qsTr("Adjuntar un archivo")
        onAccepted: panel.work.add(selectedFile.toString())
    }
    FileDialog {
        id: where
        property int index: 0
        title: qsTr("Guardar")
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (panel.work.save(index, selectedFile.toString())) { panel.close(); panel.told(qsTr("Guardado")) }
            else panel.trouble = qsTr("No se ha podido guardar")
        }
    }
}
