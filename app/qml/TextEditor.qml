import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Writing in a paragraph of the page (or in a text put with Papiro), with its
// own letter. At the top, clear of the keyboard, with the page under it. The
// buttons change what is selected or, if nothing is, the whole paragraph.
// It closes once the page has the change: if it cannot be made, it says why
// and what was written is still here.
Popup {
    id: editor
    required property var app
    objectName: "textEditor"
    property var what: null        // what app/editar.py said of it
    property var lines: ({})       // what was changed of its lines: align, spacing, mark, indent
    property var base: ({ bold: false, italic: false, color: "#000000", size: 12, paper: "#ffffff" })
    property var now: ({ bold: false, italic: false, underline: false, strike: false, raised: "level",
                         color: "#000000", size: 12 })  // how the letters are at the caret
    property string tray: ""       // what is under the buttons: "color", "lines", "list"
    property string complaint: ""
    property bool aside: false     // hidden while its paragraph is moved
    readonly property var families: ({ serif: "serif", mono: "monospace" })  // the phone's own
    readonly property bool own: what !== null && what.own
    readonly property string align: lines.align || (what ? what.align : "left")
    readonly property string marker: lines.mark !== undefined ? lines.mark : what ? what.marker : ""
    readonly property bool picked: area.selectionEnd > area.selectionStart

    function ask(paragraph) {
        if (!paragraph) return
        what = paragraph
        lines = ({})
        tray = ""
        complaint = ""
        aside = false
        base = app.edits.base()
        app.edits.write(area.textDocument)
        open()
        area.cursorPosition = area.length
        look()
    }
    function look() {
        var letters = what ? app.edits.look(area.selectionStart, area.selectionEnd) : {}
        if (letters.size) now = letters
    }
    function give(name, value) {
        app.edits.give(name, value, area.selectionStart, area.selectionEnd)
        if (own) base = app.edits.base()
        look()
        draftTimer.restart()
    }
    function set(name, value) {
        var copy = Object.assign({}, lines)
        copy[name] = value
        lines = copy
        draftTimer.restart()
    }
    // What is written goes to the page. The editor closes when it is there.
    function finish() {
        if (app.changingText) return
        complaint = ""
        if (!app.edits.keep(lines)) close()
    }
    function cancel() { app.edits.forget(); close() }
    function move() {
        aside = true
        close()
        app.startMoving(what)
    }
    function comeBack() { aside = false; open() }

    modal: true
    dim: false
    closePolicy: Popup.NoAutoClose
    x: (app.width - width) / 2
    y: app.statusBar + 6
    width: Math.min(app.width - 12, 640)
    padding: 6
    background: Rectangle {
        color: editor.app.barColor; radius: 14
        border.width: 1; border.color: editor.app.night ? "#3a3d44" : "#d8d4cc"
    }
    onOpened: {
        area.forceActiveFocus()
        Qt.inputMethod.show()
        app.showUnder(what, y + height)
        places.restart()
    }
    onHeightChanged: if (opened) places.restart()  // its lower buttons are elsewhere now
    onClosed: {
        Qt.inputMethod.hide()
        draftTimer.stop()
        app.showAsBefore()
        if (!aside) what = null
    }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            for (var i = 0; i < buttons.children.length; i++)
                editor.app.report(buttons.children[i].objectName, buttons.children[i])
            for (i = 0; i < footer.children.length; i++)
                editor.app.report(footer.children[i].objectName, footer.children[i])
        }
    }
    Timer {  // kept apart: if the app is closed by force, what was written comes back
        id: draftTimer
        interval: 2000
        onTriggered: if (editor.opened) editor.app.edits.draft(editor.lines)
    }

    // A button of the bar: letters or an icon, all the same size for the finger.
    component Tool: ToolButton {
        id: tool
        property string path
        property string name          // for who does not see it
        property bool on: false
        width: buttons.cell; height: 44
        focusPolicy: Qt.NoFocus
        opacity: enabled ? 1 : 0.35
        font.pixelSize: 18; font.capitalization: Font.MixedCase
        Accessible.name: name
        Rectangle {
            visible: tool.on
            anchors.centerIn: parent
            width: Math.min(parent.width - 4, 40); height: 36; radius: 8
            color: editor.app.accentColor; opacity: 0.25
        }
        LineIcon {
            visible: tool.path !== ""
            anchors.centerIn: parent
            path: tool.path || "M0 0"; colour: editor.app.inkColor
        }
    }
    component Choice: ToolButton {
        id: choice
        property bool on: false
        height: 44
        focusPolicy: Qt.NoFocus
        font.pixelSize: 15; font.capitalization: Font.MixedCase
        Rectangle {
            visible: choice.on
            anchors { fill: parent; margins: 4 }
            radius: 8; color: editor.app.accentColor; opacity: 0.25
        }
    }
    readonly property var sides: ({
        left: "M4 6h16 M4 10h10 M4 14h16 M4 18h10", centred: "M4 6h16 M7 10h10 M4 14h16 M7 18h10",
        right: "M4 6h16 M10 10h10 M4 14h16 M10 18h10", justified: "M4 6h16 M4 10h16 M4 14h16 M4 18h16"
    })

    contentItem: Column {
        spacing: 4
        Label {
            width: parent.width
            visible: text !== ""
            padding: 6
            wrapMode: Text.WordWrap
            font.pixelSize: 14
            color: editor.app.night ? "#ffb4a9" : "#b3261e"
            text: editor.complaint !== "" ? editor.complaint : editor.app.reader.signed
                  ? qsTr("Este PDF está firmado: si cambias su texto, la firma dejará de valer.") : ""
        }
        Rectangle {
            width: parent.width
            height: Math.max(64, Math.min(area.implicitHeight, Math.max(64, Math.min(260, editor.app.height * 0.24))))
            radius: 8
            color: editor.base.paper
            border.width: 1; border.color: "#33000000"
            Label {
                id: point
                visible: editor.marker !== ""
                x: 10; y: area.topPadding
                text: editor.marker
                font.pixelSize: 18
                color: editor.base.color
            }
            ScrollView {
                anchors { fill: parent; leftMargin: point.visible ? point.width + 8 : 0 }
                TextArea {
                    id: area
                    objectName: "texto-parrafo"
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    background: null
                    leftPadding: 10; rightPadding: 10; topPadding: 10; bottomPadding: 10
                    enabled: !editor.app.changingText
                    color: editor.base.color
                    font.pixelSize: 18
                    font.bold: editor.base.bold
                    font.italic: editor.base.italic
                    font.family: editor.families[editor.base.family] || Qt.application.font.family
                    horizontalAlignment: editor.align === "centred" ? TextEdit.AlignHCenter
                                       : editor.align === "right" ? TextEdit.AlignRight : TextEdit.AlignLeft
                    onCursorPositionChanged: editor.look()
                    onSelectedTextChanged: editor.look()
                    onTextChanged: if (editor.opened) draftTimer.restart()
                }
            }
        }
        Grid {
            id: buttons
            readonly property int count: editor.own ? 9 : 15
            columns: width > 560 ? count : editor.own ? 5 : 8
            readonly property real cell: width / columns
            width: parent.width
            enabled: !editor.app.changingText
            Tool {
                objectName: "letra-negrita"; name: qsTr("Negrita")
                text: "A"; font.bold: true
                on: editor.now.bold
                onClicked: editor.give("bold", !editor.now.bold)
            }
            Tool {
                objectName: "letra-cursiva"; name: qsTr("Cursiva")
                text: "A"; font.italic: true; font.family: "serif"
                on: editor.now.italic
                onClicked: editor.give("italic", !editor.now.italic)
            }
            Tool {
                objectName: "letra-subrayada"; name: qsTr("Subrayar")
                visible: !editor.own
                text: "A"; font.underline: true
                on: editor.now.underline
                onClicked: editor.give("underline", !editor.now.underline)
            }
            Tool {
                objectName: "letra-tachada"; name: qsTr("Tachar")
                visible: !editor.own
                text: "A"; font.strikeout: true
                on: editor.now.strike
                onClicked: editor.give("strike", !editor.now.strike)
            }
            Tool {  // of a text of one's own: the three every reader has; of the document's: the phone's
                objectName: "letra-tipo"; name: qsTr("Tipo de letra")
                text: "Aa"
                font.family: editor.now.font || editor.families[editor.base.family] || Qt.application.font.family
                on: editor.tray === "family"
                onClicked: editor.tray = on ? "" : "family"
            }
            Tool {
                objectName: "letra-menor"; name: qsTr("Letra más pequeña")
                path: "M6 12h12"
                onClicked: editor.give("size", editor.app.edits.nextSize(-1, area.selectionStart, area.selectionEnd))
            }
            Label {
                width: buttons.cell; height: 44
                horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                text: Number(editor.now.size).toLocaleString(Qt.locale(), "f", editor.now.size % 1 ? 1 : 0)
                font.pixelSize: 16
                color: editor.app.inkColor
            }
            Tool {
                objectName: "letra-mayor"; name: qsTr("Letra más grande")
                path: "M6 12h12 M12 6v12"
                onClicked: editor.give("size", editor.app.edits.nextSize(1, area.selectionStart, area.selectionEnd))
            }
            Tool {
                objectName: "letra-color"; name: qsTr("Color")
                on: editor.tray === "color"
                onClicked: editor.tray = on ? "" : "color"
                Rectangle {
                    anchors.centerIn: parent
                    width: 24; height: 24; radius: 12
                    color: editor.now.color
                    border.width: 1; border.color: editor.app.mutedColor
                }
            }
            Tool {
                objectName: "lineas"; name: qsTr("Alinear y separar líneas")
                visible: !editor.own
                path: editor.sides[editor.align] || editor.sides.left
                on: editor.tray === "lines"
                onClicked: editor.tray = on ? "" : "lines"
            }
            Tool {
                objectName: "lista"; name: qsTr("Lista")
                visible: !editor.own
                path: "M4.5 6.5h1 M9 6.5h11 M4.5 12h1 M9 12h11 M4.5 17.5h1 M9 17.5h11"
                on: editor.tray === "list"
                onClicked: editor.tray = on ? "" : "list"
            }
            Tool {  // only for what is selected: a whole paragraph is never up there
                objectName: "letra-arriba"; name: qsTr("Superíndice")
                visible: !editor.own
                text: "x²"
                enabled: editor.picked
                on: editor.now.raised === "super"
                onClicked: editor.give("raised", on ? "level" : "super")
            }
            Tool {
                objectName: "letra-abajo"; name: qsTr("Subíndice")
                visible: !editor.own
                text: "x₂"
                enabled: editor.picked
                on: editor.now.raised === "sub"
                onClicked: editor.give("raised", on ? "level" : "sub")
            }
            Tool {
                objectName: "texto-deshacer"; name: qsTr("Deshacer")
                path: editor.app.icons.undo
                enabled: area.canUndo
                onClicked: { area.undo(); editor.look() }
            }
            Tool {
                objectName: "texto-quitar"; name: qsTr("Quitar")
                path: editor.app.icons.trash
                enabled: editor.what !== null && !editor.what.new
                onClicked: { editor.complaint = ""; editor.app.edits.remove() }
            }
        }
        // What the button just touched offers.
        Column {
            visible: editor.tray === "family" && !editor.own
            width: parent.width
            ListView {
                id: fonts
                objectName: "tipos"
                width: parent.width; height: 44
                orientation: ListView.Horizontal
                clip: true
                model: parent.visible ? [""].concat(editor.app.edits.fonts()) : []
                delegate: Choice {
                    required property string modelData
                    required property int index
                    objectName: "tipo-letra-" + index
                    width: Math.max(72, implicitContentWidth + 24)
                    text: modelData === "" ? qsTr("La que tenía") : modelData
                    font.family: modelData || Qt.application.font.family
                    on: editor.now.font === modelData
                    onClicked: editor.give("font", modelData)
                }
            }
            Row {
                Label {
                    width: buttons.width / 3; height: 44
                    leftPadding: 8
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("Entre letras"); font.pixelSize: 14
                    color: editor.app.inkColor
                }
                Repeater {
                    model: [-0.025, 0, 0.03, 0.06, 0.1]
                    delegate: Choice {
                        required property real modelData
                        required property int index
                        objectName: "letras-" + index
                        width: buttons.width * 2 / 15
                        text: "abc"
                        leftPadding: 2; rightPadding: 2
                        font.letterSpacing: modelData * 25  // more than it is, to be told apart
                        on: Math.abs((editor.now.apart || 0) - modelData) < 0.01
                        onClicked: editor.give("apart", modelData)
                        Accessible.name: [qsTr("Juntas"), qsTr("Normal"), qsTr("Un poco separadas"), qsTr("Separadas"), qsTr("Muy separadas")][index]
                    }
                }
            }
        }
        Row {
            visible: editor.tray === "family" && editor.own
            Repeater {
                model: ["sans", "serif", "mono"]
                delegate: Choice {
                    required property string modelData
                    objectName: "tipo-" + modelData
                    width: buttons.width / 3
                    text: ({ sans: qsTr("Normal"), serif: qsTr("Con remates"), mono: qsTr("De máquina") })[modelData]
                    font.family: editor.families[modelData] || Qt.application.font.family
                    on: editor.base.family === modelData
                    onClicked: editor.give("family", modelData)
                }
            }
        }
        Row {
            id: inks
            visible: editor.tray === "color"
            Repeater {
                model: visible ? editor.app.edits.inks : []
                delegate: ToolButton {
                    required property string modelData
                    required property int index
                    objectName: "tinta-" + index
                    Accessible.name: editor.app.colourName(modelData)
                    width: inks.parent.width / 8; height: 44
                    focusPolicy: Qt.NoFocus
                    Rectangle {
                        anchors.centerIn: parent
                        width: 28; height: 28; radius: 14
                        color: modelData
                        border.width: editor.now.color === modelData ? 3 : 1
                        border.color: editor.now.color === modelData ? editor.app.accentColor : "#66808080"
                    }
                    onClicked: editor.give("color", modelData)
                }
            }
        }
        Column {
            visible: editor.tray === "lines"
            width: parent.width
            Row {
                Repeater {
                    model: ["left", "centred", "right", "justified"]
                    delegate: Tool {
                        required property string modelData
                        objectName: "lado-" + modelData
                        name: ({ left: qsTr("A la izquierda"), centred: qsTr("Centrado"), right: qsTr("A la derecha"),
                                 justified: qsTr("Justificado") })[modelData]
                        width: buttons.width / 6
                        path: editor.sides[modelData]
                        on: editor.align === modelData
                        onClicked: editor.set("align", modelData)
                    }
                }
                Tool {
                    objectName: "sangria-menos"; name: qsTr("Menos sangría")
                    width: buttons.width / 6
                    path: "M4 5h16 M11 10h9 M11 14h9 M4 19h16 M7 9l-3 3l3 3"
                    enabled: editor.align === "left" || editor.align === "justified"
                    onClicked: editor.set("indent", (editor.lines.indent || 0) - 14)
                }
                Tool {
                    objectName: "sangria-mas"; name: qsTr("Más sangría")
                    width: buttons.width / 6
                    path: "M4 5h16 M11 10h9 M11 14h9 M4 19h16 M4 9l3 3l-3 3"
                    enabled: editor.align === "left" || editor.align === "justified"
                    onClicked: editor.set("indent", (editor.lines.indent || 0) + 14)
                }
            }
            Row {
                Label {
                    width: buttons.width / 3; height: 44
                    leftPadding: 8
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("Entre líneas"); font.pixelSize: 14
                    color: editor.app.inkColor
                }
                Repeater {
                    model: [1, 1.15, 1.5, 2]
                    delegate: Choice {
                        required property real modelData
                        objectName: "separar-" + modelData
                        width: buttons.width / 6
                        text: Number(modelData).toLocaleString(Qt.locale(), "f", modelData === 1.15 ? 2 : modelData % 1 ? 1 : 0)
                        on: Math.abs((editor.lines.spacing || (editor.what ? editor.what.spacing : 1)) - modelData) < 0.04
                        onClicked: editor.set("spacing", modelData)
                    }
                }
            }
            SwitchDelegate {
                id: flowSwitch
                objectName: "mover-debajo"
                width: parent.width; height: 44
                focusPolicy: Qt.NoFocus
                text: qsTr("Mover lo de debajo"); font.pixelSize: 14
                checked: editor.app.edits !== null && editor.app.edits.flow
                onToggled: editor.app.edits.flow = checked
            }
        }
        Row {
            visible: editor.tray === "list"
            Repeater {
                model: ["", "•", "–", editor.what && editor.what.number !== "" ? editor.what.number : "1.", "a)"]
                delegate: Choice {
                    required property string modelData
                    required property int index
                    objectName: "punto-" + index
                    width: buttons.width * (index === 0 ? 0.4 : 0.15)
                    text: modelData === "" ? qsTr("Sin lista") : modelData
                    font.pixelSize: modelData === "" ? 14 : 17
                    on: editor.marker === modelData
                    onClicked: editor.set("mark", modelData)
                }
            }
        }
        Row {
            id: footer
            width: parent.width
            Button {
                objectName: "texto-mover"
                width: parent.width / 3
                flat: true; focusPolicy: Qt.NoFocus
                font.capitalization: Font.MixedCase
                text: qsTr("Mover")
                enabled: !editor.app.changingText && editor.what !== null && !editor.what.new
                onClicked: editor.move()
            }
            Button {
                objectName: "texto-cancelar"
                width: parent.width / 3
                flat: true; focusPolicy: Qt.NoFocus
                font.capitalization: Font.MixedCase
                text: qsTr("Cancelar")
                enabled: !editor.app.changingText
                onClicked: editor.cancel()
            }
            Item {
                objectName: "texto-listo"
                width: parent.width / 3; height: doneButton.height
                Button {
                    id: doneButton
                    anchors.fill: parent
                    flat: true; focusPolicy: Qt.NoFocus
                    font.capitalization: Font.MixedCase; font.bold: true
                    Material.foreground: Material.accent
                    text: editor.app.changingText ? "" : qsTr("Listo")
                    onClicked: editor.finish()
                }
                BusyIndicator { anchors.centerIn: parent; height: 36; running: editor.app.changingText; visible: running }
            }
        }
    }
}
