import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Filling in one field of a form: writing in it or choosing from its list.
// Near the top, clear of the keyboard; "Siguiente" goes on to the next one
// without closing. What is written stays also when it is closed with Back or
// touching outside; only "Cancelar" leaves it as it was.
Dialog {
    id: editor
    required property var app
    objectName: "fieldEditor"
    property var field: null
    property bool cancelled: false
    readonly property bool list: field !== null && field.choices.length > 0
    function ask(what) {
        field = what
        cancelled = false
        area.text = what.multiline ? what.value : ""
        line.text = what.multiline ? "" : what.value
        if (!opened) open()
        else ready()
    }
    function text() { return field.multiline ? area.text : line.text }
    function keep() {
        if (!field || (list && !field.editable)) return
        if (text() !== field.value) app.reader.forms.fill(field.page, field.index, text())
    }
    function ready() {
        var box = field.multiline ? area : line
        if (!list || field.editable) {
            box.forceActiveFocus()
            box.cursorPosition = box.length
            Qt.inputMethod.show()
        } else {
            Qt.inputMethod.hide()
        }
        app.reader.log("Campo: " + field.title)
        places.restart()
    }
    function step() {
        keep()
        var next = app.reader.forms.beside(field.page, field.index, 1)
        if (next === null) { field = null; close(); return }
        app.showField(next)
        ask(next)
    }
    modal: true
    dim: false
    x: (app.width - width) / 2
    // At the top; if the field is right there, just under it, to see both.
    y: {
        var top = app.statusBar + 8, place = app.fieldPlace
        if (place === null || place.y > top + height || place.y + place.height < top) return top
        var under = place.y + place.height + 12
        return under + height < app.height * 0.62 ? under : top
    }
    width: Math.min(app.width - 24, 480)
    title: field ? field.title : ""
    background: Rectangle {
        color: editor.app.barColor; radius: 16
        border.width: 1; border.color: editor.app.night ? "#3a3d44" : "#d8d4cc"
    }
    onOpened: ready()
    onAboutToHide: {
        if (!cancelled && field) keep()
        Qt.inputMethod.hide()
    }
    onClosed: field = null
    Timer {
        id: places
        interval: 400
        onTriggered: {
            editor.app.report("campo-listo", doneButton)
            editor.app.report("campo-siguiente", nextButton)
        }
    }
    Column {
        width: parent.width
        spacing: 8
        TextField {
            id: line
            objectName: "campo-texto"
            width: parent.width
            visible: editor.field !== null && !editor.field.multiline && (!editor.list || editor.field.editable)
            font.pixelSize: 18
            maximumLength: editor.field && editor.field.longest > 0 ? editor.field.longest : 32767
            echoMode: editor.field && editor.field.secret ? TextInput.Password : TextInput.Normal
            onAccepted: editor.step()
        }
        // One's own datum for this field: a touch writes it.
        Button {
            objectName: "campo-mio"
            visible: editor.field !== null && !editor.field.multiline && line.visible && editor.field.mine !== ""
                     && line.text !== editor.field.mine
            width: Math.min(implicitWidth, parent.width)
            flat: true; focusPolicy: Qt.NoFocus
            font.capitalization: Font.MixedCase; font.pixelSize: 16
            Material.foreground: editor.app.accentColor
            text: editor.field ? editor.field.mine : ""
            onClicked: { line.text = editor.field.mine; line.cursorPosition = line.length }
        }
        ScrollView {
            width: parent.width
            height: Math.min(180, Math.max(96, area.implicitHeight))
            visible: editor.field !== null && editor.field.multiline
            TextArea {
                id: area
                objectName: "campo-parrafo"
                wrapMode: TextEdit.Wrap
                font.pixelSize: 17
            }
        }
        ListView {
            id: options
            width: parent.width
            height: Math.min(contentHeight, editor.app.height * 0.4)
            visible: editor.list
            clip: true
            model: editor.list ? editor.field.choices : []
            delegate: ItemDelegate {
                required property string modelData
                required property int index
                objectName: "opcion-" + index
                width: options.width
                height: 52
                text: modelData
                font.pixelSize: 16
                highlighted: editor.field !== null && modelData === editor.field.value
                onClicked: {
                    editor.cancelled = true   // chosen: nothing else to keep
                    editor.app.reader.forms.fill(editor.field.page, editor.field.index, modelData)
                    editor.close()
                }
            }
        }
    }
    footer: DialogButtonBox {
        Button {
            objectName: "campo-cancelar"
            text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
            onClicked: { editor.cancelled = true; editor.close() }
        }
        Button {
            id: nextButton
            objectName: "campo-siguiente"
            text: qsTr("Siguiente"); flat: true; focusPolicy: Qt.NoFocus
            onClicked: editor.step()
        }
        Button {
            id: doneButton
            objectName: "campo-listo"
            text: qsTr("Listo"); flat: true; focusPolicy: Qt.NoFocus
            onClicked: editor.close()
        }
    }
}
