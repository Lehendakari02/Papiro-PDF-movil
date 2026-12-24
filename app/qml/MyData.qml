import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Mis datos: what forms ask for again and again, written once and kept only
// on this phone. Going back keeps it; there is nothing to lose here.
Popup {
    id: mine
    required property var app
    property bool thenFill: false        // opened from "Rellenar con mis datos"
    signal kept(bool fill)
    objectName: "myData"
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: mine.app.night ? "#121316" : "#ecebe6" }
    readonly property var names: ({
        name: qsTr("Nombre"), surnames: qsTr("Apellidos"), id: qsTr("DNI / NIE"), birth: qsTr("Fecha de nacimiento"),
        address: qsTr("Dirección"), postcode: qsTr("Código postal"), town: qsTr("Localidad"),
        province: qsTr("Provincia"), phone: qsTr("Teléfono"), email: qsTr("Correo electrónico"), iban: qsTr("IBAN (cuenta)")
    })
    readonly property var hints: ({
        birth: Qt.ImhPreferNumbers, postcode: Qt.ImhDigitsOnly, phone: Qt.ImhDialableCharactersOnly,
        email: Qt.ImhEmailCharactersOnly, id: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase,
        iban: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase
    })
    property var keys: []
    onAboutToShow: { keys = []; keys = app.reader.forms.dataKeys; list.contentY = 0 }
    onOpened: places.restart()
    onAboutToHide: {
        var values = {}
        for (var i = 0; i < boxes.count; i++) values[keys[i]] = boxes.itemAt(i).box.text
        app.reader.forms.keepData(values)
        Qt.inputMethod.hide()
    }
    onClosed: { var fill = thenFill; thenFill = false; kept(fill) }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            mine.app.report("cerrar-datos", closeButton)
            for (var i = 0; i < Math.min(boxes.count, 3); i++) mine.app.report("dato-" + mine.keys[i], boxes.itemAt(i).box)
        }
    }
    Rectangle {
        id: bar
        width: parent.width
        height: 56 + mine.app.statusBar
        z: 1
        color: mine.app.barColor
        ToolButton {
            id: closeButton
            objectName: "cerrar-datos"
            anchors { left: parent.left; leftMargin: 4 + mine.app.safeLeft; bottom: parent.bottom }
            width: 56; height: 56
            contentItem: Item {
                LineIcon { anchors.centerIn: parent; path: mine.app.icons.back; colour: mine.app.inkColor }
            }
            onClicked: mine.close()
            Accessible.name: qsTr("Volver al documento")
        }
        Label {
            anchors { left: closeButton.right; verticalCenter: closeButton.verticalCenter }
            text: qsTr("Mis datos")
            font.pixelSize: 18
            color: mine.app.inkColor
        }
    }
    Flickable {
        id: list
        objectName: "dataList"
        anchors { top: bar.bottom; bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        width: Math.min(parent.width - 32 - mine.app.safeLeft - mine.app.safeRight, 560)
        contentHeight: column.height
        // Room for the last ones to go up, clear of the keyboard.
        bottomMargin: height * 0.55
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: column
            width: parent.width
            topPadding: 16
            spacing: 14
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                text: qsTr("Se guardan solo en este móvil, para rellenar formularios de un toque. Escribe los que quieras.")
                font.pixelSize: 15
                color: mine.app.mutedColor
            }
            Repeater {
                id: boxes
                model: mine.keys
                delegate: Column {
                    id: row
                    required property string modelData
                    required property int index
                    property alias box: field
                    width: column.width
                    spacing: 4
                    TextField {
                        id: field
                        objectName: "dato-" + row.modelData
                        width: parent.width
                        placeholderText: mine.names[row.modelData]
                        text: mine.app.reader.forms.datum(row.modelData)
                        font.pixelSize: 17
                        inputMethodHints: mine.hints[row.modelData] || Qt.ImhNone
                        onAccepted: {
                            var next = boxes.itemAt(row.index + 1)
                            if (next) next.box.forceActiveFocus()
                            else { focus = false; Qt.inputMethod.hide() }
                        }
                        // The one being written, in the upper part.
                        onActiveFocusChanged: if (activeFocus)
                            list.contentY = Math.max(0, Math.min(row.y - 24, list.contentHeight + list.bottomMargin - list.height))
                    }
                    Label {
                        width: parent.width
                        visible: text !== ""
                        wrapMode: Text.WordWrap
                        // A gentle note, never a wall: it can be a passport.
                        text: !mine.app.reader.forms.looksWrong(row.modelData, field.text) || field.activeFocus ? ""
                              : row.modelData === "iban" ? qsTr("Revisa el IBAN: los números no cuadran.")
                              : qsTr("Revisa el número: la letra o el dígito de control no cuadra.")
                        font.pixelSize: 14
                        color: mine.app.night ? "#f2a19a" : "#b3261e"
                    }
                }
            }
        }
    }
}
