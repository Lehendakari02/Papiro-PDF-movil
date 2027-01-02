import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// «Versión de Papiro»: which one this is, whether there is a new one, and
// putting it on. The work is app/novedad.py's.
Popup {
    id: panel
    objectName: "newsPanel"
    required property var app
    readonly property var news: app.reader.news
    readonly property bool there: ["hay", "bajando", "fallo", "instalando"].indexOf(news.state) >= 0
    modal: true
    x: (app.width - width) / 2
    y: Math.max(app.statusBar, (app.height - height) / 2)
    width: Math.min(app.width - 32, 420)
    padding: 20
    bottomPadding: 12
    background: Rectangle { color: panel.app.barColor; radius: 16 }
    onOpened: {
        if (news.state === "" || news.state === "al-dia" || news.state === "sin-red") news.look(true)
        places.restart()
    }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            panel.app.report("version-poner", put)
            panel.app.report("version-mirar", again)
        }
    }
    height: Math.min(implicitHeight, app.height - app.statusBar - app.safeBottom - 8)
    contentItem: Flickable {
        implicitHeight: all.implicitHeight
        contentHeight: all.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Column {
            id: all
            width: parent.width
            spacing: 12
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                text: panel.there ? qsTr("Hay una versión nueva: %1").arg(panel.news.version) : "Papiro PDF " + panel.news.current
                font.pixelSize: 18; font.bold: true; color: panel.app.inkColor
            }
            Label {
                objectName: "version-estado"
                width: parent.width
                wrapMode: Text.WordWrap
                font.pixelSize: 15; color: panel.app.inkColor
                text: {
                    switch (panel.news.state) {
                    case "mirando": return qsTr("Mirando si hay una versión nueva…")
                    case "sin-red": return qsTr("No se ha podido mirar. Comprueba la conexión a internet.")
                    case "hay": return qsTr("Tienes la %1. Se pone encima y no se pierde nada: ni tus PDF ni lo que has marcado.").arg(panel.news.current)
                    case "bajando": return qsTr("Descargando… %1 %").arg(panel.news.percent)
                    case "fallo": return qsTr("No se ha podido descargar. Comprueba la conexión a internet y el espacio libre.")
                    case "instalando": return qsTr("Ahora Android te pide permiso para instalarla. La primera vez tienes que activar «Permitir de esta fuente».")
                    case "al-dia": return qsTr("Tienes la última versión.")
                    }
                    return ""
                }
            }
            ProgressBar {
                visible: panel.news.state === "bajando"
                width: parent.width
                value: panel.news.percent / 100
            }
            Button {
                id: put
                objectName: "version-poner"
                visible: panel.there
                width: parent.width; height: 56
                readonly property bool going: panel.news.state === "bajando"
                text: going ? qsTr("Cancelar")
                      : panel.news.state === "hay" ? qsTr("Actualizar (%1 MB)").arg(panel.news.megabytes) : qsTr("Volver a intentarlo")
                font.pixelSize: 16; font.capitalization: Font.MixedCase
                focusPolicy: Qt.NoFocus
                Material.foreground: going ? panel.app.accentColor : panel.app.night ? "#121316" : "white"
                background: Rectangle {
                    radius: height / 2
                    color: put.going ? "transparent" : put.down ? Qt.darker(panel.app.accentColor, 1.15) : panel.app.accentColor
                    border { width: put.going ? 1.5 : 0; color: panel.app.accentColor }
                }
                onClicked: going ? panel.news.cancel() : panel.news.fetch()
            }
            Row {
                anchors.right: parent.right
                component Small: Button {
                    flat: true
                    height: 52
                    font.pixelSize: 15; font.capitalization: Font.MixedCase
                    focusPolicy: Qt.NoFocus
                    Material.foreground: panel.app.accentColor
                }
                Small {
                    visible: panel.there
                    text: qsTr("Qué trae")
                    onClicked: Qt.openUrlExternally(panel.news.page)
                }
                Small {
                    objectName: "version-luego"
                    visible: panel.news.state === "hay"
                    text: qsTr("Ahora no")
                    onClicked: { panel.news.skip(); panel.close() }
                }
                Small {
                    id: again
                    objectName: "version-mirar"
                    visible: panel.news.state === "sin-red" || panel.news.state === "al-dia"
                    text: qsTr("Volver a mirar")
                    onClicked: panel.news.look(true)
                }
            }
            SwitchDelegate {
                id: tellMe
                objectName: "version-avisar"
                width: parent.width
                leftPadding: 0; rightPadding: 0
                text: qsTr("Avisar cuando haya una versión nueva")
                checked: panel.news.wanted
                focusPolicy: Qt.NoFocus
                contentItem: Label {  // two lines rather than cut
                    rightPadding: tellMe.indicator.width + tellMe.spacing
                    text: tellMe.text
                    font.pixelSize: 15
                    wrapMode: Text.WordWrap
                    verticalAlignment: Text.AlignVCenter
                    color: panel.app.inkColor
                }
                onToggled: panel.news.wanted = checked
            }
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                font.pixelSize: 13
                color: panel.app.mutedColor
                text: qsTr("Una vez al día se pregunta a GitHub cuál es la última versión. No se envía nada tuyo.")
            }
            Button {
                objectName: "copiar-informe"
                anchors.left: parent.left
                leftPadding: 0
                flat: true
                height: 48
                text: qsTr("Copiar informe de error")
                font.pixelSize: 15; font.capitalization: Font.MixedCase
                focusPolicy: Qt.NoFocus
                Material.foreground: panel.app.accentColor
                onClicked: { panel.close(); panel.app.copyReport() }
            }
        }
    }
}
