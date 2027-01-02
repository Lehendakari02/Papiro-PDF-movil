import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Propiedades: the title, author, subject and key words, that can be
// changed, and below what the file is like.
Popup {
    id: panel
    objectName: "factsPanel"
    required property var app
    property var facts: ({})
    readonly property var wrong: ({ print: qsTr("imprimir"), copy: qsTr("copiar"), change: qsTr("cambiarlo"), annotate: qsTr("anotar"), fill: qsTr("rellenar") })
    function ask() {
        facts = app.reader.facts.read()
        title.text = facts.title; author.text = facts.author; subject.text = facts.subject; keywords.text = facts.keywords;
        [title, author, subject, keywords].forEach((one) => one.toStart())  // (a long one, from its beginning)
        open()
    }
    readonly property bool touched: title.text !== facts.title || author.text !== facts.author
                                    || subject.text !== facts.subject || keywords.text !== facts.keywords
    parent: Overlay.overlay
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: panel.app.night ? "#121316" : "#ecebe6" }
    onClosed: Qt.inputMethod.hide()
    onOpened: places.restart()
    Timer { id: places; interval: 400; onTriggered: panel.app.report("propiedades-cerrar", closeButton) }
    component Write: Column {
        property alias text: field.text
        property alias name: field.objectName
        property string label
        function toStart() { field.cursorPosition = 0 }
        width: parent.width
        Label { text: parent.label; font.pixelSize: 14; color: panel.app.mutedColor }
        TextField { id: field; width: parent.width; font.pixelSize: 16; Accessible.name: parent.label }
    }
    component Fact: Column {
        id: fact
        property string label
        property string value
        visible: value !== ""
        width: parent.width
        Label { text: fact.label; font.pixelSize: 14; color: panel.app.mutedColor }
        Label { width: parent.width; text: fact.value; wrapMode: Text.Wrap; font.pixelSize: 16; color: panel.app.inkColor }
    }
    contentItem: Item {
        Rectangle {
            id: bar
            width: parent.width
            height: 56 + panel.app.statusBar
            color: panel.app.barColor
            ToolButton {
                id: closeButton
                objectName: "propiedades-cerrar"
                anchors { left: parent.left; leftMargin: 4 + panel.app.safeLeft; bottom: parent.bottom }
                width: 56; height: 56
                contentItem: Item { LineIcon { anchors.centerIn: parent; path: panel.app.icons.back; colour: panel.app.inkColor } }
                onClicked: panel.close()
                Accessible.name: qsTr("Volver")
            }
            Label {
                anchors { left: closeButton.right; right: keep.left; verticalCenter: closeButton.verticalCenter }
                text: qsTr("Propiedades")
                elide: Text.ElideRight
                font.pixelSize: 18
                color: panel.app.inkColor
            }
            Button {
                id: keep
                objectName: "propiedades-cambiar"
                anchors { right: parent.right; rightMargin: 8 + panel.app.safeRight; verticalCenter: closeButton.verticalCenter }
                height: 48
                flat: true; focusPolicy: Qt.NoFocus
                enabled: panel.touched
                Material.foreground: panel.app.accentColor
                font.capitalization: Font.MixedCase; font.pixelSize: 16
                text: qsTr("Cambiar")
                onClicked: {
                    var done = panel.app.reader.facts.change(title.text, author.text, subject.text, keywords.text)
                    panel.close()
                    if (done) panel.app.offer(qsTr("Propiedades cambiadas"), qsTr("Deshacer"), () => panel.app.marks.undo())
                }
            }
        }
        Flickable {
            id: body
            anchors { top: bar.bottom; bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
            width: Math.min(parent.width - 2 * Math.max(20, panel.app.safeLeft, panel.app.safeRight), 640)
            contentHeight: all.height + 32 + panel.app.gestureBar
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: all
                y: 16
                width: parent.width
                spacing: 12
                Write { id: title; name: "propiedad-titulo"; label: qsTr("Título") }
                Write { id: author; name: "propiedad-autor"; label: qsTr("Autor") }
                Write { id: subject; name: "propiedad-asunto"; label: qsTr("Asunto") }
                Write { id: keywords; name: "propiedad-claves"; label: qsTr("Palabras clave") }
                Fact { label: qsTr("Páginas"); value: panel.facts.pages === undefined ? "" : panel.facts.pages + " · " + panel.facts.size + (panel.facts.differ ? " · " + qsTr("no todas son iguales") : "") }
                Fact { label: qsTr("Creado"); value: panel.facts.created || "" }
                Fact { label: qsTr("Cambiado"); value: panel.facts.modified || "" }
                Fact { label: qsTr("Hecho con"); value: [panel.facts.creator, panel.facts.producer].filter((one) => one).join(" · ") }
                Fact { label: qsTr("Versión de PDF"); value: [panel.facts.version, panel.facts.pdfa].filter((one) => one).join(" · ") }
                Fact { label: qsTr("Campos de formulario"); value: panel.facts.fields > 0 ? "" + panel.facts.fields : "" }
                Fact { label: qsTr("Firmas con certificado"); value: panel.facts.signatures > 0 ? "" + panel.facts.signatures : "" }
                Fact { label: qsTr("Archivos adjuntos"); value: panel.facts.attachments > 0 ? "" + panel.facts.attachments : "" }
                Fact {
                    label: qsTr("Protección")
                    value: !panel.facts.encrypted ? "" : (panel.facts.forbidden || []).length === 0 ? qsTr("Con contraseña")
                        : qsTr("No deja: %1").arg(panel.facts.forbidden.map((one) => panel.wrong[one]).join(", "))
                }
                Fact { label: qsTr("Tipos de letra"); value: (panel.facts.fonts || []).map((one) => one.name + (one.inside ? "" : " (" + qsTr("no va dentro") + ")")).join(", ") }
            }
        }
    }
}
