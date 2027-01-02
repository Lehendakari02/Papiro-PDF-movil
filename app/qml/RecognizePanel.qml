import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Reconocer texto: which pages, and in which language. The work is done in
// app/reconocer.py; how it goes is shown under the top bar (Main.qml).
Popup {
    id: panel
    objectName: "recognizePanel"
    required property var app
    readonly property var work: app.reader.recognition
    property int page: 0           // the one being read
    property bool onlyThis: false
    readonly property bool hereNew: work.scanned.indexOf(page) >= 0
    readonly property bool hereAgain: work.again.indexOf(page) >= 0
    readonly property int count: work.scanned.length
    readonly property bool ready: work.known && (onlyThis ? hereNew || hereAgain : count > 0)
    readonly property var names: ({ auto: qsTr("Automático"), spa: "Castellano", eng: "English", cat: "Català", eus: "Euskara", glg: "Galego" })
    property string language: "auto"
    function ask(at) {
        page = at
        onlyThis = false
        language = work.language()
        open()
        work.look()
    }
    Connections {
        target: panel.work
        function onLooked() {
            if (!panel.visible) return  // (still coming up counts)
            panel.onlyThis = panel.count === 0 && panel.hereAgain
            places.restart()
        }
    }
    onOpened: places.restart()
    Timer { id: places; interval: 400; onTriggered: panel.app.report("reconocer-si", go) }
    modal: true
    x: (app.width - app.sheetWidth) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 12 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    component Choice: RadioDelegate {
        width: parent ? parent.width : 0
        height: 52
        leftPadding: 8; rightPadding: 8
        font.pixelSize: panel.width < 340 ? 15 : 16
    }
    contentItem: Flickable {
        implicitHeight: sheet.implicitHeight
        contentHeight: sheet.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: sheet
            width: parent.width
            Label { leftPadding: 8; text: qsTr("Reconocer texto"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
            Label {
                width: parent.width
                leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 8
                wrapMode: Text.WordWrap
                font.pixelSize: 15
                color: panel.app.mutedColor
                text: !panel.work.known ? qsTr("Mirando qué páginas son imágenes…")
                    : panel.count === 0 && panel.work.again.length === 0 ? qsTr("Este PDF ya tiene su texto: no hace falta.")
                    : qsTr("Lee las letras de las páginas escaneadas, para poder buscar, subrayar y copiar. Se hace en tu móvil y puedes seguir leyendo mientras.")
            }
            Choice {
                objectName: "reconocer-todas"
                visible: panel.count > 0
                text: panel.count === 1 ? qsTr("La página sin texto") : qsTr("Las %1 páginas sin texto").arg(panel.count)
                checked: !panel.onlyThis
                onClicked: panel.onlyThis = false
            }
            Choice {
                objectName: "reconocer-esta"
                visible: panel.work.known && (panel.hereAgain || panel.hereNew && panel.count > 1)
                text: panel.hereAgain ? qsTr("Otra vez la página %1, que ya tiene texto").arg(panel.page + 1) : qsTr("Solo la página %1").arg(panel.page + 1)
                checked: panel.onlyThis
                onClicked: panel.onlyThis = true
            }
            Flow {
                visible: panel.count > 0 || panel.work.again.length > 0
                width: parent.width
                leftPadding: 8; topPadding: 8; bottomPadding: 8
                spacing: 8
                Repeater {
                    model: panel.work.languages
                    Button {
                        id: tongue
                        required property string modelData
                        readonly property bool chosen: panel.language === modelData
                        objectName: "reconocer-" + modelData
                        height: 48
                        leftPadding: 14; rightPadding: 14
                        text: panel.names[modelData]
                        font.pixelSize: 15; font.capitalization: Font.MixedCase
                        Material.foreground: !chosen ? panel.app.inkColor : panel.app.night ? "#121316" : "white"
                        background: Rectangle {
                            radius: height / 2
                            color: tongue.chosen ? panel.app.accentColor : "transparent"
                            border { width: tongue.chosen ? 0 : 1; color: panel.app.mutedColor }
                        }
                        onClicked: { panel.language = modelData; panel.work.setLanguage(modelData) }
                    }
                }
            }
            Button {
                id: go
                objectName: "reconocer-si"
                anchors.right: parent.right
                height: 52
                flat: true
                enabled: panel.ready
                visible: !panel.work.known || panel.count > 0 || panel.work.again.length > 0
                text: qsTr("Empezar")
                font.pixelSize: 16; font.capitalization: Font.MixedCase
                Material.foreground: panel.app.accentColor
                onClicked: {
                    var again = panel.onlyThis && panel.hereAgain
                    panel.work.start(panel.onlyThis ? [panel.page] : panel.work.scanned, again)
                    panel.close()
                }
            }
        }
    }
}
