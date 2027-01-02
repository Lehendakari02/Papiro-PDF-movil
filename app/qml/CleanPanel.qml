import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// «Copia sin anotaciones»: what the PDF has, and what goes in the copy
// besides one's own marks. The work is done in app/limpia.py.
Popup {
    id: panel
    objectName: "cleanPanel"
    required property var app
    readonly property var work: app.reader.cleaning
    readonly property var found: work.found
    readonly property bool known: found.anything !== undefined
    readonly property bool held: work.busy
    property bool theirs: false
    property bool pictures: false
    property bool additions: true
    function ask() { theirs = false; pictures = false; additions = true; open(); work.look() }
    parent: Overlay.overlay
    modal: true
    closePolicy: work.busy ? Popup.NoAutoClose : Popup.CloseOnEscape | Popup.CloseOnPressOutside
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    Connections {
        target: panel.work
        function onKept(done, left) {
            if (done) panel.close()
            panel.app.tell(!done ? qsTr("No se ha podido hacer la copia")
                           : left > 0 ? qsTr("Copia guardada. En %1 páginas no se ha podido quitar el margen.").arg(left) : qsTr("Copia guardada"))
        }
    }
    Connections { target: panel.work; function onFoundChanged() { places.restart() } }
    Timer { id: places; interval: 400; onTriggered: panel.app.report("limpia-guardar", keep) }
    FileDialog {
        id: where
        title: qsTr("Guardar una copia")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "pdf"
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        selectedFile: panel.app.reader.name + " (" + qsTr("sin anotaciones") + ").pdf"
        onAccepted: panel.work.make(selectedFile.toString(), panel.theirs, panel.pictures, panel.additions)
    }
    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 6
        wrapMode: Text.WordWrap
        font.pixelSize: 15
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
    contentItem: Flickable {
        implicitHeight: all.height
        contentHeight: all.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator { }
        Column {
            id: all
            width: parent.width
            enabled: !panel.work.busy
            Label { leftPadding: 8; text: qsTr("Copia sin anotaciones"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
            Told {
                text: !panel.known ? (panel.found.trouble ? qsTr("No se ha podido mirar este PDF.") : qsTr("Mirando el documento…"))
                    : !panel.found.anything ? qsTr("Este PDF no tiene anotaciones: la copia sería igual.")
                    : qsTr("Una copia del PDF sin lo que has puesto encima: subrayados, notas, dibujos, textos y marcadores. Lo rellenado en un formulario se queda. Tu PDF no cambia.")
            }
            Told {
                visible: panel.found.signed === true
                color: panel.app.inkColor
                text: qsTr("Este PDF está firmado con certificado: en la copia, la firma ya no valdrá.")
            }
            Choice {
                objectName: "limpia-firmas"
                visible: panel.found.pictures > 0
                text: qsTr("Quitar también mis firmas y sellos (%1)").arg(panel.found.pictures || 0)
                checked: panel.pictures
                onToggled: panel.pictures = checked
            }
            Choice {
                objectName: "limpia-otros"
                visible: panel.found.theirs > 0
                text: qsTr("Quitar también lo que pusieron otros programas (%1)").arg(panel.found.theirs || 0)
                checked: panel.theirs
                onToggled: panel.theirs = checked
            }
            Choice {
                objectName: "limpia-hojas"
                visible: panel.found.margins > 0 || panel.found.sheets > 0
                text: qsTr("Quitar también los márgenes y las hojas que añadiste")
                checked: panel.additions
                onToggled: panel.additions = checked
            }
            Button {
                id: keep
                objectName: "limpia-guardar"
                anchors.right: parent.right
                height: 52
                flat: true
                enabled: panel.known && panel.found.anything === true && !panel.work.busy
                font.pixelSize: 16; font.capitalization: Font.MixedCase
                Material.foreground: panel.app.accentColor
                text: panel.work.busy ? qsTr("Haciendo la copia…") : qsTr("Guardar la copia…")
                onClicked: where.open()
            }
        }
    }
}
