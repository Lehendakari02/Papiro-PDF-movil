import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// The layers of a plan or a map: which ones are seen. It changes nothing in
// the PDF until «Que se abra así».
Popup {
    id: panel
    objectName: "layersPanel"
    required property var app
    readonly property var reading: app.reader.reading
    property var layers: []
    readonly property bool otherwise: layers.some((each) => each.kind !== "group" && each.on !== each.opens)
    modal: true
    dim: false
    x: (app.width - app.sheetWidth) / 2
    y: app.height - height
    width: app.sheetWidth
    padding: 12
    bottomPadding: 12 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onAboutToShow: layers = reading.layerList()
    // Seeing one may hide another. Called later: the list is made again.
    function refresh() { Qt.callLater(() => { var at = list.contentY; layers = reading.layerList(); list.contentY = at }) }
    contentItem: Column {
        Label { leftPadding: 8; bottomPadding: 4; text: qsTr("Capas"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
        ListView {
            id: list
            width: parent.width
            height: Math.min(contentHeight, panel.app.height * 0.45)
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: panel.layers
            ScrollIndicator.vertical: ScrollIndicator { }
            delegate: Item {
                required property var modelData
                required property int index
                width: list.width; height: 48
                Label {
                    anchors { left: parent.left; leftMargin: 8 + 20 * modelData.depth; right: seen.left; verticalCenter: parent.verticalCenter }
                    text: modelData.name
                    elide: Text.ElideRight
                    font.pixelSize: 16; font.bold: modelData.kind === "group"
                    color: panel.app.inkColor
                }
                Switch {
                    id: seen
                    objectName: "capa-" + index
                    height: parent.height; width: implicitWidth
                    visible: modelData.kind !== "group"
                    enabled: !modelData.locked
                    anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                    checked: modelData.on
                    Accessible.name: modelData.name
                    onToggled: {
                        if (panel.reading.showLayer(modelData.name, modelData.rank, checked)) panel.app.drawAgain()
                        panel.refresh()
                    }
                }
            }
        }
        ToolButton {
            objectName: "capas-asi"
            anchors.right: parent.right
            height: 52
            enabled: panel.otherwise
            text: qsTr("Que se abra así"); font.pixelSize: 15; font.capitalization: Font.MixedCase
            Material.foreground: Material.accent
            onClicked: {
                panel.reading.keepLayers()
                panel.close()
                panel.app.tell(qsTr("El PDF se abrirá con estas capas"), true)
            }
        }
    }
}
