import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Tus documentos: the PDF kept in the app, the last one read first. A touch
// opens one; the bin takes it out of the app, asking first.
Popup {
    id: documents
    required property var app       // the main window: its reader, colours and sizes
    signal chooseAnother()
    signal scanPaper()
    signal startBlank(string kind)
    readonly property alias blank: blank
    signal manyAtOnce()
    objectName: "documents"
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: documents.app.night ? "#121316" : "#ecebe6" }
    property var found: []
    property bool greeting: false   // the first time: a welcome instead
    function greet() { greeting = true; open() }
    property var doomed: null       // the one the bin was touched on
    onAboutToShow: { doomed = null; found = app.reader.documents() }
    onOpened: places.restart()
    Timer {
        id: places
        interval: 400
        onTriggered: {
            documents.app.report("cerrar-documentos", closeButton)
            documents.app.report("abrir-otro", anotherButton)
            documents.app.report("escanear", scanButton)
            documents.app.report("nuevo", blankButton)
            documents.app.report("varios", manyButton)
            documents.app.report("ver-ejemplo", sampleButton)
            for (var i = 0; i < Math.min(list.count, 4); i++) {
                var row = list.itemAtIndex(i)
                if (!row) continue
                documents.app.report("documento-" + i, row)
                documents.app.report("quitar-" + i, row.bin)
            }
        }
    }

    Rectangle {
        id: bar
        width: parent.width
        height: 56 + documents.app.statusBar
        visible: !documents.greeting
        color: documents.app.barColor
        ToolButton {
            id: closeButton
            objectName: "cerrar-documentos"
            anchors { left: parent.left; leftMargin: 4 + documents.app.safeLeft; bottom: parent.bottom }
            width: 56; height: 56
            contentItem: Item {
                LineIcon { anchors.centerIn: parent; path: documents.app.icons.back; colour: documents.app.inkColor }
            }
            onClicked: documents.close()
            Accessible.name: qsTr("Volver al documento")
        }
        Label {
            anchors { left: closeButton.right; right: manyButton.left; verticalCenter: closeButton.verticalCenter }
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 13
            elide: Text.ElideRight
            text: qsTr("Tus documentos")
            font.pixelSize: 18
            color: documents.app.inkColor
        }
        Button {
            id: manyButton
            objectName: "varios"
            anchors { right: parent.right; rightMargin: 8 + documents.app.safeRight; verticalCenter: closeButton.verticalCenter }
            height: 52
            flat: true
            focusPolicy: Qt.NoFocus
            font.pixelSize: 16; font.capitalization: Font.MixedCase
            Material.foreground: documents.app.accentColor
            text: qsTr("Varios a la vez")
            onClicked: { documents.close(); documents.manyAtOnce() }
        }
    }
    Everywhere {
        id: everywhere
        app: documents.app
        visible: documents.found.length > 1 && !documents.greeting
        anchors { top: bar.bottom; horizontalCenter: parent.horizontalCenter }
        width: list.width
        height: asking ? parent.height - y : fieldHeight
        onGoing: documents.close()
    }
    onClosed: everywhere.clear()
    // Android's Back: what is being looked for first.
    function goBack() { if (everywhere.asking) everywhere.clear(); else close() }
    ListView {
        id: list
        objectName: "documentList"
        visible: !everywhere.asking
        anchors { top: everywhere.visible ? everywhere.bottom : bar.bottom; bottom: footer.top; horizontalCenter: parent.horizontalCenter }
        width: Math.min(parent.width - documents.app.safeLeft - documents.app.safeRight, 720)
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        topMargin: 8; bottomMargin: 8
        model: documents.found
        onMovementEnded: places.restart()
        // As in the corner of the desktop program: small, and it never asks by itself.
        footer: Item {
            width: list.width; height: 64
            visible: !documents.greeting && list.count > 0
            Button {
                objectName: "apoyar"
                anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                height: 48
                flat: true; focusPolicy: Qt.NoFocus
                font.pixelSize: 14; font.capitalization: Font.MixedCase
                Material.foreground: documents.app.mutedColor
                text: "♡ " + qsTr("Apoyar")
                onClicked: documents.app.reader.openLink("https://ko-fi.com/papiropdf")
                Accessible.name: qsTr("Apoyar el proyecto, en Ko-fi")
            }
        }
        delegate: ItemDelegate {
            id: row
            required property var modelData
            required property int index
            property alias bin: binButton
            objectName: "documento-" + index
            Accessible.name: documents.app.spoken(contentItem)
            width: list.width
            height: 72
            leftPadding: 20; rightPadding: modelData.now ? 20 : 68
            contentItem: Column {
                spacing: 3
                anchors.verticalCenter: parent.verticalCenter
                Label {
                    width: parent.width
                    text: row.modelData.name
                    font.pixelSize: 17
                    font.bold: row.modelData.now
                    elide: Text.ElideMiddle
                    color: row.modelData.now ? documents.app.accentColor : documents.app.inkColor
                }
                Label {
                    width: parent.width
                    text: (row.modelData.now ? qsTr("Abierto ahora") + " · " : "")
                          + (row.modelData.pages > 0
                             ? qsTr("Página %1 de %2").arg(row.modelData.page).arg(row.modelData.pages) + " · " : "")
                          + documents.app.sizeText(row.modelData.size)
                    font.pixelSize: 14
                    elide: Text.ElideRight
                    color: documents.app.mutedColor
                }
            }
            onClicked: {
                var path = modelData.path
                documents.close()
                documents.app.reader.openKept(path)
            }
            ToolButton {
                id: binButton
                objectName: "quitar-" + row.index
                visible: !row.modelData.now
                anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                width: 56; height: 56
                contentItem: Item {
                    LineIcon {
                        anchors.centerIn: parent
                        path: documents.app.icons.trash; colour: documents.app.mutedColor
                    }
                }
                onClicked: { documents.doomed = row.modelData; question.open() }
                Accessible.name: qsTr("Quitar «%1»").arg(row.modelData.name)
            }
        }
        Label {
            visible: list.count === 0 && !documents.greeting
            anchors { left: parent.left; right: parent.right; top: parent.top; margins: 24 }
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            text: qsTr("Aquí sale lo que abras. Elige un PDF, un Word, una foto… con «Abrir», o mándalo desde otra app con «Compartir».")
            font.pixelSize: 16
            color: documents.app.mutedColor
        }
    }
    Column {
        visible: documents.greeting
        anchors.centerIn: list
        width: Math.min(list.width - 48, 420)
        spacing: 16
        Label {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            text: "Papiro PDF"
            font.pixelSize: 30; font.bold: true
            color: documents.app.inkColor
        }
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            text: qsTr("Lee, subraya, rellena y firma tus PDF. Todo se queda en tu móvil.")
            font.pixelSize: 17
            color: documents.app.mutedColor
        }
        Button {
            id: sampleButton
            objectName: "ver-ejemplo"
            anchors.horizontalCenter: parent.horizontalCenter
            height: 52
            flat: true
            font.capitalization: Font.MixedCase; font.pixelSize: 16
            Material.foreground: documents.app.accentColor
            text: qsTr("Ver un documento de ejemplo")
            onClicked: documents.stopGreeting()
        }
    }
    function stopGreeting() { close(); greeting = false }
    // Where the thumb is: another PDF, with Android's own chooser.
    Rectangle {
        id: footer
        visible: !everywhere.asking
        anchors.bottom: parent.bottom
        width: parent.width
        height: 72 + documents.app.gestureBar
        color: documents.app.barColor
        Row {
            id: ways
            y: 8
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 8
            readonly property real room: Math.min(parent.width - 32, 460) - blankButton.width - 2 * spacing
            Way {
                id: blankButton
                objectName: "nuevo"
                strong: false
                width: 56
                contentItem: Item { LineIcon { anchors.centerIn: parent; path: "M12 5v14 M5 12h14"; colour: documents.app.accentColor } }
                onClicked: blank.open()
                Accessible.name: qsTr("PDF en blanco")
            }
            Way {
                id: scanButton
                objectName: "escanear"
                strong: false
                width: ways.room * 0.45
                text: qsTr("Escanear")
                onClicked: { documents.stopGreeting(); documents.scanPaper() }
            }
            Way {
                id: anotherButton
                objectName: "abrir-otro"
                width: ways.room * 0.55
                text: qsTr("Abrir")
                onClicked: { documents.close(); documents.chooseAnother() }
            }
        }
    }
    // A new PDF, to write on it.
    Popup {
        id: blank
        objectName: "blankSheet"
        parent: Overlay.overlay
        modal: true
        x: (documents.app.width - width) / 2
        y: documents.app.height - height
        width: documents.app.sheetWidth
        padding: 8
        bottomPadding: 8 + documents.app.gestureBar
        background: Rectangle { color: documents.app.barColor; radius: 16 }
        contentItem: Column {
            Label { padding: 12; text: qsTr("PDF nuevo, para escribir en él"); font.pixelSize: 15; color: documents.app.mutedColor }
            Repeater {
                model: [["blank", qsTr("Hoja en blanco")], ["ruled", qsTr("Hoja de rayas")], ["squared", qsTr("Hoja de cuadros")]]
                delegate: ItemDelegate {
                    required property var modelData
                    objectName: "nuevo-" + modelData[0]
                    width: parent.width
                    height: 52
                    text: modelData[1]
                    font.pixelSize: 16
                    onClicked: { blank.close(); documents.stopGreeting(); documents.startBlank(modelData[0]) }
                }
            }
        }
    }
    component Way: Button {
        id: way
        property bool strong: true
        height: 56
        leftPadding: 10; rightPadding: 10
        background: Rectangle {
            radius: height / 2
            color: !way.strong ? "transparent" : way.down ? Qt.darker(documents.app.accentColor, 1.15) : documents.app.accentColor
            border { width: way.strong ? 0 : 1.5; color: documents.app.accentColor }
        }
        Material.foreground: !strong ? documents.app.accentColor : documents.app.night ? "#121316" : "white"
        font.pixelSize: 17
        font.capitalization: Font.MixedCase
    }

    readonly property alias question: question
    AskDialog {
        id: question
        objectName: "forgetQuestion"
        parent: Overlay.overlay
        modal: true
        x: (documents.app.width - width) / 2
        y: (documents.app.height - height) / 2
        width: Math.min(documents.app.width - 32, 420)
        title: qsTr("¿Quitar este PDF?")
        background: Rectangle { color: documents.app.barColor; radius: 16 }
        onOpened: placeYes.restart()
        Timer { id: placeYes; interval: 300; onTriggered: documents.app.report("quitar-si", yes) }
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            font.pixelSize: 16
            color: documents.app.inkColor
            text: documents.doomed
                  ? qsTr("Se borra la copia de «%1» que guarda Papiro, con lo que hayas marcado en ella. No se puede deshacer. El archivo original de tu móvil no se toca.").arg(documents.doomed.name)
                  : ""
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                id: yes
                objectName: "quitar-si"
                text: qsTr("Quitar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: {
            if (documents.doomed) documents.app.reader.forget(documents.doomed.path)
            documents.doomed = null
            documents.found = documents.app.reader.documents()
            places.restart()
        }
    }
}
