import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Comprobar firmas: who signed the PDF, when, and whether each signature is
// good (app/certificado.py).
Popup {
    id: panel
    objectName: "signaturesPanel"
    required property var app
    readonly property var work: app.reader.certified
    property bool trouble: false
    function ask() { trouble = false; work.check(); open() }
    Connections {
        target: panel.work
        function onFailed() { if (panel.opened) panel.trouble = true }
        function onCheckedChanged() { places.restart() }
    }
    onOpened: places.restart()
    Timer { id: places; interval: 400; onTriggered: if (list.count) panel.app.report("firma-comprobada-0", list.itemAt(0)) }
    // The first thing that is wrong, or that it is good.
    function verdict(one) {
        if (one.problem) return qsTr("No se ha podido comprobar")
        if (!one.intact) return qsTr("No vale: el PDF no es el que se firmó")
        if (one.overstepped) return qsTr("Cambiado después de firmar")
        if (!one.trusted) return qsTr("Sin cambios, pero no se sabe de quién es")
        return qsTr("Vale")
    }
    function told(one) {
        var said = []
        if (one.when !== "") said.push(one.stamped ? qsTr("Firmado el %1, con sello de tiempo.").arg(one.when)
                                                   : qsTr("Firmado el %1, según el reloj de quien firmó.").arg(one.when))
        if (one.issuer !== "") said.push(qsTr("Certificado de %1.").arg(one.issuer))
        if (!one.problem && one.intact && !one.trusted)
            said.push(qsTr("Android no conoce a la autoridad que dio el certificado. Puedes comprobarla en VALIDe, la web del Gobierno."))
        if (one.intact && !one.overstepped)
            said.push({ same: qsTr("El PDF no ha cambiado desde entonces."), signatures: qsTr("Después solo se han añadido otras firmas."),
                        filled: qsTr("Después se han rellenado campos o añadido firmas, y está permitido."),
                        notes: qsTr("Después se han añadido notas o marcas, y está permitido.") }[one.after] || "")
        return said.filter((text) => text !== "").join(" ")
    }
    modal: true
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 16 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }

    contentItem: Flickable {
        implicitHeight: sheet.height
        contentHeight: sheet.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator { }
        Column {
            id: sheet
            width: parent.width
            spacing: 8
            Label { leftPadding: 8; text: qsTr("Firmas de este PDF"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
            ProgressBar { x: 8; width: parent.width - 16; visible: panel.work.checking; indeterminate: true }
            Label {
                objectName: "firmas-dice"
                width: parent.width
                visible: text !== ""
                padding: 8
                wrapMode: Text.WordWrap
                font.pixelSize: 15
                color: panel.app.inkColor
                text: panel.trouble ? qsTr("No se han podido leer las firmas.")
                    : panel.work.checking || list.count ? ""
                    : qsTr("No tiene firmas con certificado. Una firma dibujada no se puede comprobar.")
            }
            Repeater {
                id: list
                model: panel.work.report
                ItemDelegate {
                    id: row
                    required property var modelData
                    required property int index
                    objectName: "firma-comprobada-" + index
                    Accessible.name: panel.app.spoken(contentItem)
                    width: parent.width
                    height: words.height + 20
                    enabled: modelData.page >= 0
                    onClicked: { panel.close(); panel.app.goToPage(modelData.page) }
                    Rectangle {
                        x: 8; y: 14
                        width: 12; height: 12; radius: 6
                        color: row.modelData.good ? "#2e9e5b" : row.modelData.problem || !row.modelData.intact || row.modelData.overstepped ? "#d64545" : "#d99a1c"
                    }
                    contentItem: Item {
                        Column {
                            id: words
                            x: 16
                            width: parent.width - 16
                            spacing: 2
                            Label {
                                width: parent.width
                                text: row.modelData.signer || qsTr("Firma sin nombre")
                                wrapMode: Text.Wrap
                                font.pixelSize: 16; font.weight: Font.Medium
                                color: panel.app.inkColor
                            }
                            Label { width: parent.width; text: panel.verdict(row.modelData); wrapMode: Text.WordWrap; font.pixelSize: 15; font.bold: true; color: panel.app.inkColor }
                            Label { width: parent.width; text: panel.told(row.modelData); wrapMode: Text.WordWrap; font.pixelSize: 14; color: panel.app.mutedColor }
                        }
                    }
                }
            }
        }
    }
}
