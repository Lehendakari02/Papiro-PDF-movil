import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Escanear: photos of paper turned into the pages of a PDF. Each photo is
// seen as the page it will be; the sheet's edges are found by themselves and
// can be moved with the finger. The work is done in app/escanear.py.
Popup {
    id: scanning
    required property var app
    readonly property var work: app.reader.scan
    readonly property int count: work.pages.length
    property int into: -1        // put in the PDF that is open, before this page (-1: a new PDF)
    property bool edging: false  // moving the corners of the sheet
    property var corners: []     // while they are moved
    property bool good: true     // ...and whether they make a sheet
    readonly property var now: count > 0 && strip.currentIndex >= 0 && strip.currentIndex < count
                               ? work.pages[strip.currentIndex] : null
    readonly property var lookNames: ({ documento: qsTr("Documento"), gris: qsTr("Gris"),
                                        blanco_negro: qsTr("Blanco y negro"), foto: qsTr("Foto sin retocar") })
    objectName: "scanning"
    parent: Overlay.overlay
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    closePolicy: Popup.NoAutoClose
    background: Rectangle { color: scanning.app.night ? "#121316" : "#ecebe6" }

    function begin(at) {
        into = at
        edging = false
        open()
    }
    function goBack() {
        if (edging) edging = false
        else if (nameDialog.opened) nameDialog.close()
        else if (lookMenu.opened) lookMenu.close()
        else if (leaveQuestion.opened) leaveQuestion.close()
        else if (work.making > 0) work.stopMaking()
        else if (count > 0) leaveQuestion.open()
        else leave()
    }
    function leave() { work.forget(); close() }
    function finish() {
        if (into >= 0) work.make("")
        else nameDialog.open()
    }
    onOpened: places.restart()
    onEdgingChanged: { word.hush(); places.restart() }
    onCountChanged: places.restart()
    Timer {
        id: places
        interval: 400
        onTriggered: {
            [closeButton, makeButton, cameraButton, photosButton].concat(Array.from(tools.children), Array.from(edgeBar.children))
                .forEach((one) => { if (one.objectName && one.visible) scanning.app.report(one.objectName, one) })
            for (var i = 0; i < 4; i++) if (scanning.edging && grips.itemAt(i)) scanning.app.report("esquina-hoja-" + i, grips.itemAt(i))
        }
    }
    Connections {
        target: scanning.work
        function onAdded(place) { strip.positionViewAtIndex(place, ListView.Center); strip.currentIndex = place }
        function onFailed(why) {
            word.say(why === "photo" ? qsTr("No se ha podido leer esa foto")
                   : why === "camera" ? qsTr("Este móvil no tiene aplicación de cámara. Elige la foto en «Fotos».")
                   : qsTr("No se ha podido crear el PDF"))
        }
        function onMade(path, pages) {
            var at = scanning.into
            if (at >= 0) {
                scanning.app.reader.pageWork.addScan(at, path, pages)
                scanning.close()  // (its photos go once the pages are in)
                return
            }
            scanning.leave()
            scanning.app.openKept(path)
        }
    }

    // ---- Above. ----
    Rectangle {
        id: bar
        width: parent.width
        height: 56 + scanning.app.statusBar
        color: scanning.app.barColor
        ToolButton {
            id: closeButton
            objectName: "escanear-cerrar"
            anchors { left: parent.left; leftMargin: 4 + scanning.app.safeLeft; bottom: parent.bottom }
            width: 56; height: 56
            contentItem: Item { LineIcon { anchors.centerIn: parent; path: scanning.app.icons.back; colour: scanning.app.inkColor } }
            onClicked: scanning.goBack()
            Accessible.name: qsTr("Volver")
        }
        Label {
            anchors { left: closeButton.right; right: makeButton.left; verticalCenter: closeButton.verticalCenter }
            text: scanning.edging ? qsTr("Bordes de la hoja")
                : scanning.count > 1 ? qsTr("Hoja %1 de %2").arg(strip.currentIndex + 1).arg(scanning.count) : qsTr("Escanear")
            elide: Text.ElideRight
            font.pixelSize: 18
            color: scanning.app.inkColor
        }
        Button {
            id: makeButton
            objectName: "escanear-crear"
            visible: scanning.count > 0 && !scanning.edging
            anchors { right: parent.right; rightMargin: 12 + scanning.app.safeRight; verticalCenter: closeButton.verticalCenter }
            height: 48
            enabled: scanning.work.making === 0 && scanning.work.coming === 0
            flat: true
            Material.foreground: scanning.app.accentColor
            font.capitalization: Font.MixedCase; font.pixelSize: 16
            text: scanning.into >= 0 ? qsTr("Añadir al PDF") : qsTr("Crear PDF")
            onClicked: scanning.finish()
        }
    }

    // ---- Nothing yet. ----
    Column {
        visible: scanning.count === 0
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 420)
        spacing: 12
        BusyIndicator { anchors.horizontalCenter: parent.horizontalCenter; running: visible; visible: scanning.work.coming > 0 }
        Label {
            visible: scanning.work.coming === 0
            width: parent.width
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            font.pixelSize: 17
            color: scanning.app.mutedColor
            text: qsTr("Haz una foto a cada hoja, mejor sobre algo oscuro. Papiro la endereza y la limpia, sin que salga de tu móvil.")
        }
    }

    // ---- The pages, side by side. ----
    ListView {
        id: strip
        objectName: "escaneadas"
        visible: scanning.count > 0 && !scanning.edging
        anchors { top: bar.bottom; bottom: foot.top; left: parent.left; right: parent.right }
        orientation: ListView.Horizontal
        snapMode: ListView.SnapOneItem
        highlightRangeMode: ListView.StrictlyEnforceRange
        highlightMoveDuration: 200
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: width
        // (By number: the list changes whole each time, and the place must stay.)
        model: scanning.count
        delegate: Item {
            id: cell
            required property int index
            readonly property var sheet: scanning.work.pages[index] || null
            width: strip.width; height: strip.height
            Image {
                id: seen
                objectName: "hoja-" + cell.index
                anchors { fill: parent; margins: 12 }
                fillMode: Image.PreserveAspectFit
                asynchronous: true
                cache: false
                sourceSize: Qt.size(1200, 1200)
                source: cell.sheet ? cell.sheet.page || cell.sheet.photo : ""
                opacity: cell.sheet && cell.sheet.page ? 1 : 0.5
            }
            BusyIndicator { anchors.centerIn: parent; running: visible; visible: !cell.sheet || !cell.sheet.page }
        }
    }

    // ---- The sheet's corners, over the photo as it was taken. ----
    Item {
        id: edges
        visible: scanning.edging
        anchors { top: bar.bottom; bottom: foot.top; left: parent.left; right: parent.right; margins: 28 }
        Image {
            id: photo
            anchors.fill: parent
            fillMode: Image.PreserveAspectFit
            asynchronous: true
            sourceSize: Qt.size(1600, 1600)
            source: scanning.edging && scanning.now ? scanning.now.photo : ""
        }
        Item {
            id: area  // the photo itself, without the bands beside it
            anchors.centerIn: parent
            width: photo.paintedWidth; height: photo.paintedHeight
            Canvas {
                id: outline
                anchors.fill: parent
                visible: scanning.corners.length === 4
                readonly property var shape: scanning.corners
                readonly property bool fine: scanning.good
                onShapeChanged: requestPaint()
                onFineChanged: requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    var g = getContext("2d")
                    g.reset()
                    if (shape.length !== 4) return
                    function sides() { for (var i = 0; i < 4; i++) g.lineTo(shape[i][0] * width, shape[i][1] * height); g.closePath() }
                    g.fillStyle = "rgba(0,0,0,0.45)"
                    g.fillRule = Qt.OddEvenFill
                    g.beginPath(); g.rect(0, 0, width, height); g.closePath(); g.moveTo(shape[0][0] * width, shape[0][1] * height); sides(); g.fill()
                    g.beginPath(); sides()
                    g.lineWidth = 2.5
                    g.strokeStyle = fine ? "#8db4e2" : "#e0584f"
                    g.stroke()
                }
            }
            Repeater {
                id: grips
                model: 4
                Item {
                    id: grip
                    required property int index
                    readonly property var spot: scanning.corners[index] || [0, 0]
                    objectName: "esquina-hoja-" + index
                    width: 56; height: 56
                    x: spot[0] * area.width - 28
                    y: spot[1] * area.height - 28
                    Rectangle {
                        anchors.centerIn: parent
                        width: 26; height: 26; radius: 13
                        color: "#553b6ea8"
                        border { width: 3; color: scanning.good ? "#ffffff" : "#e0584f" }
                    }
                    MouseArea {
                        id: hand
                        anchors.fill: parent
                        preventStealing: true
                        property point from
                        property var was
                        onPressed: (mouse) => { from = mapToItem(area, mouse.x, mouse.y); was = grip.spot; loupe.held = grip.index }
                        onPositionChanged: (mouse) => {
                            var to = mapToItem(area, mouse.x, mouse.y), all = scanning.corners.slice()
                            all[grip.index] = [Math.max(0, Math.min(1, was[0] + (to.x - from.x) / area.width)),
                                               Math.max(0, Math.min(1, was[1] + (to.y - from.y) / area.height))]
                            scanning.corners = all
                            scanning.good = scanning.work.fits(all)
                        }
                        onReleased: { loupe.held = -1; places.restart() }
                        onCanceled: loupe.held = -1
                    }
                }
            }
        }
        // What the finger hides, bigger, in the corner away from it.
        Rectangle {
            id: loupe
            property int held: -1
            readonly property var spot: held >= 0 ? scanning.corners[held] : [0, 0]
            readonly property real power: 2.5
            visible: held >= 0
            width: 120; height: 120
            x: spot[0] < 0.5 ? edges.width - width : 0
            y: 0
            color: "black"
            border { width: 2; color: "white" }
            clip: true
            Image {
                source: photo.source
                sourceSize: photo.sourceSize
                asynchronous: true
                width: area.width * loupe.power; height: area.height * loupe.power
                x: loupe.width / 2 - loupe.spot[0] * width
                y: loupe.height / 2 - loupe.spot[1] * height
            }
            Rectangle { anchors.centerIn: parent; width: 22; height: 2; color: "#3b6ea8" }
            Rectangle { anchors.centerIn: parent; width: 2; height: 22; color: "#3b6ea8" }
        }
    }

    // ---- Below: what can be done with this page, and the next photo. ----
    component Tool: ToolButton {
        id: tool
        property string drawing
        width: Math.min(96, tools.width / 4); height: 60
        focusPolicy: Qt.NoFocus
        contentItem: Item {
            LineIcon { anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 2 } path: tool.drawing; colour: scanning.app.inkColor }
            Label {
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                horizontalAlignment: Text.AlignHCenter
                text: tool.text
                elide: Text.ElideRight
                font.pixelSize: 13
                color: scanning.app.inkColor
            }
        }
    }
    component Pill: Button {
        id: pill
        property bool strong: true
        height: 52
        leftPadding: 10; rightPadding: 10
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: !strong ? scanning.app.accentColor : scanning.app.night ? "#121316" : "white"
        background: Rectangle {
            radius: height / 2
            opacity: pill.enabled ? 1 : 0.4
            color: !pill.strong ? "transparent" : pill.down ? Qt.darker(scanning.app.accentColor, 1.15) : scanning.app.accentColor
            border { width: pill.strong ? 0 : 1.5; color: scanning.app.accentColor }
        }
    }
    Rectangle {
        id: foot
        readonly property bool wide: scanning.width > scanning.height
        anchors.bottom: parent.bottom
        width: parent.width
        height: (scanning.edging || scanning.count === 0 || wide ? 72 : 136) + scanning.app.gestureBar
        color: scanning.app.barColor
        Row {
            id: tools
            visible: scanning.count > 0 && !scanning.edging
            y: 6
            width: Math.min(foot.wide ? foot.width / 2 : foot.width, 440) - 16
            x: foot.wide ? scanning.app.safeLeft + 8 : (foot.width - width) / 2
            Tool {
                objectName: "escanear-bordes"
                text: qsTr("Bordes"); drawing: "M7 3v14h14 M3 7h14v14"
                enabled: scanning.now !== null && scanning.now.corners.length === 4
                onClicked: { scanning.corners = scanning.now.corners.map((c) => [c[0], c[1]]); scanning.good = true; scanning.edging = true }
            }
            Tool {
                objectName: "escanear-girar"
                text: qsTr("Girar"); drawing: scanning.app.icons.turn
                onClicked: scanning.work.turn(strip.currentIndex)
            }
            Tool {
                objectName: "escanear-aspecto"
                text: qsTr("Aspecto"); drawing: scanning.app.icons.sliders
                onClicked: lookMenu.open()
            }
            Tool {
                objectName: "escanear-quitar"
                text: qsTr("Quitar"); drawing: scanning.app.icons.trash
                onClicked: { scanning.work.remove(strip.currentIndex); word.say(qsTr("Hoja quitada"), true) }
            }
        }
        Row {
            visible: !scanning.edging
            spacing: 12
            y: foot.wide || scanning.count === 0 ? 10 : 74
            readonly property real room: Math.min(foot.width - 32, foot.wide && scanning.count > 0 ? foot.width / 2 - 32 : 460)
            x: foot.wide && scanning.count > 0 ? foot.width - room - 16 - scanning.app.safeRight : (foot.width - room) / 2
            Pill {
                id: photosButton
                objectName: "escanear-fotos"
                strong: false
                width: (parent.room - 12) * 0.42
                text: qsTr("Fotos")
                enabled: scanning.work.making === 0
                onClicked: pictures.open()
            }
            Pill {
                id: cameraButton
                objectName: "escanear-camara"
                width: (parent.room - 12) * 0.58
                text: scanning.count > 0 ? qsTr("Otra foto") : qsTr("Hacer foto")
                enabled: scanning.work.making === 0
                onClicked: { word.hush(); scanning.work.takePhoto() }
            }
        }
        Row {
            id: edgeBar
            visible: scanning.edging
            spacing: 12
            y: 10
            anchors.horizontalCenter: parent.horizontalCenter
            Pill {
                objectName: "bordes-toda"
                strong: false
                width: Math.min(200, (foot.width - 44) / 2)
                text: qsTr("Toda la foto")
                onClicked: { scanning.corners = [[0, 0], [1, 0], [1, 1], [0, 1]]; scanning.good = true }
            }
            Pill {
                objectName: "bordes-listo"
                width: Math.min(200, (foot.width - 44) / 2)
                text: qsTr("Listo")
                enabled: scanning.good
                onClicked: { scanning.work.setCorners(strip.currentIndex, scanning.corners); scanning.edging = false }
            }
        }
    }

    FileDialog {
        id: pictures
        title: qsTr("Elegir una imagen")
        fileMode: FileDialog.OpenFiles
        nameFilters: [qsTr("Imágenes (*.jpg *.jpeg *.png *.webp *.heic *.heif *.gif *.bmp)")]
        onAccepted: scanning.work.addPhotos(selectedFiles.map((one) => one.toString()))
    }
    Popup {
        id: lookMenu
        objectName: "scanLook"
        parent: Overlay.overlay
        modal: true
        x: (scanning.app.width - width) / 2
        y: scanning.app.height - height
        width: scanning.app.sheetWidth
        padding: 8
        bottomPadding: 8 + scanning.app.gestureBar
        background: Rectangle { color: scanning.app.barColor; radius: 16 }
        contentItem: Column {
            Repeater {
                model: ["documento", "gris", "blanco_negro", "foto"]
                RadioDelegate {
                    required property string modelData
                    objectName: "aspecto-" + modelData
                    width: lookMenu.availableWidth
                    height: 52
                    text: scanning.lookNames[modelData]
                    font.pixelSize: 16
                    checked: scanning.work.look === modelData
                    onClicked: { scanning.work.setLook(modelData); lookMenu.close() }
                }
            }
        }
    }
    component Question: AskDialog {
        parent: Overlay.overlay
        modal: true
        x: (scanning.app.width - width) / 2
        width: Math.min(scanning.app.width - 32, 420)
        background: Rectangle { color: scanning.app.barColor; radius: 16 }
    }
    Question {
        id: nameDialog
        objectName: "scanName"
        y: scanning.app.statusBar + (scanning.app.width > scanning.app.height ? 8 : 56)
        title: qsTr("Nombre del PDF")
        onAboutToShow: field.text = qsTr("Escaneado") + " " + Qt.formatDateTime(new Date(), "yyyy-MM-dd HH.mm")
        onOpened: { field.forceActiveFocus(); field.selectAll(); Qt.inputMethod.show(); placeName.restart() }
        onClosed: Qt.inputMethod.hide()
        Timer { id: placeName; interval: 400; onTriggered: scanning.app.report("escanear-nombre-si", nameYes) }
        contentItem: TextField {
            id: field
            objectName: "escanear-nombre"
            font.pixelSize: 17
            onAccepted: if (nameYes.enabled) nameDialog.accept()
        }
        footer: DialogButtonBox {
            Button { text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            Button {
                id: nameYes
                objectName: "escanear-nombre-si"
                enabled: /[^\s.<>:"\/\\|?*]/.test(field.text)
                text: qsTr("Crear PDF"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: scanning.work.make(field.text)
    }
    Question {
        id: leaveQuestion
        objectName: "scanLeave"
        y: (scanning.app.height - height) / 2
        title: qsTr("¿Descartar lo escaneado?")
        contentItem: Label {
            wrapMode: Text.WordWrap
            font.pixelSize: 16
            color: scanning.app.inkColor
            text: qsTr("Las hojas que has fotografiado aún no están en ningún PDF.")
        }
        footer: DialogButtonBox {
            Button { text: qsTr("Seguir"); flat: true; focusPolicy: Qt.NoFocus; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            Button {
                objectName: "escanear-descartar"
                text: qsTr("Descartar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
        onAccepted: scanning.leave()
    }

    // ---- The PDF being made. ----
    Rectangle {
        visible: scanning.work.making > 0
        anchors.fill: parent
        color: scanning.app.night ? "#e6121316" : "#e6ecebe6"
        MouseArea { anchors.fill: parent }
        Column {
            anchors.centerIn: parent
            width: Math.min(parent.width - 64, 360)
            spacing: 16
            Label {
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: 17
                color: scanning.app.inkColor
                text: qsTr("Creando el PDF…")
            }
            ProgressBar { width: parent.width; from: 0; to: Math.max(1, scanning.work.making); value: scanning.work.pagesDone }
            Button {
                anchors.horizontalCenter: parent.horizontalCenter
                height: 48
                flat: true
                text: qsTr("Cancelar"); font.capitalization: Font.MixedCase
                onClicked: scanning.work.stopMaking()
            }
        }
    }
    // Its own notice: the window's is under this screen.
    Rectangle {
        id: word
        property string text
        property bool undoable: false
        function hush() { wordTimer.stop() }
        function say(what, back) { text = what; undoable = back === true; wordTimer.restart(); scanning.app.reader.log("Aviso: " + what) }
        visible: wordTimer.running
        Timer { id: wordTimer; interval: 5000 }
        anchors { bottom: foot.top; bottomMargin: 12; horizontalCenter: parent.horizontalCenter }
        width: Math.min(parent.width - 24, 560); height: wordLabel.implicitHeight + 28
        radius: 8
        color: scanning.app.night ? "#e3e4e8" : "#323232"
        Label {
            id: wordLabel
            objectName: "escanear-aviso"
            anchors { left: parent.left; right: undo.visible ? undo.left : parent.right; margins: 16; verticalCenter: parent.verticalCenter }
            wrapMode: Text.WordWrap
            font.pixelSize: 15
            text: word.text
            color: scanning.app.night ? "#1f1f1f" : "#f2f2f2"
        }
        Button {
            id: undo
            objectName: "escanear-deshacer"
            visible: word.undoable
            anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
            height: 48
            flat: true
            text: qsTr("Deshacer"); font.capitalization: Font.MixedCase
            Material.foreground: scanning.app.night ? "#3b6ea8" : "#8db4e2"
            onClicked: { word.hush(); var at = scanning.work.bringBack(); if (at >= 0) strip.currentIndex = at }
        }
    }
}
