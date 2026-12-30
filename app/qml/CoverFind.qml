import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// The personal data of the document (and any words typed), to choose which
// are covered. What is chosen gets its box on the page; «Tapar» does it.
Popup {
    id: panel
    objectName: "coverFind"
    required property var app
    readonly property var work: app.reader.covering
    property var off: ({})         // the ones not wanted, by their place in the list
    property int wanted: 0
    signal chosen(var areas, int things)
    readonly property var names: ({ text: qsTr("Lo escrito arriba"), id: qsTr("DNI y NIE"), phone: qsTr("Teléfonos"), email: qsTr("Correos"),
                                    account: qsTr("Cuentas bancarias"), card: qsTr("Tarjetas"), social: qsTr("Seguridad Social"),
                                    company: qsTr("Empresas (CIF)") })
    function begin() { box.text = ""; open(); work.look("") }
    function count() { wanted = work.found.filter((one, i) => !(i in off ? off[i] : !one.sure)).length }
    function put() {
        var areas = []
        work.found.forEach((one, i) => { if (!(i in off ? off[i] : !one.sure)) areas = areas.concat(one.areas) })
        var things = wanted
        close()
        chosen(areas, things)
    }
    Connections {
        target: panel.work
        function onFoundChanged() { panel.off = ({}); panel.count(); places.restart() }
    }
    onOpened: places.restart()
    onClosed: { work.stop(); Qt.inputMethod.hide() }
    Timer { id: places; interval: 400; onTriggered: panel.app.report("tapar-elegidos", go) }
    modal: true
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(app.height - app.statusBar - 24, 640 + app.gestureBar)
    padding: 12
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    contentItem: Item {
        Label {
            id: title
            leftPadding: 8
            text: qsTr("Buscar datos"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
        }
        TextField {
            id: box
            objectName: "tapar-texto"
            anchors { top: title.bottom; topMargin: 8; left: parent.left; right: parent.right }
            font.pixelSize: 16
            placeholderText: qsTr("También un nombre, una dirección…")
            inputMethodHints: Qt.ImhNoPredictiveText
            onAccepted: Qt.inputMethod.hide()
            onTextEdited: typed.restart()
            Timer { id: typed; interval: 600; onTriggered: panel.work.look(box.text) }
        }
        ListView {
            id: list
            objectName: "datos-encontrados"
            anchors { top: box.bottom; topMargin: 8; left: parent.left; right: parent.right; bottom: go.top }
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            model: panel.work.found
            delegate: CheckDelegate {
                id: row
                required property var modelData
                required property int index
                objectName: "dato-" + index
                width: list.width
                height: 64
                text: modelData.text  // said by TalkBack; and the box goes to the right with it
                leftPadding: 8; rightPadding: 8
                checked: !(index in panel.off ? panel.off[index] : !modelData.sure)
                contentItem: Column {
                    rightPadding: row.indicator.width + 8
                    anchors.verticalCenter: parent ? parent.verticalCenter : undefined
                    Label {
                        width: parent.width - parent.rightPadding
                        text: row.modelData.text
                        elide: Text.ElideMiddle
                        font.pixelSize: 16
                        color: panel.app.inkColor
                    }
                    Label {
                        width: parent.width - parent.rightPadding
                        elide: Text.ElideRight
                        font.pixelSize: 13
                        color: panel.app.mutedColor
                        text: (row.modelData.sure ? panel.names[row.modelData.kind] : qsTr("Por comprobar")) + " · "
                              + (row.modelData.pages.length === 1 ? qsTr("página %1").arg(row.modelData.pages[0])
                                                                  : qsTr("%1 páginas").arg(row.modelData.pages.length))
                              + (row.modelData.sure ? "" : " · " + row.modelData.around)
                    }
                }
                onToggled: { panel.off[index] = !checked; panel.count() }
            }
        }
        Label {
            anchors { left: list.left; right: list.right; verticalCenter: list.verticalCenter; margins: 16 }
            visible: list.count === 0
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            font.pixelSize: 15
            color: panel.app.mutedColor
            text: panel.work.looking ? qsTr("Buscando…")
                : panel.work.imagePages > 0 ? qsTr("Hay páginas que son imágenes: usa antes «Reconocer texto», o tapa pasando el dedo.")
                : qsTr("No se han encontrado datos. Escribe arriba lo que quieras tapar.")
        }
        Button {
            id: go
            objectName: "tapar-elegidos"
            anchors { right: parent.right; bottom: parent.bottom }
            height: 52
            flat: true
            enabled: panel.wanted > 0 && !panel.work.looking
            text: panel.wanted > 0 ? qsTr("Elegir (%1)").arg(panel.wanted) : qsTr("Elegir")
            font.pixelSize: 16; font.capitalization: Font.MixedCase
            Material.foreground: panel.app.accentColor
            onClicked: panel.put()
        }
    }
}
