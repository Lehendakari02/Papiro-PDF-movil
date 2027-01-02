import QtQuick
import QtQuick.Controls

// «Buscar en todos tus documentos»: the field over the list of documents and,
// while something is written in it, what was found instead of the list. Of
// each document, its name, how many times, and the first ones; a touch opens
// it there, with the same search in it.
Item {
    id: everywhere
    required property var app
    signal going()                 // a result was touched: the list closes
    readonly property bool asking: field.text.trim() !== ""
    readonly property real fieldHeight: 60
    property var groups: []
    property int number: 0
    property int looked: 0
    property int among: 0
    property int locked: 0
    property int total: 0
    property bool done: true
    property string asked: ""
    function clear() { field.text = ""; look("") }
    function look(words) {
        waiting.stop()
        words = words.trim()
        if (words === asked) return
        asked = words
        groups = []; total = 0; locked = 0; looked = 0; among = 0
        done = words.length < 2
        number = app.reader.everywhere.start(done ? "" : words)
    }
    function escaped(text) { return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    function open(group, page) {
        var words = asked
        Qt.inputMethod.hide()
        everywhere.going()
        if (group.now) app.findHere(words, page)
        else app.reader.openFound(group.path, page, words)
    }
    Timer { id: waiting; interval: 500; onTriggered: everywhere.look(field.text) }
    Connections {
        target: everywhere.asking || everywhere.asked !== "" ? everywhere.app.reader.everywhere : null
        function onFound(number, group) {
            if (number !== everywhere.number) return
            everywhere.total += group.total
            var at = list.contentY
            everywhere.groups = everywhere.groups.concat([group])
            list.contentY = at  // (what is being read stays where it is)
            places.restart()
        }
        function onProgress(number, looked, among) {
            if (number === everywhere.number) { everywhere.looked = looked; everywhere.among = among }
        }
        function onFinished(number, total, locked) {
            if (number === everywhere.number) { everywhere.done = true; everywhere.locked = locked }
        }
    }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            var first = list.itemAtIndex(0)
            if (first && first.children.length) everywhere.app.report("encontrado-0", first)
        }
    }
    onVisibleChanged: if (visible) fieldPlace.restart()
    Timer {
        id: fieldPlace
        interval: 400
        onTriggered: everywhere.app.report("buscar-todos", field)
    }
    Rectangle {
        id: box
        x: 12; y: 8
        width: parent.width - 24; height: 48
        radius: 24
        color: everywhere.app.barColor
        border.width: field.activeFocus ? 1.5 : 0
        border.color: everywhere.app.accentColor
        LineIcon {
            id: lens
            anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
            path: everywhere.app.icons.search; colour: everywhere.app.mutedColor
        }
        TextField {
            id: field
            objectName: "buscar-todos"
            anchors { left: lens.right; leftMargin: 2; right: wipe.left; verticalCenter: parent.verticalCenter }
            height: parent.height
            background: null
            color: everywhere.app.inkColor
            font.pixelSize: 16
            inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
            Accessible.name: hint.text
            Label {
                id: hint
                x: field.leftPadding
                width: field.width - x
                anchors.verticalCenter: parent.verticalCenter
                visible: field.text === "" && field.preeditText === ""
                text: qsTr("Buscar en todos")
                font.pixelSize: 16
                elide: Text.ElideRight
                color: everywhere.app.mutedColor
            }
            onTextChanged: waiting.restart()
            onAccepted: { everywhere.look(text); Qt.inputMethod.hide() }
        }
        ToolButton {
            id: wipe
            objectName: "buscar-todos-nada"
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            width: 48; height: 48
            visible: field.text !== ""
            contentItem: Item {
                LineIcon { anchors.centerIn: parent; scale: 0.8; path: everywhere.app.icons.close; colour: everywhere.app.mutedColor }
            }
            onClicked: { everywhere.clear(); field.forceActiveFocus() }
            Accessible.name: qsTr("Borrar lo escrito")
        }
    }
    ListView {
        id: list
        objectName: "encontrados"
        anchors { top: box.bottom; topMargin: 4; left: parent.left; right: parent.right; bottom: parent.bottom }
        visible: everywhere.asking
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        bottomMargin: 16
        model: everywhere.groups
        onMovementStarted: Qt.inputMethod.hide()
        header: Label {
            width: list.width
            leftPadding: 20; rightPadding: 20; topPadding: 6; bottomPadding: 6
            wrapMode: Text.Wrap
            font.pixelSize: 14
            color: everywhere.app.mutedColor
            Accessible.role: Accessible.StaticText
            text: field.text.trim().length < 2 ? qsTr("Escribe al menos dos letras")
                : !everywhere.done || everywhere.asked !== field.text.trim()
                  ? (everywhere.among > 0 ? qsTr("Buscando… %1 de %2 documentos").arg(everywhere.looked).arg(everywhere.among) : qsTr("Buscando…"))
                : (everywhere.total === 0 ? qsTr("No está en ninguno de tus documentos")
                   : everywhere.groups.length === 1 ? qsTr("En un documento") : qsTr("En %1 documentos").arg(everywhere.groups.length))
                  + (everywhere.locked === 0 ? ""
                     : ". " + (everywhere.locked === 1 ? qsTr("No se ha mirado uno que tiene contraseña: ábrelo antes")
                                                       : qsTr("No se han mirado %1 que tienen contraseña: ábrelos antes").arg(everywhere.locked)))
        }
        delegate: Column {
            id: group
            required property var modelData
            required property int index
            width: list.width
            ItemDelegate {
                objectName: "encontrado-" + group.index
                width: parent.width
                leftPadding: 20; rightPadding: 20; topPadding: 14; bottomPadding: 4
                contentItem: Item {
                    implicitHeight: 24
                    Label {
                        anchors { left: parent.left; right: times.left; rightMargin: 12 }
                        text: group.modelData.name
                        font.pixelSize: 17; font.bold: true
                        elide: Text.ElideMiddle
                        color: everywhere.app.inkColor
                    }
                    Label {
                        id: times
                        anchors.right: parent.right
                        text: group.modelData.total + (group.modelData.more ? "+" : "")
                        font.pixelSize: 15
                        color: everywhere.app.accentColor
                    }
                }
                Accessible.name: group.modelData.name + ", " + qsTr("%1 resultados").arg(group.modelData.total)
                onClicked: everywhere.open(group.modelData, group.modelData.hits[0].page)
            }
            Repeater {
                model: group.modelData.hits
                delegate: ItemDelegate {
                    required property var modelData
                    required property int index
                    objectName: "encontrado-" + group.index + "-" + index
                    Accessible.name: everywhere.app.spoken(contentItem)
                    width: group.width
                    leftPadding: 20; rightPadding: 20; topPadding: 7; bottomPadding: 7
                    contentItem: Column {
                        spacing: 1
                        Label {
                            text: qsTr("Página %1").arg(modelData.page + 1)
                            font.pixelSize: 13; color: everywhere.app.mutedColor
                        }
                        Label {
                            width: parent.width
                            textFormat: Text.StyledText
                            text: "…" + everywhere.escaped(modelData.before) + "<b>" + everywhere.escaped(modelData.match)
                                + "</b>" + everywhere.escaped(modelData.after) + "…"
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2; elide: Text.ElideRight
                            font.pixelSize: 15
                            color: everywhere.app.inkColor
                        }
                    }
                    onClicked: everywhere.open(group.modelData, modelData.page)
                }
            }
        }
    }
}
