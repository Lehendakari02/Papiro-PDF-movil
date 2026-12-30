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
        province: qsTr("Provincia"), phone: qsTr("Teléfono"), email: qsTr("Correo electrónico"), iban: qsTr("IBAN (cuenta)"),
        company_name: qsTr("Razón social"), company_id: qsTr("CIF / NIF"), rep_name: qsTr("Representante"),
        rep_id: qsTr("DNI del representante"), rep_role: qsTr("Cargo del representante")
    })
    readonly property var hints: ({
        birth: Qt.ImhPreferNumbers, postcode: Qt.ImhDigitsOnly, phone: Qt.ImhDialableCharactersOnly,
        email: Qt.ImhEmailCharactersOnly, id: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase,
        company_id: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase, rep_id: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase,
        iban: Qt.ImhNoPredictiveText | Qt.ImhPreferUppercase
    })
    property int who: 0                  // whose they are: 0, one's own
    property var keys: []
    readonly property var profiles: app.reader.forms.profiles
    function show(which) {
        keys = []
        who = which
        title.text = profiles[which].title
        keys = app.reader.forms.dataKeys(which)
        list.contentY = 0
        if (opened) places.restart()
    }
    function keep() {
        var values = {}
        for (var i = 0; i < boxes.count; i++) values[keys[i]] = boxes.itemAt(i).box.text
        return app.reader.forms.keepData(who, title.text, values)
    }
    function change(to) { keep(); show(to) }  // keeping makes the names again: not from one of them
    function add(company) {
        keep()
        var added = app.reader.forms.addProfile(company, company ? qsTr("Empresa") : qsTr("Otra persona"))
        if (added > 0) show(added)
    }
    onAboutToShow: show(0)
    onOpened: places.restart()
    onAboutToHide: {
        keep()
        Qt.inputMethod.hide()
    }
    onClosed: { app.reader.forms.dropEmptyProfiles(); var fill = thenFill; thenFill = false; kept(fill) }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            mine.app.report("cerrar-datos", closeButton)
            mine.app.report("perfil-nuevo", addButton)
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
            // Whose: one's own, those of other people or companies, and one more.
            Flow {
                width: parent.width
                spacing: 8
                Repeater {
                    model: mine.profiles
                    delegate: Button {
                        required property var modelData
                        required property int index
                        objectName: "perfil-" + index
                        text: modelData.title || qsTr("Yo")
                        width: Math.min(implicitWidth, column.width)
                        font.pixelSize: 15; font.capitalization: Font.MixedCase
                        flat: true; checkable: false; focusPolicy: Qt.NoFocus
                        highlighted: index === mine.who
                        onClicked: if (index !== mine.who) mine.change(index)
                    }
                }
                Button {
                    id: addButton
                    objectName: "perfil-nuevo"
                    text: "+ " + qsTr("Añadir")
                    font.pixelSize: 15; font.capitalization: Font.MixedCase
                    flat: true; focusPolicy: Qt.NoFocus
                    onClicked: addMenu.open()
                    Menu {
                        id: addMenu
                        objectName: "addMenu"
                        y: parent.height
                        background: Rectangle {
                            implicitWidth: 200
                            color: mine.app.barColor; radius: 12
                            border { width: 1; color: Qt.alpha(mine.app.inkColor, 0.18) }
                        }
                        MenuItem { objectName: "perfil-persona"; text: qsTr("Otra persona"); onTriggered: mine.add(false) }
                        MenuItem { objectName: "perfil-empresa"; text: qsTr("Empresa"); onTriggered: mine.add(true) }
                    }
                }
            }
            TextField {
                id: title
                objectName: "perfil-nombre"
                visible: mine.who > 0
                width: parent.width
                placeholderText: qsTr("Nombre del perfil")
                font.pixelSize: 17
                onAccepted: if (boxes.count) boxes.itemAt(0).box.forceActiveFocus()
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
                        text: mine.app.reader.forms.datum(mine.who, row.modelData)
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
            Button {
                objectName: "perfil-quitar"
                visible: mine.who > 0
                text: qsTr("Quitar este perfil")
                font.pixelSize: 15; font.capitalization: Font.MixedCase
                flat: true; focusPolicy: Qt.NoFocus
                Material.foreground: mine.app.night ? "#f2a19a" : "#b3261e"
                onClicked: removeQuestion.open()
            }
        }
    }
    AskDialog {
        id: removeQuestion
        objectName: "removeProfile"
        modal: true
        x: (mine.app.width - width) / 2
        y: (mine.app.height - height) / 2
        width: Math.min(mine.app.width - 32, 420)
        background: Rectangle { color: mine.app.barColor; radius: 16 }
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            text: qsTr("¿Quitar «%1» y sus datos?").arg(title.text)
            font.pixelSize: 16
            color: mine.app.inkColor
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                objectName: "perfil-quitar-si"
                text: qsTr("Quitar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: { var gone = mine.who; mine.show(0); mine.app.reader.forms.removeProfile(gone) }
    }
    readonly property alias addMenu: addMenu
    readonly property alias removeQuestion: removeQuestion
}
