import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// «Traducir»: the page being read, or what is selected, in another language
// (app/traducir.py). A sheet over the lower part of the screen; its arrows go
// from page to page, and the PDF goes with them.
Popup {
    id: panel
    objectName: "translatePanel"
    required property var app
    readonly property var work: app.reader.translating
    property int page: -1          // -1: what is selected
    property string choosing: ""   // "source" or "target": the list of languages; "kept": what is downloaded
    readonly property bool working: ["leyendo", "traduciendo", "bajando"].indexOf(work.state) >= 0
    readonly property string sourceName: work.source || work.found ? nameOf(work.source || work.found) : qsTr("Detectar el idioma")
    function nameOf(code) { var one = work.languages.find((l) => l[0] === code); return one ? one[1] : "" }
    function ask() {
        choosing = ""
        var words = app.sel ? app.selectedText() : ""
        page = words ? -1 : app.currentPage
        if (words) work.words(words, app.sel.page)
        else work.page(page)
        open()
    }
    function turn(way) {
        page = Math.max(0, Math.min(app.pageCount - 1, (page < 0 ? app.currentPage : page + way)))
        app.jumpTo(page, 0)
        work.page(page)
    }
    function pick(code) {
        var from = work.source, to = work.target
        if (choosing === "source") from = code; else to = code
        choosing = ""
        work.choose(from, to)
    }
    modal: true
    dim: false
    x: (app.width - width) / 2
    y: app.height - height
    width: app.sheetWidth
    height: Math.round(app.height * (app.width > app.height ? 0.86 : 0.62))
    padding: 12
    bottomPadding: 4 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16; border.width: 1; border.color: "#22000000" }
    onOpened: places.restart()
    onClosed: work.rest()
    Timer {
        id: places
        interval: 400
        onTriggered: {
            for (const each of [getIt, toButton, nextPage, copyIt]) if (each.visible) panel.app.report(each.objectName, each)
            for (let i = 0; choices.visible && i < choices.count; i++) {
                const row = choices.itemAtIndex(i)
                if (row) panel.app.report(row.objectName, row)
            }
        }
    }
    Connections { target: panel.work; function onChanged() { if (panel.opened && !panel.working) places.restart() } }

    component Go: Button {
        height: 52
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 15; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }
    component Sign: ToolButton {
        id: sign
        property string path
        width: 48; height: 48
        opacity: enabled ? 1 : 0.35
        focusPolicy: Qt.NoFocus
        contentItem: Item { LineIcon { anchors.centerIn: parent; colour: panel.app.inkColor; path: sign.path } }
    }
    component Language: Button {
        id: language
        height: 48
        focusPolicy: Qt.NoFocus
        leftPadding: 8; rightPadding: 8; topInset: 0; bottomInset: 0
        contentItem: Label {
            text: language.text
            font.pixelSize: 15; font.bold: true
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 12
            elide: Text.ElideRight
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: panel.app.inkColor
        }
        background: Rectangle {
            radius: 12
            color: language.down ? "#18000000" : "transparent"
            border.width: language.highlighted ? 2 : 1
            border.color: language.highlighted ? panel.app.accentColor : panel.app.mutedColor
        }
    }

    contentItem: Item {
        // From, to.
        Row {
            id: top
            width: parent.width
            spacing: 4
            readonly property real each: (width - 48 * 2 - 3 * spacing) / 2
            Language {
                objectName: "traducir-de"
                width: top.each
                text: panel.sourceName
                highlighted: panel.choosing === "source"
                Accessible.name: qsTr("Idioma del documento") + ": " + text
                onClicked: panel.choosing = panel.choosing === "source" ? "" : "source"
            }
            Item { width: 48; height: 48; LineIcon { anchors.centerIn: parent; colour: panel.app.inkColor; path: "M4 12h15 M13 6l6 6l-6 6" } }
            Language {
                id: toButton
                objectName: "traducir-a"
                width: top.each
                text: panel.nameOf(panel.work.target)
                highlighted: panel.choosing === "target"
                Accessible.name: qsTr("Traducir al idioma") + ": " + text
                onClicked: panel.choosing = panel.choosing === "target" ? "" : "target"
            }
            Sign {
                objectName: "traducir-cerrar"
                path: "M6 6l12 12 M18 6L6 18"
                Accessible.name: qsTr("Cerrar")
                onClicked: panel.close()
            }
        }

        // What it says now.
        Flickable {
            id: reading
            objectName: "traducir-texto"
            visible: panel.choosing === ""
            anchors { top: top.bottom; topMargin: 8; bottom: foot.top; left: parent.left; right: parent.right }
            contentHeight: inside.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            Column {
                id: inside
                width: reading.width
                spacing: 12
                topPadding: 4; bottomPadding: 12
                Label {
                    objectName: "traducir-estado"
                    visible: text !== ""
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    wrapMode: Text.WordWrap
                    font.pixelSize: 15
                    color: panel.app.mutedColor
                    text: {
                        switch (panel.work.state) {
                        case "leyendo": return qsTr("Leyendo el texto…")
                        case "traduciendo": return qsTr("Traduciendo…")
                        case "falta": return qsTr("Para traducir %1 → %2 hay que descargar el idioma una sola vez. Después se traduce sin internet, y el texto nunca sale de tu móvil.")
                                          .arg(panel.nameOf(panel.work.found)).arg(panel.nameOf(panel.work.target))
                        case "bajando": return qsTr("Descargando el idioma… %1 %").arg(panel.work.percent)
                        case "sin-red": return qsTr("No se ha podido descargar. Comprueba la conexión a internet y el espacio libre.")
                        case "parado": return qsTr("Traducción detenida.")
                        case "sin-texto": return panel.page < 0 ? qsTr("Lo seleccionado no tiene texto que traducir.")
                                                                : qsTr("Esta página no tiene texto que se pueda leer. Si es un escaneado, pasa antes «Reconocer texto».")
                        case "sin-idioma": return qsTr("No se reconoce el idioma del texto. Elígelo arriba, a la izquierda.")
                        case "igual": return qsTr("El texto ya está en este idioma. Elige arriba, a la derecha, a cuál traducirlo.")
                        case "imposible": return qsTr("Entre estos dos idiomas no se puede traducir.")
                        case "fallo": return qsTr("No se ha podido traducir. Prueba a quitar el idioma y a descargarlo otra vez.")
                        }
                        return ""
                    }
                }
                ProgressBar {
                    visible: panel.working
                    width: parent.width
                    indeterminate: panel.work.state === "leyendo"
                    value: panel.work.percent / 100
                }
                Button {
                    id: getIt
                    objectName: "traducir-descargar"
                    visible: panel.work.state === "falta" || panel.work.state === "sin-red"
                    width: parent.width; height: 56
                    text: qsTr("Descargar (%1 MB)").arg(panel.work.megabytes)
                    font.pixelSize: 16; font.capitalization: Font.MixedCase
                    focusPolicy: Qt.NoFocus
                    Material.foreground: panel.app.night ? "#121316" : "white"
                    background: Rectangle { radius: height / 2; color: getIt.down ? Qt.darker(panel.app.accentColor, 1.15) : panel.app.accentColor }
                    onClicked: panel.work.fetch()
                }
                Go {
                    objectName: "traducir-parar"
                    visible: panel.work.state === "traduciendo" || panel.work.state === "bajando"
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: qsTr("Detener")
                    onClicked: panel.work.stop()
                }
                Go {
                    objectName: "traducir-otra-vez"
                    visible: panel.work.state === "parado"
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: qsTr("Volver a intentarlo")
                    onClicked: panel.work.again()
                }
                Label {
                    objectName: "traducir-dicho"
                    visible: panel.work.state === "hecho"
                    width: parent.width
                    leftPadding: 8; rightPadding: 12
                    text: panel.work.text.replace(/\n+/g, "\n\n")
                    textFormat: Text.PlainText
                    wrapMode: Text.Wrap
                    font.pixelSize: 18
                    lineHeight: 1.25
                    color: panel.app.inkColor
                }
                Label {
                    visible: panel.work.state === "hecho"
                    width: parent.width
                    leftPadding: 8; rightPadding: 8
                    wrapMode: Text.WordWrap
                    font.pixelSize: 13
                    color: panel.app.mutedColor
                    text: qsTr("Es una traducción automática: para algo importante, revísala.")
                }
            }
        }

        // The languages, or the ones downloaded.
        ListView {
            id: choices
            objectName: "traducir-lista"
            visible: panel.choosing === "source" || panel.choosing === "target"
            onVisibleChanged: if (visible) places.restart()
            anchors.fill: reading
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            model: !visible ? [] : (panel.choosing === "source" ? [["", qsTr("Detectar el idioma")]] : []).concat(panel.work.languages)
            delegate: ItemDelegate {
                id: choice
                required property var modelData
                readonly property string code: modelData[0]
                readonly property bool now: code === (panel.choosing === "source" ? panel.work.source : panel.work.target)
                // Between the one of the text and this: what there is to download.
                readonly property int needs: panel.choosing === "target" && panel.work.found && code !== panel.work.found
                                             ? panel.work.toDownload(panel.work.found, code) : 0
                objectName: "idioma-" + (code || "detectar")
                Accessible.name: panel.app.spoken(contentItem)
                width: choices.width; height: 52
                focusPolicy: Qt.NoFocus
                contentItem: Row {
                    Label {
                        width: parent.width - size.width
                        height: parent.height
                        text: choice.modelData[1]
                        elide: Text.ElideRight
                        verticalAlignment: Text.AlignVCenter
                        font.pixelSize: 16; font.bold: choice.now
                        color: choice.now ? panel.app.accentColor : panel.app.inkColor
                    }
                    Label {
                        id: size
                        height: parent.height
                        verticalAlignment: Text.AlignVCenter
                        text: choice.needs > 0 ? qsTr("%1 MB").arg(choice.needs) : ""
                        font.pixelSize: 14
                        color: panel.app.mutedColor
                    }
                }
                onClicked: panel.pick(code)
            }
            footer: Go {
                objectName: "traducir-descargados"
                visible: panel.work.kept.length > 0
                height: visible ? 52 : 0
                text: qsTr("Idiomas descargados")
                onClicked: panel.choosing = "kept"
            }
        }
        ListView {
            id: keptList
            objectName: "traducir-guardados"
            visible: panel.choosing === "kept"
            anchors.fill: reading
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { }
            model: visible ? panel.work.kept : []
            header: Label {
                width: keptList.width
                padding: 8
                wrapMode: Text.WordWrap
                font.pixelSize: 14
                color: panel.app.mutedColor
                text: panel.work.kept.length ? qsTr("Ocupan sitio en el móvil. Si quitas uno, se puede volver a descargar.") : qsTr("No hay ningún idioma descargado.")
            }
            delegate: Item {
                id: held
                required property var modelData
                width: keptList.width; height: 52
                Label {
                    anchors { left: parent.left; leftMargin: 8; right: drop.left; verticalCenter: parent.verticalCenter }
                    text: held.modelData.from + " → " + held.modelData.to + " · " + qsTr("%1 MB").arg(held.modelData.megabytes)
                    elide: Text.ElideRight
                    font.pixelSize: 16
                    color: panel.app.inkColor
                }
                Go {
                    id: drop
                    objectName: "quitar-" + held.modelData.name
                    anchors.right: parent.right
                    text: qsTr("Quitar")
                    onClicked: panel.work.remove(held.modelData.name)
                }
            }
        }

        // The pages, and copying.
        Item {
            id: foot
            anchors.bottom: parent.bottom
            width: parent.width; height: 52
            Row {
                visible: panel.choosing === "" && panel.app.pageCount > 0
                Sign {
                    objectName: "traducir-antes"
                    path: "M15 6l-6 6l6 6"
                    enabled: panel.page < 0 || panel.page > 0
                    Accessible.name: qsTr("Página anterior")
                    visible: panel.page >= 0
                    onClicked: panel.turn(-1)
                }
                Label {
                    visible: panel.page >= 0
                    height: 48
                    verticalAlignment: Text.AlignVCenter
                    text: qsTr("Página %1").arg(panel.page + 1)
                    font.pixelSize: 15
                    color: panel.app.inkColor
                }
                Sign {
                    id: nextPage
                    objectName: "traducir-despues"
                    path: "M9 6l6 6l-6 6"
                    enabled: panel.page < panel.app.pageCount - 1
                    Accessible.name: qsTr("Página siguiente")
                    visible: panel.page >= 0
                    onClicked: panel.turn(1)
                }
                Go {
                    objectName: "traducir-pagina"
                    visible: panel.page < 0
                    text: qsTr("Toda la página")
                    onClicked: panel.turn(0)
                }
            }
            Go {
                id: copyIt
                objectName: "traducir-copiar"
                anchors.right: parent.right
                visible: panel.choosing === "" && panel.work.state === "hecho"
                text: qsTr("Copiar")
                onClicked: { panel.work.copy(); panel.app.tell(qsTr("Traducción copiada")) }
            }
        }
    }
}
