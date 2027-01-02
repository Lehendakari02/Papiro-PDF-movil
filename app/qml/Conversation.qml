import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// What is said about something of the page. A mark or a drawing of one's own:
// its comment, to write or change. What somebody else wrote: it and the
// answers, each with its name and its date; a touch on one corrects it.
Dialog {
    id: panel
    required property var app
    objectName: "conversation"
    property var about: null       // see Comments.read
    property int editing: -1       // the message being corrected; -1: a new answer
    property bool thrownAway: false
    signal done
    readonly property var comments: app.reader.comments
    readonly property bool talk: about !== null && !about.own
    function ask(page, name) {
        about = comments.read(page, name)
        if (!about) return
        editing = -1
        said.text = about.text
        open()
        app.reader.log("Comentario abierto: " + about.messages.length + " mensajes")
    }
    function correct(message) {
        editing = editing === message.index ? -1 : message.index
        said.text = editing < 0 ? "" : message.text
        said.forceActiveFocus()
        said.cursorPosition = said.length
        reportTalk.restart()
    }
    // What was written stays, unless it was thrown away on purpose.
    function keep() {
        if (talk && said.text.trim() === "") return
        if (talk && who.text !== comments.author) comments.author = who.text
        if (!comments.write(about.page, about.name, editing, said.text)) return
        app.tell(!talk ? (said.text.trim() === "" ? qsTr("Comentario borrado") : qsTr("Comentario guardado"))
                : editing < 0 ? qsTr("Respuesta puesta") : qsTr("Corregido"), true)
    }
    modal: true
    x: (app.width - width) / 2
    y: app.statusBar + (app.width > app.height ? 8 : 56)
    width: Math.min(app.width - 32, 440)
    title: about && about.note ? qsTr("Nota") : qsTr("Comentario")
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    onAboutToShow: thrownAway = false
    onOpened: {
        // A conversation is read first: the keyboard comes when it is asked for.
        if (!talk) {
            Qt.callLater(function () { said.forceActiveFocus(); said.cursorPosition = said.length })
            Qt.inputMethod.show()
        }
        reportTalk.restart()
    }
    onClosed: {
        Qt.inputMethod.hide()
        draftTimer.stop()
        if (!thrownAway) keep()
        comments.forget()
        done()
    }
    Timer {
        id: draftTimer
        interval: 2000
        onTriggered: panel.comments.draft(panel.about.page, panel.about.name, panel.editing, said.text)
    }
    Timer {
        id: reportTalk
        interval: 400
        onTriggered: {
            panel.app.report("comentario-texto", said)
            panel.app.report("comentario-guardar", keepButton)
            for (var i = 0; i < messages.count; i++) panel.app.report("mensaje-" + i, messages.itemAt(i))
        }
    }
    contentItem: ScrollView {
        id: scroll
        contentWidth: availableWidth
        // What is being written, in sight.
        function reveal(field) {
            if (!field.activeFocus) return
            var line = field.cursorRectangle, top = field.y + line.y - 20, low = field.y + line.y + line.height + 20
            if (top < contentItem.contentY) contentItem.contentY = Math.max(0, top)
            else if (low > contentItem.contentY + height) contentItem.contentY = Math.max(0, Math.min(low, all.height) - height)
        }
        onHeightChanged: { reveal(said); reveal(who) }
        // Clear of the keyboard, however low the phone is.
        implicitHeight: Math.min(all.implicitHeight, panel.app.height * (panel.app.width > panel.app.height ? 0.42 : 0.5))
        Column {
            id: all
            width: scroll.availableWidth
            topPadding: 8  // the field's name sits on its border
            spacing: 10
            Repeater {
                id: messages
                model: panel.about ? panel.about.messages : []
                delegate: AbstractButton {
                    id: message
                    required property var modelData
                    required property int index
                    objectName: "mensaje-" + index
                    Accessible.name: panel.app.spoken(contentItem)
                    // The answers, a step in from what they answer.
                    x: modelData.index > 0 ? 16 : 0
                    width: all.width - x
                    padding: 10
                    focusPolicy: Qt.NoFocus
                    background: Rectangle {
                        radius: 12
                        color: Qt.alpha(panel.app.inkColor, 0.06)
                        border.width: panel.editing === message.modelData.index ? 2 : 0
                        border.color: panel.app.accentColor
                    }
                    contentItem: Column {
                        spacing: 2
                        Label {
                            width: parent.width
                            visible: text !== ""
                            text: [message.modelData.author, message.modelData.when].filter((one) => one !== "").join(" · ")
                            elide: Text.ElideRight
                            color: panel.app.mutedColor
                            font.pixelSize: 13
                        }
                        Label {
                            width: parent.width
                            text: message.modelData.text
                            textFormat: Text.PlainText
                            wrapMode: Text.Wrap
                            color: panel.app.inkColor
                            font.pixelSize: 16
                        }
                    }
                    onClicked: panel.correct(modelData)
                }
            }
            TextArea {
                id: said
                objectName: "comentario-texto"
                width: parent.width
                placeholderText: !panel.talk ? qsTr("Escribe el comentario") : panel.editing < 0 ? qsTr("Responder") : qsTr("Corregir")
                wrapMode: TextEdit.Wrap
                font.pixelSize: 17
                onTextChanged: if (panel.opened) draftTimer.restart()
                onActiveFocusChanged: scroll.reveal(said)
                onCursorRectangleChanged: scroll.reveal(said)
            }
            TextField {
                id: who
                objectName: "comentario-nombre"
                visible: panel.talk && panel.editing < 0
                width: parent.width
                text: panel.comments.author
                placeholderText: qsTr("Tu nombre (si quieres que se vea)")
                maximumLength: 80
                font.pixelSize: 15
                onActiveFocusChanged: scroll.reveal(who)
            }
        }
    }
    footer: DialogButtonBox {
        Button {
            objectName: "comentario-borrar"
            visible: panel.talk ? panel.editing >= 0 : panel.about !== null && panel.about.text !== ""
            text: qsTr("Borrar"); flat: true; focusPolicy: Qt.NoFocus
            DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
            onClicked: {
                panel.thrownAway = true
                var a = panel.about, gone = panel.talk ? panel.comments.remove(a.page, a.name, panel.editing)
                                                       : panel.comments.write(a.page, a.name, -1, "")
                panel.close()
                if (gone) panel.app.tell(a.note && panel.editing === 0 ? qsTr("Nota borrada")
                                        : panel.talk ? qsTr("Borrado") : qsTr("Comentario borrado"), true)
            }
        }
        Button {
            objectName: "comentario-cancelar"
            text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
            onPressed: panel.thrownAway = true
            onCanceled: panel.thrownAway = false
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
        }
        Button {
            id: keepButton
            objectName: "comentario-guardar"
            text: qsTr("Guardar"); flat: true; focusPolicy: Qt.NoFocus
            enabled: said.text.trim() !== ""
            DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
        }
    }
}
