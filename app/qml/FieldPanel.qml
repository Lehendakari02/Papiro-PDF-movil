import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// How a field of the form is: what it is called and what it lets do
// (app/disenar.py). The usual first; the rest, under «Más opciones».
Popup {
    id: panel
    objectName: "fieldPanel"
    required property var app
    property var now: ({ kind: "" })
    property bool more: false
    property string trouble: ""
    readonly property bool letters: now.kind === "text" || now.kind === "date"
    readonly property bool square: now.kind === "check" || now.kind === "radio"
    function ask() {
        now = app.reader.designer.held
        more = false; trouble = ""
        nameBox.text = now.name; helpBox.text = now.label; choicesBox.text = now.choices; onBox.text = now.on
        longBox.text = now.max_length > 0 ? now.max_length : ""
        body.contentY = 0
        open()
    }
    function set(key, value) { var copy = Object.assign({}, now); copy[key] = value; now = copy }
    function finish() {
        var wanted = Object.assign({}, now, { name: nameBox.text, label: helpBox.text, choices: choicesBox.text, on: onBox.text,
                                              max_length: parseInt(longBox.text) || 0 })
        var why = app.reader.designer.change(wanted)
        if (why === "") close()
        else trouble = why === "name" ? qsTr("Ya hay otro campo que se llama así. Elige otro nombre.") : qsTr("No se ha podido cambiar")
    }
    modal: true
    x: (app.width - width) / 2
    // Writing, at the top and half the screen: the keyboard takes the other half.
    readonly property Item writing: [nameBox, choicesBox, onBox, longBox, helpBox].find((one) => one.activeFocus) || null
    onWritingChanged: if (writing) Qt.callLater(function () {
        if (!panel.writing) return
        var at = panel.writing.mapToItem(sheet, 0, 0).y - 32
        body.contentY = Math.max(0, Math.min(at, body.contentHeight - body.height))
    })
    y: writing ? app.statusBar + 8 : app.height - height
    width: app.sheetWidth
    height: Math.min(sheet.implicitHeight + footer.height + topPadding + bottomPadding, writing ? Math.max(200, app.height / 2 - app.statusBar) : app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 4 + (writing ? 0 : app.gestureBar)
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    onOpened: places.restart()
    onClosed: Qt.inputMethod.hide()
    Timer { id: places; interval: 400; onTriggered: panel.app.report("campo-hecho", done) }

    component Heading: Label {
        leftPadding: 8; topPadding: 8
        font.pixelSize: 14; font.bold: true
        color: panel.app.mutedColor
    }
    component Box: TextField {
        x: 8
        width: sheet.width - 16
        font.pixelSize: 16
        onAccepted: { focus = false; Qt.inputMethod.hide() }
    }
    component Choice: SwitchDelegate {
        id: line
        property string key
        width: sheet.width
        height: visible ? Math.max(48, implicitHeight) : 0
        leftPadding: 8; rightPadding: 8
        font.pixelSize: 16
        checked: panel.now[key] === true
        onToggled: panel.set(key, checked)
        contentItem: Label {
            rightPadding: line.indicator.width + 8
            text: line.text; font: line.font
            wrapMode: Text.WordWrap
            verticalAlignment: Text.AlignVCenter
            color: panel.app.inkColor
        }
    }
    // One of a few: [value, name] each.
    component Chips: Flow {
        id: chips
        property string key
        property var options: []
        x: 8
        width: sheet.width - 16
        spacing: 8
        Repeater {
            model: chips.options
            Button {
                id: chip
                required property var modelData
                readonly property bool chosen: panel.now[chips.key] === modelData[0]
                width: Math.max(48, implicitWidth)
                objectName: chips.key + "-" + modelData[0]
                height: 48
                leftPadding: 14; rightPadding: 14
                focusPolicy: Qt.NoFocus
                text: modelData[1]
                font.pixelSize: 15; font.capitalization: Font.MixedCase
                Material.foreground: !chosen ? panel.app.inkColor : panel.app.night ? "#121316" : "white"
                background: Rectangle {
                    radius: height / 2
                    color: chip.chosen ? panel.app.accentColor : "transparent"
                    border { width: chip.chosen ? 0 : 1; color: panel.app.mutedColor }
                }
                onClicked: panel.set(chips.key, modelData[0])
            }
        }
    }
    contentItem: Item {
        Flickable {
            id: body
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: footer.top }
            contentHeight: sheet.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Column {
                id: sheet
                width: body.width
                Label {
                    leftPadding: 8
                    text: panel.app.fieldNames[panel.now.kind] || ""
                    font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
                }
                Heading { text: panel.now.kind === "radio" ? qsTr("Pregunta (la misma en todas sus opciones)") : qsTr("Nombre") }
                Box { id: nameBox; objectName: "campo-nombre" }
                Heading { visible: panel.now.kind === "combo" || panel.now.kind === "list"; text: qsTr("Opciones, una por línea") }
                TextArea {
                    id: choicesBox
                    objectName: "campo-opciones"
                    visible: panel.now.kind === "combo" || panel.now.kind === "list"
                    x: 8; width: sheet.width - 16
                    font.pixelSize: 16
                    wrapMode: TextArea.Wrap
                }
                Heading { visible: panel.square; text: qsTr("Qué se guarda al marcarla") }
                Box { id: onBox; objectName: "campo-valor"; visible: panel.square }
                Heading { visible: panel.now.kind === "date"; text: qsTr("Formato de la fecha") }
                Chips {
                    visible: panel.now.kind === "date"
                    key: "date_format"
                    options: [["dd/mm/yyyy", "31/12/2026"], ["dd-mm-yyyy", "31-12-2026"], ["yyyy-mm-dd", "2026-12-31"], ["d mmmm yyyy", qsTr("31 diciembre 2026")]]
                }
                Choice { objectName: "campo-obligatorio"; key: "required"; text: qsTr("Hay que rellenarlo") }
                Choice { objectName: "campo-lineas"; key: "multiline"; visible: panel.now.kind === "text" && !panel.now.comb; text: qsTr("Varias líneas") }
                Choice { objectName: "campo-otra"; key: "editable"; visible: panel.now.kind === "combo"; text: qsTr("Se puede escribir otra cosa") }
                Button {
                    id: moreButton
                    objectName: "campo-mas"
                    visible: !panel.more
                    height: 48; flat: true
                    focusPolicy: Qt.NoFocus
                    text: qsTr("Más opciones")
                    font.pixelSize: 16; font.capitalization: Font.MixedCase
                    Material.foreground: panel.app.accentColor
                    onClicked: panel.more = true
                }
                Column {
                    visible: panel.more
                    width: parent.width
                    Choice { objectName: "campo-casillas"; key: "comb"; visible: panel.now.kind === "text"; text: qsTr("Una casilla para cada letra (DNI, código postal…)") }
                    Heading { visible: panel.letters; text: qsTr("Máximo de letras") }
                    Box {
                        id: longBox
                        objectName: "campo-letras"
                        visible: panel.letters
                        placeholderText: panel.now.comb ? "9" : qsTr("Sin límite")
                        inputMethodHints: Qt.ImhDigitsOnly
                        validator: IntValidator { bottom: 0; top: 9999 }
                    }
                    Heading { visible: panel.letters; text: qsTr("Alineación") }
                    Chips {
                        visible: panel.letters
                        key: "align"
                        options: [[0, qsTr("Izquierda")], [1, qsTr("Centro")], [2, qsTr("Derecha")]]
                    }
                    Heading { visible: panel.now.kind !== "signature" && !panel.square; text: qsTr("Tamaño de la letra") }
                    Chips {
                        visible: panel.now.kind !== "signature" && !panel.square
                        key: "font_size"
                        options: [[0, qsTr("Automático")], [8, "8"], [10, "10"], [12, "12"], [14, "14"], [18, "18"]]
                    }
                    Heading { text: qsTr("Texto de ayuda (opcional)") }
                    Box { id: helpBox; objectName: "campo-ayuda"; placeholderText: qsTr("Qué hay que poner aquí") }
                    Choice { objectName: "campo-borde"; key: "border"; text: qsTr("Con borde") }
                    Choice { objectName: "campo-fijo"; key: "read_only"; visible: panel.now.kind !== "signature"; text: qsTr("No se puede cambiar al rellenar") }
                }
            }
        }
        Column {
            id: footer
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Label {
                width: parent.width
                visible: panel.trouble !== ""
                leftPadding: 8; rightPadding: 8; topPadding: 4
                wrapMode: Text.WordWrap
                text: panel.trouble; font.pixelSize: 14; color: panel.app.inkColor
            }
            Row {
                anchors.right: parent.right
                Button {
                    objectName: "campo-dejar"
                    height: 48; flat: true; focusPolicy: Qt.NoFocus
                    text: qsTr("Cancelar"); font.pixelSize: 16; font.capitalization: Font.MixedCase
                    onClicked: panel.close()
                }
                Button {
                    id: done
                    objectName: "campo-hecho"
                    height: 48; flat: true; focusPolicy: Qt.NoFocus
                    text: qsTr("Listo"); font.pixelSize: 16; font.capitalization: Font.MixedCase
                    Material.foreground: panel.app.accentColor
                    onClicked: panel.finish()
                }
            }
        }
    }
}
