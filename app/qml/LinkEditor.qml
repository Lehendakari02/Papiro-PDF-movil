import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Where some words lead: a web or an e-mail, or a place of this PDF.
Dialog {
    id: panel
    required property var app
    objectName: "linkEditor"
    property bool within: false    // a place of this PDF
    property bool there: false     // the words have a link already
    property int asked: 0          // number of the place being looked for
    property string complaint
    readonly property var links: app.reader.links
    function ask(now) {
        there = now.has
        within = now.page >= 0
        web.text = now.address
        place.text = within ? String(now.page + 1) : ""
        asked = 0
        complaint = ""
        open()
        app.reader.log("Enlace: " + (now.address || (within ? "página " + (now.page + 1) : "nuevo")))
    }
    function put() {
        if (!within) {
            if (!links.valid(web.text)) complaint = qsTr("Escribe una web, como «www.boe.es», o un correo")
            else if (links.toAddress(web.text)) finished(qsTr("Enlace puesto"))
            return
        }
        var text = place.text.trim()
        if (/^[0-9]+$/.test(text)) {
            var number = parseInt(text)
            if (number < 1 || number > app.pageCount) complaint = qsTr("Hay páginas de la 1 a la %1").arg(app.pageCount)
            else if (links.toPage(number - 1, 0)) finished(qsTr("Enlace puesto"))
            return
        }
        asked = app.reader.goTo(text)
        complaint = asked > 0 ? "" : qsTr("Escribe un número de página o un sitio, como «art. 14»")
    }
    function finished(text) { close(); app.tell(text, true) }
    Connections {
        target: panel.app.reader
        function onPlaceFound(number, page, top) {
            if (!panel.opened || number !== panel.asked) return
            panel.asked = 0
            if (page < 0) panel.complaint = qsTr("«%1» no está en el documento").arg(place.text.trim())
            else if (panel.links.toPage(page, top)) panel.finished(qsTr("Enlace puesto"))
        }
    }
    modal: true
    x: (app.width - width) / 2
    y: app.statusBar + (app.width > app.height ? 8 : 56)
    width: Math.min(app.width - 32, 420)
    title: there ? qsTr("Cambiar el enlace") : qsTr("Enlace")
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    onOpened: { focusField(); reportLink.restart() }
    onClosed: { asked = 0; Qt.inputMethod.hide() }
    function focusField() {
        Qt.callLater(function () { (panel.within ? place : web).forceActiveFocus(); Qt.inputMethod.show() })
    }
    Timer {
        id: reportLink
        interval: 400
        onTriggered: { panel.app.report("enlace-poner", putButton); panel.app.report("enlace-dentro", inside) }
    }
    contentItem: Column {
        spacing: 8
        TabBar {
            width: parent.width
            background: Item {}
            currentIndex: panel.within ? 1 : 0
            TabButton {
                objectName: "enlace-fuera"
                text: qsTr("Web o correo"); font.capitalization: Font.MixedCase; focusPolicy: Qt.NoFocus
                onClicked: { panel.within = false; panel.complaint = ""; panel.focusField() }
            }
            TabButton {
                id: inside
                objectName: "enlace-dentro"
                text: qsTr("Este PDF"); font.capitalization: Font.MixedCase; focusPolicy: Qt.NoFocus
                onClicked: { panel.within = true; panel.complaint = ""; panel.focusField() }
            }
        }
        TextField {
            id: web
            objectName: "enlace-web"
            visible: !panel.within
            width: parent.width
            font.pixelSize: 17
            placeholderText: qsTr("Dirección o correo")
            inputMethodHints: Qt.ImhUrlCharactersOnly | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            onTextEdited: panel.complaint = ""
            onAccepted: panel.put()
        }
        TextField {
            id: place
            objectName: "enlace-sitio"
            visible: panel.within
            width: parent.width
            font.pixelSize: 17
            placeholderText: qsTr("Página o artículo")
            inputMethodHints: Qt.ImhPreferNumbers | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            onTextEdited: { panel.asked = 0; panel.complaint = "" }
            onAccepted: panel.put()
        }
        Label {
            objectName: "enlace-queja"
            width: parent.width
            visible: text !== ""
            wrapMode: Text.WordWrap
            font.pixelSize: 14
            color: panel.complaint !== "" ? (panel.app.night ? "#f2a19a" : "#b3261e") : panel.app.mutedColor
            text: panel.asked > 0 ? qsTr("Buscando…") : panel.complaint
        }
    }
    footer: DialogButtonBox {
        Button {
            objectName: "enlace-quitar"
            visible: panel.there
            text: qsTr("Quitar"); flat: true; focusPolicy: Qt.NoFocus
            DialogButtonBox.buttonRole: DialogButtonBox.ResetRole
            onClicked: if (panel.links.remove()) panel.finished(qsTr("Enlace quitado"))
        }
        Button {
            text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
        }
        Button {
            id: putButton
            objectName: "enlace-poner"
            text: qsTr("Poner"); flat: true; focusPolicy: Qt.NoFocus
            enabled: (panel.within ? place.text : web.text).trim() !== "" && panel.asked === 0
            onClicked: panel.put()  // (not a role: it may complain and stay)
        }
    }
}
