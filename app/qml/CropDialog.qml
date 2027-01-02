import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Cut the pages by hand: the first of those chosen, whole, with a frame whose
// sides and corners go with the finger. The same is cut on all of them.
Popup {
    id: panel
    required property var app       // the main window
    property var work: null
    // «Capturar una zona»: the same frame, but what is inside becomes a picture.
    property bool capturing: false
    signal told(string what)
    objectName: "cropDialog"
    parent: Overlay.overlay
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: panel.app.night ? "#121316" : "#ecebe6" }
    property var pages: [0]
    // What is left out on each side, in parts of the page.
    property real cutLeft: 0
    property real cutTop: 0
    property real cutRight: 0
    property real cutBottom: 0
    readonly property bool cut: cutLeft + cutTop + cutRight + cutBottom > 0.002
    readonly property real least: capturing ? 0.04 : 0.15  // of the page: what stays, at least
    function begin(chosen) {
        pages = chosen
        cutLeft = cutTop = cutRight = cutBottom = 0
        open()
    }
    function goBack() { close() }
    function capture(url) {
        var done = app.reader.facts.capture(pages[0], cutLeft, cutTop, cutRight, cutBottom, url)
        if (done) close()
        told(!done ? qsTr("No se ha podido hacer la imagen") : url !== "" ? qsTr("Imagen guardada") : "")
    }
    FileDialog {
        id: where
        title: qsTr("Guardar la imagen")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "png"
        nameFilters: [qsTr("Imagen (*.png)")]
        selectedFile: panel.app.reader.name + " - " + (panel.pages[0] + 1) + ".png"
        onAccepted: panel.capture(selectedFile.toString())
    }
    onOpened: placeCrop.restart()
    Timer {
        id: placeCrop
        interval: 400
        onTriggered: {
            panel.app.report(panel.capturing ? "captura-compartir" : "recorte-listo", panel.capturing ? lendButton : doneButton)
            panel.app.report("recorte-esquina-0", corners.itemAt(0))
            panel.app.report("recorte-esquina-3", corners.itemAt(3))
        }
    }
    contentItem: Item {
        Rectangle {
            id: bar
            width: parent.width
            height: 56 + panel.app.statusBar
            color: panel.app.barColor
            ToolButton {
                id: closeButton
                objectName: "recorte-cerrar"
                anchors { left: parent.left; leftMargin: 4 + panel.app.safeLeft; bottom: parent.bottom }
                width: 56; height: 56
                contentItem: Item { LineIcon { anchors.centerIn: parent; path: panel.app.icons.back; colour: panel.app.inkColor } }
                onClicked: panel.close()
                Accessible.name: qsTr("Volver")
            }
            Label {
                anchors { left: closeButton.right; right: panel.capturing ? keepButton.left : doneButton.left; verticalCenter: closeButton.verticalCenter }
                text: panel.capturing ? qsTr("Capturar") : panel.pages.length > 1 ? qsTr("Recortar %1 páginas").arg(panel.pages.length) : qsTr("Recortar")
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 13
                elide: Text.ElideRight
                font.pixelSize: 18
                color: panel.app.inkColor
            }
            component Do: Button {
                height: 48
                flat: true; focusPolicy: Qt.NoFocus
                leftPadding: 8; rightPadding: 8
                Material.foreground: panel.app.accentColor
                font.capitalization: Font.MixedCase; font.pixelSize: 16
            }
            Do {
                id: keepButton
                objectName: "captura-guardar"
                visible: panel.capturing
                anchors { right: lendButton.left; verticalCenter: closeButton.verticalCenter }
                text: qsTr("Guardar…")
                onClicked: where.open()
            }
            Do {
                id: lendButton
                objectName: "captura-compartir"
                visible: panel.capturing
                anchors { right: parent.right; rightMargin: 4 + panel.app.safeRight; verticalCenter: closeButton.verticalCenter }
                text: qsTr("Compartir")
                onClicked: panel.capture("")
            }
            Button {
                id: doneButton
                visible: !panel.capturing
                objectName: "recorte-listo"
                anchors { right: parent.right; rightMargin: 12 + panel.app.safeRight; verticalCenter: closeButton.verticalCenter }
                height: 48
                flat: true; focusPolicy: Qt.NoFocus
                enabled: panel.cut
                Material.foreground: panel.app.accentColor
                font.capitalization: Font.MixedCase; font.pixelSize: 16
                text: qsTr("Recortar")
                onClicked: {
                    panel.close()
                    panel.work.cropTo(panel.pages, panel.cutLeft, panel.cutTop, panel.cutRight, panel.cutBottom)
                }
            }
        }
        Item {
            id: room
            anchors { top: bar.bottom; bottom: parent.bottom; left: parent.left; right: parent.right
                      margins: 28; leftMargin: 28 + panel.app.safeLeft; rightMargin: 28 + panel.app.safeRight
                      bottomMargin: 28 + panel.app.gestureBar }
            Image {
                id: sheet
                readonly property real ratio: panel.app.ratios[page] || 1.414
                anchors.centerIn: parent
                width: Math.min(room.width, room.height / ratio)
                height: width * ratio
                asynchronous: true
                readonly property int page: panel.pages[0]
                readonly property int pixels: Math.ceil(Math.min(room.width, room.height) * panel.app.dpr)
                source: panel.visible && room.width > 0
                        ? "image://pdf/page/" + panel.app.tone + "/" + page + "/" + pixels + "/"
                          + (panel.app.revisions[page] || 0) + "/" + panel.app.reader.key : ""
            }
            component Shade: Rectangle { color: "#99000000" }
            Shade { x: sheet.x; y: sheet.y; width: sheet.width; height: frame.y - sheet.y }
            Shade { x: sheet.x; y: frame.y + frame.height; width: sheet.width; height: sheet.y + sheet.height - y }
            Shade { x: sheet.x; y: frame.y; width: frame.x - sheet.x; height: frame.height }
            Shade { x: frame.x + frame.width; y: frame.y; width: sheet.x + sheet.width - x; height: frame.height }
            Rectangle {
                id: frame
                x: sheet.x + panel.cutLeft * sheet.width
                y: sheet.y + panel.cutTop * sheet.height
                width: (1 - panel.cutLeft - panel.cutRight) * sheet.width
                height: (1 - panel.cutTop - panel.cutBottom) * sheet.height
                color: "transparent"
                border { width: 2; color: panel.app.accentColor }
            }
            // Four corners and four sides, as big as a finger.
            Repeater {
                id: corners
                model: [[0, 0], [1, 0], [0, 1], [1, 1], [0.5, 0], [0.5, 1], [0, 0.5], [1, 0.5]]
                delegate: Item {
                    id: grip
                    required property var modelData
                    required property int index
                    objectName: "recorte-esquina-" + index
                    readonly property bool across: modelData[0] !== 0.5
                    readonly property bool down: modelData[1] !== 0.5
                    width: 56; height: 56
                    x: frame.x + frame.width * modelData[0] - 28
                    y: frame.y + frame.height * modelData[1] - 28
                    z: across && down ? 1 : 0
                    Rectangle {
                        anchors.centerIn: parent
                        width: grip.across && grip.down ? 20 : grip.across ? 8 : 32
                        height: grip.across && grip.down ? 20 : grip.down ? 8 : 32
                        radius: Math.min(width, height) / 2
                        color: panel.app.accentColor
                        border { width: 2; color: "white" }
                    }
                    MouseArea {
                        anchors.fill: parent
                        preventStealing: true
                        property point from
                        property var was
                        onPressed: (mouse) => {
                            from = mapToItem(room, mouse.x, mouse.y)
                            was = [panel.cutLeft, panel.cutTop, panel.cutRight, panel.cutBottom]
                        }
                        onPositionChanged: (mouse) => {
                            var now = mapToItem(room, mouse.x, mouse.y)
                            var dx = (now.x - from.x) / sheet.width, dy = (now.y - from.y) / sheet.height
                            function held(value, other) { return Math.max(0, Math.min(1 - panel.least - other, value)) }
                            if (grip.modelData[0] === 0) panel.cutLeft = held(was[0] + dx, panel.cutRight)
                            if (grip.modelData[0] === 1) panel.cutRight = held(was[2] - dx, panel.cutLeft)
                            if (grip.modelData[1] === 0) panel.cutTop = held(was[1] + dy, panel.cutBottom)
                            if (grip.modelData[1] === 1) panel.cutBottom = held(was[3] - dy, panel.cutTop)
                        }
                        onReleased: placeCrop.restart()
                    }
                }
            }
        }
    }
}
