import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Sellos e iniciales: what to put on the page. The quick marks and the date,
// «Recibido» with its number, one's initials, and the stamps of one's own:
// with words («Pagado») or made of a photo of a seal or of a logo.
Popup {
    id: menu
    objectName: "stampMenu"
    required property var app
    readonly property var stamps: app.reader.stamps
    parent: Overlay.overlay
    modal: true
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 8
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: menu.app.barColor; radius: 16 }
    property bool initials: false
    property bool reading: false   // the picture of a new one
    onAboutToShow: initials = app.reader.forms.picture("iniciales") !== ""
    onOpened: places.restart()
    function choose(kind) { close(); app.startPlacing(kind) }
    Timer {
        id: places
        interval: 300
        onTriggered: {
            for (var i = 0; i < stampRow.count; i++) menu.app.report("sello-" + stampRow.itemAt(i).modelData, stampRow.itemAt(i));
            [today, initialsRow, receivedRow, newStamp].forEach((one) => menu.app.report(one.objectName, one))
        }
    }
    Connections {
        target: menu.stamps
        function onAdded(done) {
            menu.reading = false
            if (!done) menu.app.tell(qsTr("De esa imagen no se ha podido sacar un sello"))
        }
    }
    component Entry: ItemDelegate {
        width: parent ? parent.width : 0
        height: 52
        font.pixelSize: 16
    }
    component Side: ToolButton {
        id: side
        property string path
        width: 52; height: 52
        contentItem: Item { LineIcon { anchors.centerIn: parent; scale: 0.9; path: side.path; colour: menu.app.mutedColor } }
    }
    contentItem: Flickable {
        objectName: "sellos-lista"
        implicitHeight: all.height
        contentHeight: all.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollIndicator.vertical: ScrollIndicator { }
        Column {
            id: all
            width: parent.width
            Label {
                width: parent.width
                padding: 12
                text: qsTr("Sellos e iniciales")
                font.pixelSize: 18; font.bold: true
                color: menu.app.inkColor
            }
            Row {
                width: parent.width
                Repeater {
                    id: stampRow
                    model: ["check", "cross", "dot"]
                    delegate: ItemDelegate {
                        required property string modelData
                        objectName: "sello-" + modelData
                        width: all.width / 3
                        height: 60
                        contentItem: Item {
                            MarkIcon { anchors.centerIn: parent; width: 28; height: 28; kind: modelData; colour: menu.app.inkColor }
                        }
                        onClicked: menu.choose(modelData)
                        Accessible.name: ({ check: qsTr("Marca de visto"), cross: qsTr("Aspa"), dot: qsTr("Punto") })[modelData]
                    }
                }
            }
            Entry {
                id: today
                objectName: "sello-today"
                text: qsTr("Fecha de hoy: %1").arg(menu.app.reader.forms.today)
                onClicked: menu.choose("today")
            }
            Item {
                width: parent.width; height: 52
                Entry {
                    id: receivedRow
                    objectName: "sello-recibido"
                    rightPadding: 60
                    text: menu.stamps.received.numbered ? qsTr("Recibido, entrada %1").arg(menu.stamps.received.shown) : qsTr("Recibido, con la fecha")
                    onClicked: menu.choose("recibido")
                }
                Side {
                    objectName: "sello-recibido-ajustes"
                    anchors.right: parent.right
                    path: menu.app.icons.sliders
                    onClicked: received.begin()
                    Accessible.name: qsTr("Cambiar cómo es «Recibido»")
                }
            }
            Item {
                width: parent.width; height: 52
                Entry {
                    id: initialsRow
                    objectName: "sello-iniciales"
                    rightPadding: 60
                    text: qsTr("Mis iniciales")
                    onClicked: menu.choose("iniciales")
                }
                Side {
                    objectName: "sello-otras-iniciales"
                    visible: menu.initials
                    anchors.right: parent.right
                    path: menu.app.icons.pen
                    onClicked: { menu.close(); menu.app.drawSignature("iniciales") }
                    Accessible.name: qsTr("Dibujar otras iniciales")
                }
            }
            Repeater {
                model: menu.stamps.own
                delegate: Item {
                    id: own
                    required property var modelData
                    required property int index
                    width: all.width; height: 60
                    ItemDelegate {
                        objectName: "sello-propio-" + own.index
                        anchors.fill: parent
                        contentItem: Item {
                            // (On white, as it will be seen.)
                            Rectangle {
                                x: -4; anchors.verticalCenter: parent.verticalCenter
                                width: look.paintedWidth + 12; height: 48; radius: 6
                                color: "white"
                                Image {
                                    id: look
                                    anchors { left: parent.left; leftMargin: 6; verticalCenter: parent.verticalCenter }
                                    width: Math.min(all.width - 120, 220); height: 40
                                    horizontalAlignment: Image.AlignLeft
                                    fillMode: Image.PreserveAspectFit
                                    cache: false; asynchronous: true; mipmap: false
                                    sourceSize.height: 160
                                    source: menu.stamps.picture(own.modelData.kind, "")
                                }
                            }
                        }
                        onClicked: menu.choose(own.modelData.kind)
                        Accessible.name: own.modelData.name
                    }
                    Side {
                        objectName: "sello-quitar-" + own.index
                        anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                        path: menu.app.icons.trash
                        onClicked: menu.stamps.remove(own.modelData.kind)
                        Accessible.name: qsTr("Quitar «%1»").arg(own.modelData.name)
                    }
                }
            }
            Entry {
                id: newStamp
                objectName: "sello-nuevo"
                text: menu.reading ? qsTr("Preparando el sello…") : qsTr("Nuevo sello con palabras")
                enabled: !menu.reading
                Material.foreground: menu.app.accentColor
                onClicked: words.begin()
            }
            Entry {
                objectName: "sello-foto"
                enabled: !menu.reading
                text: qsTr("Nuevo sello con una foto")
                Material.foreground: menu.app.accentColor
                onClicked: photo.open()
            }
        }
    }
    FileDialog {
        id: photo
        title: qsTr("Elegir una imagen")
        nameFilters: [qsTr("Imágenes (*.jpg *.jpeg *.png *.webp *.heic *.heif *.gif *.bmp)")]
        onAccepted: { menu.reading = true; menu.stamps.addPicture(selectedFile.toString(), qsTr("Sello")) }
    }
    component Ask: AskDialog {
        parent: Overlay.overlay
        modal: true
        x: (menu.app.width - width) / 2
        y: Math.max(menu.app.statusBar + 8, (menu.app.height - height) * 0.15)  // clear of the keyboard
        width: Math.min(menu.app.width - 32, 440)
        height: Math.min(implicitHeight, menu.app.height - y - 8)
        background: Rectangle { color: menu.app.barColor; radius: 16 }
        onClosed: Qt.inputMethod.hide()
    }
    component Choice: SwitchDelegate {
        width: parent ? parent.width : 0
        height: 48
        leftPadding: 0; rightPadding: 0
        font.pixelSize: 16
    }
    component End: Button { flat: true; focusPolicy: Qt.NoFocus; font.capitalization: Font.MixedCase; font.pixelSize: 16 }

    readonly property alias words: words
    Ask {
        id: words
        objectName: "selloPalabras"
        title: qsTr("Sello con palabras")
        property string colour: "rojo"
        property bool dated: false
        function begin() { said.text = ""; open(); said.forceActiveFocus() }
        Flickable {
            width: parent.width
            implicitHeight: wordsBody.height + 10; contentHeight: wordsBody.height + 10
            height: parent.height
            clip: true; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: wordsBody
                y: 10  // (the field's own name, over its edge)
                width: parent.width
                spacing: 8
                TextField {
                    id: said
                    objectName: "sello-texto"
                    width: parent.width
                    maximumLength: 60
                    font.pixelSize: 18
                    placeholderText: qsTr("Lo que dice")
                }
                Flow {
                    width: parent.width
                    spacing: 6
                    Repeater {
                        model: [qsTr("PAGADO"), qsTr("COPIA"), qsTr("APROBADO"), qsTr("REVISADO"), qsTr("URGENTE")]
                        Button {
                            required property string modelData
                            required property int index
                            objectName: "sello-hecho-" + index
                            height: 44; flat: true; focusPolicy: Qt.NoFocus
                            leftPadding: 10; rightPadding: 10
                            font.pixelSize: 14
                            text: modelData
                            onClicked: said.text = modelData
                        }
                    }
                }
                Row {
                    spacing: 4
                    Repeater {
                        model: [["rojo", "#bf1a1a", qsTr("Rojo")], ["azul", "#1a33a6", qsTr("Azul")], ["verde", "#0d7333", qsTr("Verde")], ["negro", "#1a1a1a", qsTr("Negro")]]
                        ToolButton {
                            required property var modelData
                            objectName: "sello-color-" + modelData[0]
                            width: 52; height: 52
                            focusPolicy: Qt.NoFocus
                            contentItem: Item {
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 30; height: 30; radius: 15
                                    color: modelData[1]
                                    border { width: words.colour === modelData[0] ? 4 : 1; color: words.colour === modelData[0] ? menu.app.accentColor : menu.app.mutedColor }
                                }
                            }
                            onClicked: words.colour = modelData[0]
                            Accessible.name: modelData[2]
                        }
                    }
                }
                Choice { objectName: "sello-fecha"; text: qsTr("Con la fecha del día"); checked: words.dated; onToggled: words.dated = checked }
            }
        }
        footer: DialogButtonBox {
            End { text: qsTr("Cancelar"); DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            End { objectName: "sello-guardar"; text: qsTr("Guardar"); enabled: said.text.trim() !== ""; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
        }
        onAccepted: menu.stamps.addWords(said.text, colour, dated)
    }
    readonly property alias receivedDialog: received
    Ask {
        id: received
        objectName: "selloRecibido"
        title: qsTr("Sello «Recibido»")
        property var how: ({})
        function begin() {
            how = menu.stamps.received
            heading.text = how.heading; next.text = how.next
            timed.checked = how.time; numbered.checked = how.numbered; yearly.checked = how.yearly
            open()
        }
        Flickable {
            objectName: "recibido-cuerpo"
            width: parent.width
            implicitHeight: receivedBody.height + 10; contentHeight: receivedBody.height + 10
            height: parent.height
            clip: true; boundsBehavior: Flickable.StopAtBounds
            Column {
                id: receivedBody
                y: 10  // (the field's own name, over its edge)
                width: parent.width
                spacing: 4
                TextField {
                    id: heading
                    objectName: "recibido-encabezado"
                    width: parent.width
                    maximumLength: 60
                    placeholderText: qsTr("Nombre o empresa, encima")
                }
                Choice { id: timed; text: qsTr("Con la hora") }
                Choice { id: numbered; objectName: "recibido-numerar"; text: qsTr("Con número de entrada") }
                Choice { id: yearly; visible: numbered.checked; text: qsTr("Empezar de 1 cada año") }
                TextField {
                    id: next
                    objectName: "recibido-siguiente"
                    visible: numbered.checked
                    width: parent.width
                    inputMethodHints: Qt.ImhDigitsOnly
                    validator: IntValidator { bottom: 1; top: 9999999 }
                    placeholderText: qsTr("El siguiente número")
                }
            }
        }
        footer: DialogButtonBox {
            End { text: qsTr("Cancelar"); DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            End { objectName: "recibido-guardar"; text: qsTr("Guardar"); enabled: !numbered.checked || next.acceptableInput; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole }
        }
        onAccepted: menu.stamps.setReceived({ heading: heading.text, time: timed.checked, numbered: numbered.checked,
                                              yearly: yearly.checked, next: parseInt(next.text) || 1 })
    }
}
