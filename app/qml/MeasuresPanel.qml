import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// What has been measured in the PDF: the list with its totals, to go to each
// one, give it a name or take the list to a spreadsheet (app/medir.py).
Popup {
    id: panel
    objectName: "measuresPanel"
    required property var app
    readonly property var work: app.reader.measuring
    property var rows: []
    property var sums: ({})
    property string chosen: ""     // the name of the one whose buttons are in sight
    readonly property var kinds: ({ distance: qsTr("Distancia"), perimeter: qsTr("Perímetro"), area: qsTr("Superficie") })
    signal go(int page, string name, real top)
    signal told(string text)
    function read() { rows = work.rows(); sums = work.totals() }
    function ask(name) {
        read()
        chosen = name || ""
        open()
    }
    // (Reading them again rebuilds the rows: the list stays where it was.)
    function readAgain() {
        var at = list.contentY
        read()
        list.contentY = Math.max(0, Math.min(at, list.contentHeight - list.height))
        whole.restart()
    }
    Connections { target: panel.visible ? panel.work : null; function onChanged() { later.restart() } }
    Timer { id: later; interval: 0; onTriggered: panel.readAgain() }
    // The one whose buttons are in sight is seen whole, once it has grown.
    onChosenChanged: whole.restart()
    Timer {
        id: whole
        interval: 60
        onTriggered: { for (var i = 0; i < panel.rows.length; i++) if (panel.chosen && panel.rows[i].name === panel.chosen) list.positionViewAtIndex(i, ListView.Contain) }
    }
    onOpened: { whole.restart(); places.restart() }
    onClosed: Qt.inputMethod.hide()
    Timer { id: places; interval: 400; onTriggered: if (copy.visible) panel.app.report("medidas-copiar", copy) }
    modal: true
    property bool writing: false   // a name: at the top, clear of the keyboard
    x: (app.width - width) / 2
    y: writing ? app.statusBar + 8 : app.height - height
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
        Label { id: title; leftPadding: 8; text: qsTr("Medidas"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
        Told {
            id: about
            anchors.top: title.bottom
            text: panel.rows.length === 0 ? qsTr("Aún no hay ninguna.")
                : ["distance", "perimeter", "area"].filter((kind) => panel.sums[kind]).map((kind) => qsTr("%1, en total: %2").arg(panel.kinds[kind]).arg(panel.sums[kind])).join("\n")
        }
        ListView {
            id: list
            objectName: "medidas-lista"
            anchors { top: about.bottom; left: parent.left; right: parent.right; bottom: foot.top }
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: panel.rows
            ScrollIndicator.vertical: ScrollIndicator { }
            delegate: Column {
                id: one
                required property var modelData
                required property int index
                readonly property bool open: modelData.name !== "" && panel.chosen === modelData.name
                width: list.width
                ItemDelegate {
                    objectName: "medida-" + one.index
                    Accessible.name: panel.app.spoken(contentItem)
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    contentItem: Column {
                        Label {
                            width: parent.width
                            text: (one.modelData.title ? one.modelData.title + ": " : "") + one.modelData.text
                            elide: Text.ElideRight; font.pixelSize: 17; color: panel.app.inkColor
                        }
                        Label {
                            width: parent.width
                            text: panel.kinds[one.modelData.kind] + " · " + qsTr("Página %1").arg(one.modelData.page + 1)
                                + (one.modelData.around ? " · " + qsTr("contorno %1").arg(one.modelData.around) : "")
                            elide: Text.ElideRight
                            font.pixelSize: 13; color: panel.app.mutedColor
                        }
                    }
                    onClicked: panel.chosen = one.open ? "" : one.modelData.name
                }
                Item { visible: one.open && one.modelData.ours; width: 1; height: 8 }
                TextField {
                    objectName: "medida-nombre"
                    visible: one.open && one.modelData.ours
                    x: 8; width: parent.width - 16
                    font.pixelSize: 16
                    placeholderText: qsTr("Ponle nombre: Salón, Pasillo…")
                    maximumLength: 80
                    text: one.modelData.title
                    onActiveFocusChanged: panel.writing = activeFocus
                    onAccepted: { focus = false; Qt.inputMethod.hide() }
                    onEditingFinished: if (text !== one.modelData.title) panel.work.rename(one.modelData.page, one.modelData.name, text)
                }
                Flow {
                    visible: one.open
                    width: parent.width
                    Go {
                        objectName: "medida-ver"
                        text: qsTr("Ver")
                        onClicked: { panel.close(); panel.go(one.modelData.page, one.modelData.name, one.modelData.top) }
                    }
                    Go {
                        objectName: "medida-menor"
                        visible: one.modelData.ours
                        text: qsTr("Número más pequeño")
                        onClicked: panel.work.grow(one.modelData.page, one.modelData.name, 0.8)
                    }
                    Go {
                        objectName: "medida-mayor"
                        visible: one.modelData.ours
                        text: qsTr("Más grande")
                        onClicked: panel.work.grow(one.modelData.page, one.modelData.name, 1.25)
                    }
                    Go {
                        objectName: "medida-borrar"
                        visible: one.modelData.ours
                        text: qsTr("Borrar")
                        onClicked: {
                            panel.chosen = ""
                            if (panel.app.marks.remove(one.modelData.page, one.modelData.name)) panel.told(qsTr("Borrado"))
                        }
                    }
                }
            }
        }
        Item {
            id: foot
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: copy.visible ? copy.height : 8
            Go {
                id: copy
                objectName: "medidas-copiar"
                visible: panel.rows.length > 0
                anchors.right: parent.right
                text: qsTr("Copiar la lista")
                onClicked: {
                    panel.work.copyList([qsTr("Página"), qsTr("Qué es"), qsTr("Nombre"), qsTr("Medida"), qsTr("Unidad"), qsTr("Contorno")], panel.kinds)
                    panel.close()
                    panel.told(qsTr("Lista copiada: pégala en una hoja de cálculo o en un mensaje."))
                }
            }
        }
    }
}
