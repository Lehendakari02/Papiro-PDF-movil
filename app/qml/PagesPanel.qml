import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// «Página»: every page, small, to jump to one with a touch, or to put them in
// order. A long press takes one: the finger carries it (with the others
// chosen) to its new place. «Elegir» marks several with one touch each; what
// can be done with them is below, near the thumb.
Popup {
    id: panel
    required property var app
    objectName: "thumbs"
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: panel.app.night ? "#121316" : "#ecebe6" }
    readonly property var work: opened || visible ? app.reader.pageWork : null
    readonly property bool busy: work !== null && work.busy
    readonly property real room: width - 16 - app.safeLeft - app.safeRight
    readonly property int columns: Math.max(3, Math.floor(room / 130))
    readonly property real cell: room / columns
    property bool choosing: false
    property var chosen: ({})      // page -> true
    property int count: 0          // how many
    property int gap: -1           // where what the finger carries would go: before this page
    readonly property int current: app.currentPage
    function list() { return Object.keys(chosen).map(Number).sort((a, b) => a - b) }
    function choose(pages) {
        var now = {}
        pages.forEach((p) => now[p] = true)
        chosen = now
        count = pages.length
        choosing = true
        reportThumbs.restart()
    }
    function toggle(page) {
        var now = list()
        choose(chosen[page] ? now.filter((p) => p !== page) : now.concat([page]))
    }
    function stopChoosing() { choosing = false; chosen = ({}); count = 0; reportThumbs.restart() }
    // Android's Back: what is being chosen first.
    function goBack() {
        if (cutting.item && cutting.item.opened) cutting.item.close()
        else if (sheet.opened) sheet.close()
        else if (moveTo.opened) moveTo.close()
        else if (dress.opened) dress.close()
        else if (choosing) stopChoosing()
        else close()
    }
    // «Páginas 3, 5 y 7 a 9», short.
    function spoken(pages) {
        var parts = []
        for (var i = 0; i < pages.length; i++) {
            var from = pages[i]
            while (i + 1 < pages.length && pages[i + 1] === pages[i] + 1) i++
            parts.push(pages[i] === from ? String(from + 1) : (from + 1) + "-" + (pages[i] + 1))
        }
        return parts.length > 4 ? parts.slice(0, 4).join(", ") + "…" : parts.join(", ")
    }
    onOpened: {
        stopChoosing()
        grid.positionViewAtIndex(current, GridView.Center)
        app.reader.log("Miniaturas: página " + (current + 1))
        reportThumbs.restart()
    }
    Connections {
        id: working
        target: panel.work
        property bool lockedTried: false
        function onDone(what, first, count) {
            var said = ({ giradas: qsTr("Giradas"), movidas: qsTr("Movidas"), duplicadas: qsTr("Duplicadas"),
                          borradas: qsTr("Páginas borradas"), hoja: qsTr("Hoja añadida"), puestas: qsTr("Páginas añadidas"),
                          cambiadas: qsTr("Páginas sustituidas"), intercaladas: qsTr("Cada dorso, detrás de su cara"),
                          invertidas: qsTr("Orden invertido"), blancas: qsTr("Quitadas las que estaban en blanco"),
                          partidas: qsTr("Partidas en dos"), recortadas: qsTr("Recortadas"), enteras: qsTr("Sin recorte"),
                          margen: qsTr("Margen añadido"), tamano: qsTr("Tamaño cambiado"), textos: qsTr("Texto puesto"), numeradas: qsTr("Páginas numeradas"), marcadas: qsTr("Marca de agua puesta"),
                          limpias: qsTr("Quitado") })[what]
            // What was moved, copied or put stays chosen, to go on with it.
            var pages = []
            for (var i = 0; i < count; i++) pages.push(first + i)
            if (["movidas", "duplicadas", "puestas", "hoja"].indexOf(what) >= 0 && (panel.choosing || what !== "hoja")) panel.choose(pages)
            else if (what !== "giradas" && what !== "recortadas" && what !== "enteras" && what !== "margen" && what !== "tamano") panel.stopChoosing()
            if (what === "puestas") panel.app.scanPlaced()
            if (what !== "giradas") grid.positionViewAtIndex(Math.min(first, panel.app.pageCount - 1), GridView.Contain)
            panel.app.tell(said, true)
            reportThumbs.restart()
        }
        function onFailed(why) {
            if (why === "password") {
                panel.app.askPassword(working.lockedTried, (word) => { working.lockedTried = true; panel.work.addLocked(word) })
                return
            }
            panel.app.tell(why === "unreadable" ? qsTr("Ese archivo no se puede leer")
                           : why === "all" ? qsTr("No se pueden borrar todas las páginas")
                           : why === "nothing" ? qsTr("No hay nada que cambiar")
                           : qsTr("No se ha podido hacer. El PDF sigue como estaba."))
        }
        function onMade(paths) {
            var name = paths[0].split("/").pop()
            panel.stopChoosing()
            if (paths.length === 1) panel.app.offer(qsTr("Hecho: «%1»").arg(name), qsTr("Abrir"), () => panel.app.openKept(paths[0]))
            else panel.app.offer(qsTr("Hechos %1 PDF, en «Tus documentos»").arg(paths.length), qsTr("Ver"), () => { panel.close(); panel.app.showDocuments() })
        }
    }
    Timer {
        id: reportThumbs
        interval: 400
        onTriggered: {
            [closeThumbs, topAction].concat(Array.from(panel.choosing ? chosenBar.children : plainBar.children))
                .forEach((one) => { if (one.objectName) panel.app.report(one.objectName, one) })
            var shown = grid.indexAt(grid.width / 2, grid.contentY + grid.height / 2)
            if (shown >= 0 && grid.itemAtIndex(shown)) panel.app.report("miniatura", grid.itemAtIndex(shown))
            panel.app.reader.log("Miniatura en el centro: " + (shown + 1))
        }
    }

    component PageButton: ToolButton {
        id: pageButton
        property string iconPath
        property string label
        property bool alone: false  // it needs nothing chosen
        enabled: !panel.busy && (alone || !panel.choosing || panel.count > 0)
        opacity: enabled ? 1 : 0.4
        width: parent.width / parent.buttons; height: 64
        Accessible.name: label
        contentItem: Item {
            LineIcon {
                anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                path: pageButton.iconPath; colour: panel.app.inkColor
            }
            Label {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 8
                          leftMargin: 1 - pageButton.leftPadding; rightMargin: 1 - pageButton.rightPadding }
                text: pageButton.label
                horizontalAlignment: Text.AlignHCenter
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 8
                font.pixelSize: 13
                color: panel.app.inkColor
            }
        }
    }

    Rectangle {
        id: thumbsBar
        width: parent.width
        height: 56 + panel.app.statusBar
        color: panel.app.barColor
        ToolButton {
            id: closeThumbs
            objectName: "cerrar-miniaturas"
            anchors { left: parent.left; leftMargin: 4 + panel.app.safeLeft; bottom: parent.bottom }
            width: panel.app.touch + 8; height: panel.app.touch + 8
            contentItem: Item { LineIcon { anchors.centerIn: parent; colour: panel.app.inkColor
                                           path: panel.choosing ? panel.app.icons.close : panel.app.icons.back } }
            onClicked: panel.choosing ? panel.stopChoosing() : panel.close()
            Accessible.name: panel.choosing ? qsTr("Dejar de elegir") : qsTr("Volver al documento")
        }
        Label {
            objectName: "paginas-titulo"
            anchors { left: closeThumbs.right; right: topAction.left; verticalCenter: closeThumbs.verticalCenter }
            text: panel.choosing ? qsTr("Elegidas: %1").arg(panel.count) : qsTr("Páginas")
            font.pixelSize: 18
            color: panel.app.inkColor
            elide: Text.ElideRight
        }
        ToolButton {
            id: topAction
            objectName: panel.choosing ? "elegir-todas" : "ir-numero"
            anchors { right: parent.right; rightMargin: 4 + panel.app.safeRight; verticalCenter: closeThumbs.verticalCenter }
            height: panel.app.touch + 8
            text: !panel.choosing ? qsTr("Ir a…") : panel.count === panel.app.pageCount ? qsTr("Ninguna") : qsTr("Todas")
            font.pixelSize: 16
            font.capitalization: Font.MixedCase
            Material.foreground: Material.accent
            onClicked: {
                if (!panel.choosing) { panel.close(); panel.app.askPage(); return }
                var all = []
                if (panel.count < panel.app.pageCount) for (var i = 0; i < panel.app.pageCount; i++) all.push(i)
                panel.choose(all)
            }
        }
    }

    GridView {
        id: grid
        objectName: "grid"
        anchors { top: thumbsBar.bottom; left: parent.left; right: parent.right; bottom: bars.top
                  leftMargin: 8 + panel.app.safeLeft; rightMargin: 8 + panel.app.safeRight }
        clip: true
        cellWidth: panel.cell
        cellHeight: panel.cell * 1.414 + 28
        model: panel.visible ? panel.app.pageCount : 0
        cacheBuffer: height
        boundsBehavior: Flickable.StopAtBounds
        onMovementEnded: reportThumbs.restart()
        delegate: Item {
            id: thumbItem
            required property int index
            objectName: "miniatura-" + index
            width: grid.cellWidth; height: grid.cellHeight
            readonly property bool here: index === panel.current
            readonly property bool taken: panel.chosen[index] === true
            opacity: carrier.carrying && taken ? 0.35 : 1
            Rectangle {
                visible: thumbItem.taken
                anchors { fill: parent; margins: 2 }
                radius: 10
                color: Qt.alpha(panel.app.accentColor, 0.25)
            }
            Rectangle {
                id: frame
                readonly property real ratio: panel.app.ratios[thumbItem.index] || 1.414
                // The page inside its cell, upright or lying, never cut.
                readonly property real room: thumbItem.width - 16
                width: ratio > 1.414 ? (thumbItem.height - 36) / ratio : room
                height: width * ratio
                anchors { horizontalCenter: parent.horizontalCenter; bottom: number.top; bottomMargin: 4 }
                color: panel.app.paperColor
                border.width: thumbItem.here ? 3 : 1
                border.color: thumbItem.here ? panel.app.accentColor : "#33000000"
                Image {
                    anchors { fill: parent; margins: parent.border.width }
                    asynchronous: true
                    retainWhileLoading: true
                    readonly property int pixels: Math.ceil(frame.room * panel.app.dpr)
                    sourceSize.width: pixels
                    source: "image://pdf/page/" + panel.app.tone + "/" + thumbItem.index + "/" + pixels
                        + "/" + (panel.app.revisions[thumbItem.index] || 0) + "/" + panel.app.reader.key
                }
            }
            Label {
                id: number
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 4 }
                text: thumbItem.index + 1
                font.pixelSize: 14
                font.bold: thumbItem.here
                color: thumbItem.here ? panel.app.accentColor : panel.app.inkColor
            }
            Rectangle {
                visible: panel.choosing
                anchors { right: parent.right; top: parent.top; margins: 8 }
                width: 26; height: 26; radius: 13
                color: thumbItem.taken ? panel.app.accentColor : Qt.alpha(panel.app.barColor, 0.85)
                border.width: 2; border.color: thumbItem.taken ? panel.app.accentColor : panel.app.mutedColor
                LineIcon {
                    visible: thumbItem.taken
                    anchors.centerIn: parent
                    scale: 0.8
                    path: panel.app.icons.done; colour: panel.app.barColor
                }
            }
            Accessible.role: Accessible.Button
            Accessible.name: qsTr("Página %1").arg(index + 1)
        }
        // One for the whole grid, inside what scrolls: the page the finger took
        // may go out of sight while it is carried far.
        MouseArea {
            id: carrier
            parent: grid.contentItem
            width: grid.width; height: Math.max(grid.contentHeight, grid.height)
            z: 1
            enabled: !panel.busy
            preventStealing: carrying
            pressAndHoldInterval: 400
            property bool carrying: false
            property bool moved: false
            property point finger      // in what is seen of the grid
            property point from
            onPressed: (mouse) => { moved = false; from = Qt.point(mouse.x, mouse.y) }
            onClicked: (mouse) => {
                var page = grid.indexAt(mouse.x, mouse.y)
                if (page < 0) return
                if (panel.choosing) { panel.toggle(page); return }
                panel.app.goToPage(page)  // first: closing takes the cells away
                panel.close()
            }
            onPressAndHold: (mouse) => {
                var page = grid.indexAt(mouse.x, mouse.y)
                if (page < 0) return
                if (!panel.chosen[page]) panel.choose(panel.list().concat([page]))
                carrying = true
                follow(mouse.x, mouse.y)
                panel.app.reader.log("Página cogida: " + (page + 1))
            }
            onPositionChanged: (mouse) => {
                if (!carrying) return
                if (Math.abs(mouse.x - from.x) + Math.abs(mouse.y - from.y) > 12) moved = true
                follow(mouse.x, mouse.y)
            }
            onReleased: {
                if (!carrying) return
                carrying = false
                var to = panel.gap
                panel.gap = -1
                if (moved && to >= 0) panel.work.move(panel.list(), to)
            }
            onCanceled: { carrying = false; panel.gap = -1 }
            function follow(x, y) {
                finger = Qt.point(x, y - grid.contentY)
                if (!moved) return
                var column = Math.max(0, Math.min(panel.columns, Math.round(x / grid.cellWidth)))
                var row = Math.max(0, Math.floor(y / grid.cellHeight))
                panel.gap = Math.max(0, Math.min(panel.app.pageCount, row * panel.columns + column))
            }
            // Near an edge, the pages go by under the finger: faster, the nearer.
            Timer {
                running: carrier.carrying && carrier.moved
                repeat: true
                interval: 16
                onTriggered: {
                    var edge = 70, y = carrier.finger.y
                    var by = y < edge ? y - edge : y > grid.height - edge ? y - grid.height + edge : 0
                    if (by === 0) return
                    var was = grid.contentY
                    grid.contentY = Math.max(0, Math.min(Math.max(0, grid.contentHeight - grid.height), was + by / 4))
                    if (grid.contentY !== was) carrier.follow(carrier.finger.x, carrier.finger.y + grid.contentY)
                }
            }
            // Where they would go.
            Rectangle {
                visible: panel.gap >= 0
                readonly property int column: panel.gap % panel.columns
                width: 4; height: grid.cellHeight - 32; radius: 2
                color: panel.app.accentColor
                x: Math.max(0, column * grid.cellWidth - 2)
                y: Math.floor(panel.gap / panel.columns) * grid.cellHeight + 4
            }
        }
    }
    // What the finger carries.
    Rectangle {
        visible: carrier.carrying
        x: Math.max(4, Math.min(panel.width - width - 4, grid.x + carrier.finger.x - width / 2))
        y: Math.max(thumbsBar.height + 4, grid.y + carrier.finger.y - height - 24)
        width: 64; height: 84; radius: 8
        color: panel.app.barColor
        border.width: 2; border.color: panel.app.accentColor
        Label {
            anchors.centerIn: parent
            text: panel.count === 1 ? panel.list()[0] + 1 : "×" + panel.count
            font.pixelSize: 22; font.bold: true
            color: panel.app.accentColor
        }
    }

    Rectangle {
        id: bars
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 64 + panel.app.safeBottom
        color: panel.app.barColor
        Row {
            id: plainBar
            readonly property int buttons: 4
            visible: !panel.choosing
            x: panel.app.safeLeft; width: parent.width - panel.app.safeLeft - panel.app.safeRight
            PageButton {
                objectName: "paginas-elegir"
                iconPath: "M4.500 4.500h15v15h-15z M8 12.500l3 3l5.500-6"; label: qsTr("Elegir")
                onClicked: panel.choose([])
            }
            PageButton {
                objectName: "paginas-anadir"
                iconPath: "M12 5v14 M5 12h14"; label: qsTr("Añadir")
                onClicked: sheet.offer("add")
            }
            PageButton {
                objectName: "paginas-numeros"
                iconPath: "M6.500 3.500h11v17h-11z M10 17h4"; label: qsTr("Numerar")
                onClicked: dress.open()
            }
            PageButton {
                objectName: "paginas-mas"
                iconPath: panel.app.icons.sliders; label: qsTr("Más")
                onClicked: sheet.offer("all")
            }
        }
        Row {
            id: chosenBar
            readonly property int buttons: 6
            visible: panel.choosing
            x: panel.app.safeLeft; width: parent.width - panel.app.safeLeft - panel.app.safeRight
            PageButton {
                objectName: "pagina-girar"
                iconPath: panel.app.icons.turn; label: qsTr("Girar")
                onClicked: panel.work.turn(panel.list(), 90)
            }
            PageButton {
                objectName: "pagina-mover"
                iconPath: panel.app.icons.swap; label: qsTr("Mover")
                onClicked: moveTo.open()
            }
            PageButton {
                objectName: "pagina-duplicar"
                iconPath: panel.app.icons.copy; label: qsTr("Duplicar")
                onClicked: panel.work.copy(panel.list())
            }
            PageButton {
                objectName: "pagina-anadir"
                iconPath: "M12 5v14 M5 12h14"; label: qsTr("Añadir")
                onClicked: sheet.offer("add")
            }
            PageButton {
                objectName: "pagina-borrar"
                iconPath: panel.app.icons.trash; label: qsTr("Borrar")
                onClicked: {
                    if (panel.count === panel.app.pageCount) panel.app.tell(qsTr("No se pueden borrar todas las páginas"))
                    else panel.work.remove(panel.list())
                }
            }
            PageButton {
                objectName: "pagina-mas"
                iconPath: panel.app.icons.sliders; label: qsTr("Más")
                onClicked: sheet.offer("chosen")
            }
        }
        BusyIndicator {
            objectName: "paginas-ocupado"
            anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.top; bottomMargin: 24 }
            running: panel.busy; visible: running
        }
    }

    // Everything else, in words: what to add, or what to do with the pages.
    Popup {
        id: sheet
        objectName: "pagesSheet"
        property var rows: []
        property string about
        // After the last one chosen or, without any, after the one being read.
        readonly property int at: panel.count > 0 ? panel.list()[panel.count - 1] + 1 : panel.current + 1
        // Only some that go one after the other: the others take one place.
        function swap(pages) {
            if (pages.length === panel.app.pageCount)
                panel.app.tell(qsTr("No se pueden sustituir todas a la vez: abre el otro PDF"))
            else if (pages[pages.length - 1] - pages[0] !== pages.length - 1)
                panel.app.tell(qsTr("Para sustituirlas, elige páginas seguidas"))
            else { swapPdf.pages = pages; swapPdf.open() }
        }
        function offer(kind) {
            var pages = panel.list()
            if (kind === "add") {
                about = qsTr("Detrás de la página %1").arg(at)
                rows = [["hoja", qsTr("Hoja en blanco"), () => panel.work.addSheet(sheet.at, "blank")],
                        ["rayas", qsTr("Hoja de rayas"), () => panel.work.addSheet(sheet.at, "ruled")],
                        ["cuadros", qsTr("Hoja de cuadros"), () => panel.work.addSheet(sheet.at, "squared")],
                        ["otro", qsTr("Las páginas de otro PDF"), () => otherPdf.open()],
                        ["escanear", qsTr("Hojas de papel, con la cámara"), () => panel.app.scanPaper(sheet.at)],
                        ["imagen", qsTr("Imágenes, una por página"), () => pictures.open()]]
            } else if (kind === "chosen") {
                about = qsTr("Páginas %1").arg(panel.spoken(pages))
                rows = [["sacar", qsTr("Sacarlas a un PDF nuevo"), () => panel.work.extract(pages, qsTr("páginas %1").arg(panel.spoken(pages)))],
                        ["sustituir", qsTr("Sustituirlas por las de otro PDF"), () => sheet.swap(pages)],
                        ["margen", qsTr("Margen al lado, para apuntes"), () => panel.work.addMargin(pages, 0, 5, 0)],
                        ["margen-abajo", qsTr("Margen debajo, para apuntes"), () => panel.work.addMargin(pages, 0, 0, 5)],
                        ["recortar", qsTr("Recortar los bordes blancos"), () => panel.work.crop(pages, false)],
                        ["recortar-mano", qsTr("Recortar a mano"), () => cutting.made().begin(pages)],
                        ["tamano", qsTr("Cambiar el tamaño del papel"), () => sheet.offer("size")],
                        ["entera", qsTr("Quitar el recorte"), () => panel.work.crop(pages, true)],
                        ["partir", qsTr("Partir en dos (libro abierto)"), () => panel.work.splitInTwo(pages)],
                        ["izquierda", qsTr("Girar a la izquierda"), () => panel.work.turn(pages, 270)]]
            } else if (kind === "size") {
                about = qsTr("Lo que hay en la página crece o encoge con ella")
                rows = [["a4", "A4", () => panel.work.resize(pages, "A4")], ["a5", qsTr("A5, la mitad"), () => panel.work.resize(pages, "A5")],
                        ["a3", qsTr("A3, el doble"), () => panel.work.resize(pages, "A3")],
                        ["carta", qsTr("Carta"), () => panel.work.resize(pages, "Carta")]]
                if (pages.length > 1) rows = rows.concat([["primera", qsTr("Como la primera de ellas"), () => panel.work.resize(pages, "first")]])
            } else if (kind === "faces") {
                about = qsTr("Escaneadas en dos veces: primero todas las caras y después todos los dorsos")
                rows = [["dorsos-vuelta", qsTr("Dorsos del último al primero (pila dada la vuelta)"), () => panel.work.interleave(true)],
                        ["dorsos-orden", qsTr("Dorsos del primero al último"), () => panel.work.interleave(false)]]
            } else {
                about = qsTr("Todo el documento")
                rows = [["dividir", qsTr("Dividir en varios PDF"), () => divideBy.open()],
                        ["invertir", qsTr("Poner en orden inverso"), () => panel.work.reverse()],
                        ["intercalar", qsTr("Intercalar caras y dorsos"), () => sheet.offer("faces")],
                        ["blancas", qsTr("Quitar las páginas en blanco"), () => panel.work.removeBlank()]]
            }
            open()
        }
        parent: Overlay.overlay
        modal: true
        x: (panel.app.width - width) / 2
        y: panel.app.height - height
        width: panel.app.sheetWidth
        height: Math.min(implicitHeight, panel.app.height - panel.app.statusBar - 24)
        padding: 8
        bottomPadding: 8 + panel.app.gestureBar
        background: Rectangle { color: panel.app.barColor; radius: 16 }
        contentItem: ListView {
            implicitHeight: contentHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            header: Label {
                width: ListView.view.width
                padding: 12
                text: sheet.about
                wrapMode: Text.Wrap; maximumLineCount: 3; elide: Text.ElideRight
                font.pixelSize: 15
                color: panel.app.mutedColor
            }
            model: sheet.rows
            delegate: ItemDelegate {
                required property var modelData
                objectName: "paginas-" + modelData[0]
                id: sheetRow
                width: ListView.view.width
                height: Math.max(52, rowText.implicitHeight + 20)
                text: modelData[1]
                font.pixelSize: 16
                contentItem: Label {
                    id: rowText
                    text: sheetRow.text
                    font: sheetRow.font
                    wrapMode: Text.WordWrap
                    verticalAlignment: Text.AlignVCenter
                    color: panel.app.inkColor
                }
                onClicked: { sheet.close(); modelData[2]() }
            }
        }
    }
    FileDialog {
        id: otherPdf
        title: qsTr("Elegir un PDF")
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        onAccepted: { working.lockedTried = false; panel.work.addFiles(sheet.at, [selectedFile.toString()], false) }
    }
    FileDialog {
        id: swapPdf
        property var pages: []
        title: qsTr("Elegir un PDF")
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        onAccepted: { working.lockedTried = false; panel.work.swapFor(pages[0], pages[pages.length - 1], selectedFile.toString()) }
    }
    FileDialog {
        id: pictures
        title: qsTr("Elegir una imagen")
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTr("Imágenes (*.jpg *.jpeg *.png *.webp *.heic *.heif *.gif *.bmp)")]
        onAccepted: panel.work.addFiles(sheet.at, selectedFiles.map((one) => one.toString()), true)
    }

    component NumberDialog: AskDialog {
        id: numberDialog
        property alias field: numberField
        property string hint
        property int least: 1
        property int most: 1
        signal given(int number)
        readonly property int typed: /^[0-9]+$/.test(numberField.text.trim()) ? parseInt(numberField.text) : -1
        parent: Overlay.overlay
        modal: true
        x: (panel.app.width - width) / 2
        y: panel.app.statusBar + (panel.app.width > panel.app.height ? 8 : 72)
        width: Math.min(panel.app.width - 48, 360)
        background: Rectangle { color: panel.app.barColor; radius: 16 }
        onOpened: { numberField.text = ""; numberField.forceActiveFocus(); Qt.inputMethod.show() }
        onClosed: Qt.inputMethod.hide()
        function take() { if (typed >= least && typed <= most) { var n = typed; close(); given(n) } }
        contentItem: Column {
            spacing: 8
            TextField {
                id: numberField
                objectName: "paginas-numero"
                width: parent.width
                font.pixelSize: 20
                inputMethodHints: Qt.ImhDigitsOnly
                onAccepted: numberDialog.take()
            }
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                font.pixelSize: 14
                color: panel.app.mutedColor
                text: numberDialog.hint
            }
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                objectName: "paginas-numero-listo"
                text: qsTr("Aceptar"); flat: true; focusPolicy: Qt.NoFocus
                enabled: numberDialog.typed >= numberDialog.least && numberDialog.typed <= numberDialog.most
                onClicked: numberDialog.take()
            }
        }
    }
    NumberDialog {
        id: moveTo
        objectName: "moveTo"
        title: qsTr("¿Detrás de cuál?")
        hint: qsTr("De la 1 a la %1. Con 0, al principio. También puedes dejar el dedo sobre una y llevarla.").arg(panel.app.pageCount)
        least: 0; most: panel.app.pageCount
        onGiven: (number) => { if (!panel.work.move(panel.list(), number)) panel.app.tell(qsTr("Ya están ahí")) }
    }
    NumberDialog {
        id: divideBy
        objectName: "divideBy"
        title: qsTr("Páginas de cada PDF")
        hint: typed > 0 && typed < panel.app.pageCount
              ? qsTr("Saldrán %1 PDF. Este se queda como está.").arg(Math.ceil(panel.app.pageCount / typed))
              : qsTr("Este tiene %1. Se queda como está.").arg(panel.app.pageCount)
        least: 1; most: Math.max(1, panel.app.pageCount - 1)
        onGiven: (number) => panel.work.divide(number)
    }
    Later { id: cutting; CropDialog { app: panel.app; work: panel.work } }
    DressDialog { id: dress; app: panel.app; work: panel.work }
}
