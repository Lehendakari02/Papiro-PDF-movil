import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs
import QtQuick.Shapes
import QtQuick.Window

// Reading screen, made for fingers (see PLAN.md, M.2):
// - one finger scrolls (with inertia), two fingers zoom around the fingers;
// - a double tap zooms in where it was tapped, another one goes back;
// - a single tap hides or shows the bars, to read with the whole screen;
// - the handle on the right edge jumps through long documents, with a
//   bubble that says the page;
// - the bar at the bottom, where the thumb reaches, has what is used most:
//   Buscar, Índice, Página and Aspecto (white, sepia or night paper);
// - "Abrir" (top left) chooses another PDF; each one opens where it was left.
// Anotar (M.3):
// - a long press on a word selects it, with two handles to take more or
//   less, and a menu: five colours to highlight with one touch, Subrayar,
//   Tachar and Copiar;
// - a touch on something marked or drawn offers to remove it;
// - "Anotar" in the bottom bar: one finger draws, two fingers move and zoom;
//   colour, thickness, eraser, Deshacer, Rehacer. A pen draws always;
// - after each mark, a notice at the bottom with "Deshacer".
// Not losing anything (M.4): Guardar when something is not saved; touching
// the document's name opens its menu: Guardar, Guardar una copia, Compartir, Versiones
// anteriores and the changes set aside with "No guardar".
// The app uses the whole screen, under Android's status bar and gesture
// bar: the top bar grows by the status bar's height (so its colour goes up
// to the edge), the bottom bar by the gesture bar's, and nothing that must
// be touched sits under the system bars.
ApplicationWindow {
    id: window
    required property QtObject reader
    width: 412; height: 915          // a common phone, in dp
    visible: true
    title: reader.name
    // Read from Python once (see `ratio` in the pages): the screen never waits
    // for Python while it draws.
    property int pageCount: reader.pageCount
    property var ratios: reader.ratios()
    readonly property int currentPage: pages.currentPage
    flags: Qt.Window | Qt.ExpandedClientAreaHint | Qt.NoTitleBarBackgroundHint
    // Our own items keep clear of the system bars (see `safe`).
    topPadding: 0; bottomPadding: 0; leftPadding: 0; rightPadding: 0

    // The paper (Aspecto) also gives the bars their colours.
    readonly property string tone: reader.tone
    readonly property bool night: tone === "noche"
    readonly property color paperColor: night ? "#1e2025" : tone === "sepia" ? "#f6ecd4" : "white"
    readonly property color barColor: night ? "#25272c" : tone === "sepia" ? "#f3ead6" : "#f7f5f2"
    readonly property color inkColor: night ? "#e3e4e8" : "#1f1f1f"
    readonly property color mutedColor: night ? "#a3a6ad" : "#5f5f5f"
    readonly property color accentColor: night ? "#8db4e2" : "#3b6ea8"
    color: night ? "#121316" : tone === "sepia" ? "#e3d9c3" : "#e9e6e1"
    Material.theme: night ? Material.Dark : Material.Light
    Material.accent: accentColor
    Material.background: barColor
    Material.foreground: inkColor

    // Zoom 1 = page as wide as the screen.
    property real zoom: 1
    readonly property real minZoom: 1
    readonly property real maxZoom: 6
    readonly property real gap: 8
    property bool barsShown: true
    readonly property int touch: 48   // smallest thing a finger must hit, in dp
    readonly property real dpr: Screen.devicePixelRatio
    readonly property int longestDrawn: 6000  // points high, of a whole page: twice what most need, and what any phone can show at once
    // Space taken by the system bars (status bar, gesture bar, notch).
    readonly property real safeTop: safe.SafeArea.margins.top
    readonly property real safeBottom: safe.SafeArea.margins.bottom
    // On its side, the camera's notch or Android's buttons take one side.
    readonly property real safeLeft: safe.SafeArea.margins.left
    readonly property real safeRight: safe.SafeArea.margins.right
    // The status bar's height, remembered while it is hidden (reading with
    // the whole screen), so the page does not jump when it hides.
    property real statusBar: 0
    property real gestureBar: 0
    onSafeTopChanged: if (safeTop > statusBar) {
        var atStart = pages.contentY <= pages.originY + 1
        var untouched = pages.contentY === restore.left  // left there by restore, not moved since
        statusBar = safeTop
        // Known only once the window is on the screen: the first page must
        // not start under the bar.
        if (atStart && !restore.running && reader.startPage === 0 && reader.startPlace.length === 0) Qt.callLater(pages.positionViewAtBeginning)
        else if (untouched) restore.restart()
    }
    onSafeBottomChanged: if (safeBottom > gestureBar) gestureBar = safeBottom
    // Hiding the bars also hides Android's (swiping from the edge brings them
    // back for a moment), like reading apps do. Only on the phone.
    onBarsShownChanged: if (Qt.platform.os === "android")
        visibility = barsShown ? Window.Windowed : Window.FullScreen
    // Grows each time the view stops moving: pages then draw their sharp piece.
    property int settled: 0
    onToneChanged: settled++
    onSettledChanged: {  // the place is kept once the page stops
        holdPlace()
        savePage.restart()
    }

    // Android's back button (or gesture): first closes the search. main.py
    // (BackKey) takes the Back key whenever backCloses says there is something
    // to close, and then calls goBack(). Open panels close themselves with it
    // (Qt's popups do), so they go first. If Back ever reaches the window, Qt
    // would close it, so that is covered too.
    // Back at the reading screen with changes not saved asks first
    // (Guardar / No guardar / Cancelar), then leaves.
    readonly property bool unsaved: marks.changed || reader.saving
    // Sheets from the bottom: the whole width on a phone held upright, and
    // no wider than a hand's reach (centred) on a tablet or a phone on its side.
    readonly property real sheetWidth: Math.min(window.width, 640)
    // Everything that opens over the page. None closes with Android's Back by
    // itself (seen in the emulator: the app went to the background), so goBack
    // closes them, the one on top first.
    readonly property var panels: {
        var within = (later, name) => later.panel === null ? [] : [later.panel[name]]
        return [colourPanel, passwordDialog, saveQuestion, coverQuestion, asideDialog, versionsDialog, linkQuestion].concat(
            [scanScreen, manyPanel, fieldPanel, fieldTray], within(seriesPanel, "chooser"), within(documents, "question"), within(documents, "blank"), within(stampMenu, "words"), within(stampMenu, "receivedDialog"), within(outlinePanel, "rename"), [documents],
            within(myData, "addMenu"), within(myData, "removeQuestion"),
            [capturing, factsPanel, cleanPanel, linkEditor, conversation, myData, signaturePad, fieldEditor, noteEditor, textEditor, goTo, thumbs, whoseData, stampMenu, docMenu, languageMenu,
             tones, voicePanel, newsPanel, countPanel, layersPanel, recognizePanel, coverFind, sendPanel, convertPanel, comparePanel, translatePanel, filesPanel, printPanel, certificatePanel, signaturesPanel, scalePanel, measuresPanel, formPanel, seriesPanel, toolTray, penColours, pieceLook, results, outlinePanel])
    }
    readonly property var openPanel: {
        for (var i = 0; i < panels.length; i++) if (panels[i].opened) return panels[i]
        return null
    }
    readonly property bool backCloses: openPanel !== null || searching || sel !== null || picked !== null
                                       || drawing || reviewing || signing || editing
                                       || voicing || scrolling || comparing || textOnly.opened || (unsaved && !reader.saving)
    function goBack() {
        if (openPanel !== null) {
            var name = (openPanel.panel || openPanel).objectName
            if (openPanel === textEditor) textEditor.panel.finish()  // what was written stays
            else if (openPanel === scanScreen) scanScreen.panel.goBack()
            else if (openPanel === manyPanel) manyPanel.panel.back()  // a step, not everything
            else if (openPanel === thumbs) thumbs.panel.goBack()  // it has its own panels
            else if (openPanel === documents) documents.panel.goBack()
            else if ((openPanel.panel || openPanel).held === true) return  // at work: it closes when it ends
            else openPanel.close()
            reader.log("Atrás cierra: " + name)
        }
        else if (sel !== null) clearSelection()
        else if (picked !== null) picked = null
        else if (searching) closeSearch()
        else if (corners.length > 0) dropCorners()
        else if (covering) leaveCovering()
        else if (designing && heldField) reader.designer.letGo()
        else if (designing) stopDesigning()
        else if (drawing) stopDrawing()
        else if (reviewing) stopReview()
        else if (certifying) return  // it ends by itself, in a moment
        else if (signing) { if (placing === "certificado") reader.certified.lock(); placing = "" }
        else if (moving) stopMoving()
        else if (editing) stopEditing()
        else if (voicing) reader.reading.stop()
        else if (scrolling) stopScrolling()
        else if (comparing) stopComparing()
        else if (textOnly.opened) textOnly.close()
        else if (marks.changed && autoSaving) {
            saveQuestion.made().leaving = true  // saved by itself, then out
            reader.save()
        }
        else if (marks.changed) saveQuestion.open()
    }
    // "Guardar solo mientras trabajo" (off unless turned on, never for a
    // signed PDF): after a while with no changes, and when the app goes away.
    readonly property bool autoSaving: reader.autoSave && !reader.signed
    property bool quietSave: false  // saved by itself: no "Guardado" notice
    function saveByItself() {
        if (!autoSaving || !marks.changed || reader.saving) return
        quietSave = true
        reader.save()
    }
    Timer {
        id: autoSaveTimer
        interval: window.reader.autoSaveDelay
        onTriggered: window.saveByItself()
    }
    Connections {
        target: window.marks
        function onHistoryChanged() { if (window.autoSaving && window.marks.changed) autoSaveTimer.restart() }
    }
    Connections {
        target: Qt.application
        function onStateChanged() { if (Qt.application.state !== Qt.ApplicationActive) window.saveByItself() }
    }
    onClosing: (close) => {
        if (searching) {
            close.accepted = false
            closeSearch()
        }
    }

    Item { id: safe; anchors.fill: parent }

    // For the emulator test: where a button is, in screen pixels, in the log
    // ("Sitio NAME X Y"), so the test touches it wherever the bars end up.
    function report(name, item) {
        if (!name || !item || !item.visible) return
        var p = item.mapToItem(null, item.width / 2, item.height / 2)
        reader.log("Sitio " + name + " " + Math.round(p.x * dpr) + " " + Math.round(p.y * dpr))
    }
    // Once the PDF is there and nothing moves, what is used most is made
    // ready, one thing at a time: its first touch is not a slow one.
    Timer {
        property int next: 0
        readonly property var often: [docMenu, tones, drawTools, toolTray]
        interval: 700; repeat: true
        running: next < often.length && !pages.moving && !pinch.active
        onTriggered: often[next++].made()
    }
    Timer {
        id: reportBars
        objectName: "reportBars"
        interval: 1500
        onTriggered: {
            var i
            ;[tools, drawTools.row, coverTools.row, compareTools.row, measureTools.row, designTools.row, cornerTools.row, signTools.row,
              editTools.row, moveTools.row, reviewTools.row, voiceTools.row, scrollTools.row, textTools.row].forEach((row) => {
                if (row) Array.from(row.children).forEach((one) => window.report(one.objectName, one))
            })
            window.report("firma-esquina", stampCorner)
            var sheet = window.hasForm ? pages.itemAtIndex(pages.currentPage) : null
            for (i = 0; sheet && i < sheet.children.length; i++)
                if (sheet.children[i].objectName.startsWith("campo-"))
                    window.report(sheet.children[i].objectName, sheet.children[i])
            // A word in the middle of the screen, for a long press.
            var place = window.placeOf(Qt.point(window.width / 2, window.height / 2))
            if (place) {
                var word = window.marks.wordCentre(place.page, place.fx, place.fy)
                var at = word.length ? window.sceneOf(place.page, word[0], word[1]) : null
                if (at) window.reader.log("Sitio palabra " + Math.round(at.x * window.dpr) + " "
                                          + Math.round(at.y * window.dpr))
            }
            window.report("siguiente", next)
            window.report("anterior", previous)
            window.report("listaResultados", resultsButton)
            window.report("volver", backButton)
            window.report("abrir", openButton)
            window.report("documento", nameButton)
            for (i = 0; i < searchOptions.children.length; i++)
                window.report(searchOptions.children[i].objectName, searchOptions.children[i])
        }
    }
    onStatusBarChanged: reportBars.restart()
    onGestureBarChanged: reportBars.restart()
    onSearchingChanged: reportBars.restart()
    Component.onCompleted: {
        reportBars.restart()
        if (reader.welcome) documents.made().greet()
        if (reader.scanHalfway) { scanPaper(-1); reader.scan.goOn() }
        if (reader.startPage > 0 || reader.startPlace.length === 4) restore.start()
        else Qt.callLater(findAtStart)
        if (reader.recovered > 0)
            notice.show(reader.recovered === 1 ? qsTr("Se ha recuperado 1 cambio sin guardar")
                                               : qsTr("Se han recuperado %1 cambios sin guardar").arg(reader.recovered),
                        false)
        if (reader.lostChanges > 0)
            notice.show(qsTr("Algún cambio sin guardar no se ha podido recuperar. Sigue en el menú del documento, en «Cambios que no guardaste»."), false)
    }
    // Back where this document was left (once the pages are laid out). Until
    // then no page is drawn: the first ones would be, only to leave them.
    property bool placed: reader.startPage === 0 && reader.startPlace.length === 0
    Timer {
        id: restore
        interval: 30
        property real left: NaN
        // The exact place and zoom when they were kept; else the page's top.
        onTriggered: {
            var place = window.reader.startPlace
            if (place.length === 4 && place[2] > 1.01) {
                window.zoom = Math.max(window.minZoom, Math.min(window.maxZoom, place[2]))
                pages.forceLayout()
            }
            if (place.length === 4) window.showPlace(place[0], place[1], place[3])
            else window.showPlace(window.reader.startPage)
            window.reader.log("Vuelve a la página " + (window.reader.startPage + 1)
                              + (place.length === 4 ? " (zoom " + window.zoom.toFixed(2) + ")" : ""))
            window.placed = true
            left = pages.contentY
            window.findAtStart()
        }
    }
    Timer {
        id: savePage
        interval: 1000
        onTriggered: window.savePlace()
    }
    // What hides the top of the page: the bar (with the search's options).
    readonly property real topCover: barsShown ? topBar.height : safeTop
    // The inverse of showPlace: the point it puts 30 % down the screen.
    function savePlace() {
        var page = pages.currentPage
        var item = pages.itemAtIndex(page)
        if (!item) { reader.savePage(page); return }
        var covered = topCover
        var fromTop = (pages.contentY + covered + (pages.height - covered) * 0.3 - item.y) / item.height
        var fromLeft = zoom > 1.01 ? (pages.contentX + pages.width * 0.25 - item.x) / item.width : 0
        reader.savePlace(page, Math.max(0, Math.min(1, fromTop)), zoom, Math.max(0, Math.min(1, fromLeft)))
    }

    // Turning the phone (or another size of window) keeps the place read: the
    // pages change size, and the list would stay at the same height, which is
    // another page. The place is noted each time the pages stop.
    property var held: null
    function holdPlace() {
        var page = pages.currentPage
        var item = pages.itemAtIndex(page)
        if (!item || item.height <= 0) return
        var covered = topCover
        held = { page: page, top: (pages.contentY + covered + (pages.height - covered) * 0.3 - item.y) / item.height,
                 left: (pages.contentX + pages.width * 0.25 - item.x) / item.width }
    }
    Timer {
        id: turned
        interval: 0
        onTriggered: {
            var place = window.held
            if (!place || restore.running) return
            pages.forceLayout()
            window.showPlace(place.page, place.top, place.left)
        }
    }
    // Zooms around a point of the view (pinch centre or double tap).
    // The page under the point stays under it: the ListView knows where the
    // pages near the screen are, not the far ones, so the place is taken from
    // that page (scaling contentY alone jumps pages when far from the start).
    function zoomTo(newZoom, cx, cy) {
        newZoom = Math.max(minZoom, Math.min(maxZoom, newZoom))
        var factor = newZoom / zoom
        var contentX = (pages.contentX + cx) * factor - cx
        var contentY = (pages.contentY + cy) * factor - cy
        var index = pages.indexAt(pages.contentX + cx, pages.contentY + cy)
        var item = index >= 0 ? pages.itemAtIndex(index) : null
        var fraction = item ? (pages.contentY + cy - item.y) / item.height : 0
        zoom = newZoom
        pages.forceLayout()
        item = index >= 0 ? pages.itemAtIndex(index) : null
        if (item) contentY = item.y + fraction * item.height - cy
        pages.contentX = clampX(contentX)
        pages.contentY = clampY(contentY)
    }
    function clampX(x) {
        return Math.max(pages.originX, Math.min(x, pages.originX + pages.contentWidth - pages.width))
    }
    function clampY(y) {
        return Math.max(pages.originY, Math.min(y, pages.originY + pages.contentHeight - pages.height))
    }

    // Double tap: a short animation instead of a jump, around the finger.
    property real animatedZoom: 1
    property point zoomCentre
    onAnimatedZoomChanged: if (zoomAnimation.running) zoomTo(animatedZoom, zoomCentre.x, zoomCentre.y)
    NumberAnimation {
        id: zoomAnimation
        target: window; property: "animatedZoom"
        duration: 220; easing.type: Easing.OutCubic
        onFinished: window.reader.log("Doble toque: zoom " + window.zoom.toFixed(2))
    }
    function animateZoomTo(newZoom, cx, cy) {
        zoomCentre = Qt.point(cx, cy)
        animatedZoom = zoom
        zoomAnimation.to = newZoom
        zoomAnimation.restart()
    }

    // Shows a place of a page (from 0 to 1, from its top) below the top bar.
    function showPlace(page, fromTop, fromLeft) {
        pages.positionViewAtIndex(page, ListView.Beginning)
        var item = pages.itemAtIndex(page)
        var covered = topCover
        if (!item) return
        if (fromTop === undefined)
            pages.contentY = clampY(item.y - covered - gap)
        else
            pages.contentY = clampY(item.y + fromTop * item.height - covered - (pages.height - covered) * 0.3)
        if (fromLeft !== undefined && zoom > 1.01)
            pages.contentX = clampX(item.x + fromLeft * item.width - pages.width * 0.25)
        settleTimer.restart()
    }
    function goToPage(page) {
        page = Math.max(0, Math.min(pageCount - 1, page))
        showPlace(page)
        reader.log("Ir a la página " + (page + 1))
    }

    // ---- Anotar (app/anotar.py): marks on the text, drawing, removing. ----
    readonly property QtObject marks: reader.marks
    property var pointWidths: reader.widths()
    property bool marksHidden: false  // «Ocultar anotaciones»: the PDF keeps them
    function hideMarks(hidden) {
        clearSelection()
        picked = null
        marksHidden = hidden
        reader.hideMarks(hidden)
        var copy = {}
        for (var p = 0; p < pageCount; p++) copy[p] = (revisions[p] || 0) + 1
        for (var old in revisions) if (copy[old] === undefined) copy[old] = revisions[old] + 1
        revisions = copy
        settled++
        if (hidden) notice.offer(qsTr("Anotaciones ocultas. Siguen en el PDF."), qsTr("Mostrar"), () => hideMarks(false))
    }
    // How many times each page changed: part of its image's address, so it is
    // drawn again (the old image stays until the new one is ready).
    property var revisions: ({})
    Connections {
        target: window.marks
        function onNotKept() { notice.show(qsTr("No queda sitio en el móvil. Libera espacio y guarda el PDF: lo último que has hecho solo está en la pantalla."), false) }
        function onPageChanged(page) {
            if (window.marksHidden) window.hideMarks(false)  // something was put: it has to be seen
            var copy = Object.assign({}, window.revisions)
            copy[page] = (copy[page] || 0) + 1
            window.revisions = copy
            if (window.picked && window.picked.page === page) heldAgain.restart()
            window.settled++
        }
        // Pages moved, put, taken away or of another size: all of them again,
        // and the reading goes on in the same one, wherever it is now.
        function onPagesChanged(places) {
            var page = pages.currentPage, at = -1
            window.holdPlace()
            var from = window.held
            for (var i = page; i < places.length && at < 0; i++) at = places[i]
            window.clearSelection()
            window.picked = null
            window.ratios = window.reader.ratios()
            window.pointWidths = window.reader.widths()
            window.pageCount = window.reader.pageCount
            var copy = {}
            for (var p = 0; p < window.pageCount; p++) copy[p] = (window.revisions[p] || 0) + 1
            // (Kept growing for pages that are not there now: they may come back.)
            for (var old in window.revisions) if (copy[old] === undefined) copy[old] = window.revisions[old] + 1
            window.revisions = copy
            window.settled++
            pages.forceLayout()
            window.showPlace(Math.max(0, Math.min(window.pageCount - 1, at < 0 ? window.pageCount - 1 : at)),
                             from ? from.top : undefined, from ? from.left : undefined)
            if (window.searching) window.searchAgain()
            window.reader.log("Páginas ahora: " + window.pageCount)
        }
    }
    // (After Deshacer, what is held may be elsewhere, or not be there.)
    Timer { id: heldAgain; interval: 0; onTriggered: if (!pieceFrame.held) window.holdAgain() }
    // Selected text: from (page, start) to (endPage, stop), carets of each
    // page's text; it may cross pages.
    property var sel: null
    property var selRects: ({})      // page -> its rectangles there, as fractions
    property var selFirst: null      // the first rectangle, on sel.page
    property var selLast: null       // the last one, on sel.endPage
    property bool handleHeld: false  // a handle is being dragged
    property var picked: null        // something marked touched: {page, name, kind, rects}
    property bool drawing: false     // "Anotar": one finger draws
    property bool erasing: false     // the eraser, while drawing
    property string penColour: marks.penColors[0]
    property int penWidth: 1         // 0 fine, 1 medium, 2 thick, 3 very thick
    readonly property var penPoints: [1.0, 2.0, 4.0, 8.0]  // as app/anotar.py WIDTHS
    property real penOpacity: 1
    property bool penDashed: false   // the shapes only: a stroke by hand is whole
    property bool penFilled: false
    property string zoneColour: marks.colors[0]
    // What is in hand in "Anotar": the pen or a shape (app.core.drawing).
    property string tool: "pen"
    readonly property var toolKinds: ["pen", "zone", "text", "callout", "arrow", "double_arrow", "elbow", "line", "polyline", "box", "oval",
                                      "triangle", "rhombus", "polygon", "cloud", "brace", "image"]
    readonly property var toolNames: ({
        pen: qsTr("Lápiz"), zone: qsTr("Resaltar"), text: qsTr("Texto"), callout: qsTr("Globo"), arrow: qsTr("Flecha"), double_arrow: qsTr("Doble flecha"), elbow: qsTr("Con codo"),
        line: qsTr("Línea"), polyline: qsTr("Por tramos"), box: qsTr("Recuadro"), oval: qsTr("Óvalo"),
        triangle: qsTr("Triángulo"), rhombus: qsTr("Rombo"), polygon: qsTr("Polígono"), cloud: qsTr("Nube"),
        brace: qsTr("Llave"), image: qsTr("Imagen"),
        distance: qsTr("Distancia"), perimeter: qsTr("Perímetro"), area: qsTr("Superficie") })
    readonly property var toolIcons: ({
        pen: icons.pen, zone: "M3.5 20h17 M6 15.500l8-10l4 3l-8 10H6z M6 15.500l4 3",
        text: "M5 7V5h14v2 M12 5v14 M9 19h6", callout: "M9 4.500h11v8H9z M9 10.500L4 19 M4 14.500V19h4.500", arrow: "M5 19L19 5 M10 5h9v9", double_arrow: "M5 19L19 5 M12 5h7v7 M12 19H5v-7",
        elbow: "M4 6h13v13 M12.5 14.5L17 19l4.5-4.5", line: "M5 19L19 5", polyline: "M4 17l5-9l5 7l6-9",
        box: "M4 6h16v12H4z", oval: "M12 6c5 0 8 2.7 8 6s-3 6-8 6s-8-2.7-8-6s3-6 8-6z", triangle: "M12 5l8.5 14h-17z",
        rhombus: "M12 4l8 8l-8 8l-8-8z", polygon: "M8 5l9 1l3.5 7l-6 6.5l-9-2L4 10z",
        cloud: "M7 18a4 4 0 0 1-.5-8a5.5 5.5 0 0 1 10.6-1a4.5 4.5 0 0 1 .4 9z",
        brace: "M15 4c-3 0-3 1.5-3 4s0 4-3.500 4c3.500 0 3.500 1.500 3.500 4s0 4 3 4", image: "M4 5h16v14H4z M4 16l5-5l4 4l2.500-2.500L20 17 M15.500 8.500h.5" })
    readonly property bool byCorners: ["polyline", "polygon", "perimeter", "area"].indexOf(tool) >= 0
    property var corners: []         // of the shape being put corner by corner, as fractions
    property int cornersPage: -1
    readonly property QtObject pieces: picked !== null && picked.thing !== undefined ? reader.things
                                     : drawing || picked !== null ? reader.pieces : null
    readonly property real barHeight: bottomBar.height
    function takeTool(kind) {
        if (kind === "image") { imagePicker.open(); return }  // chosen, it goes on the page in hand
        dropCorners()
        tool = kind
        erasing = false
        reader.log("Herramienta: " + kind)
        if (byCorners) notice.show(qsTr("Toca cada esquina. Al final, «Terminar»."), false)
        else if (kind === "text") notice.show(qsTr("Toca donde quieras escribir."), false)
        else if (kind === "callout") notice.show(qsTr("Arrastra desde lo que señalas hasta donde irá el texto."), false)
        else if (kind === "zone") notice.show(qsTr("Pasa el dedo por encima. Sirve también en páginas escaneadas."), false)
        else if (kind !== "pen") notice.show(qsTr("Arrastra de un extremo al otro."), false)
        else notice.show(qsTr("Dibuja con un dedo. Con dos, mueve y amplía."), false)
    }
    function dropCorners() { corners = []; cornersPage = -1 }
    function finishCorners() {
        var from = corners, page = cornersPage
        dropCorners()
        if (measuring) putMeasure(page, from)
        else putShape(page, from)
    }
    function putShape(page, points) {
        var closed = ["box", "oval", "triangle", "rhombus", "polygon", "cloud"].indexOf(tool) >= 0
        return reader.pieces.put(page, tool, points, penColour, penPoints[penWidth], penOpacity, penFilled && closed, penDashed)
    }
    // «Texto» and «Globo»: written in the same editor as the text of the page.
    function writeAt(place) {
        edits = reader.edits
        textEditor.made().ask(edits.openNew(place.page, place.fx, place.fy))
    }
    function calloutAt(page, tip, at) {
        edits = reader.edits
        textEditor.made().ask(edits.openCallout(page, tip[0], tip[1], at[0], at[1], penColour, penPoints[penWidth]))
    }
    function writeIn(it) {
        edits = reader.edits
        var own = edits.openBox(it.page, it.name)
        if (own) textEditor.made().ask(own)
    }
    // «Imagen»: in the middle of what is seen, and in the hand, to move it.
    function putImage(url) {
        var at = placeOf(Qt.point(width / 2, (topCover + height - barHeight) / 2))
                 || { page: pages.currentPage, fx: 0.5, fy: 0.5 }
        notice.show(qsTr("Poniendo la imagen…"), false)
        // Never bigger than what is seen of the page: its handles must be there.
        var item = pages.itemAtIndex(at.page)
        reader.putImage(url, at.page, at.fx, at.fy, qsTr("Imagen"), item ? 0.7 * width / item.width : 1,
                        item ? (width > height ? 0.4 : 0.6) * (height - topCover - barHeight) / item.height : 1)
    }
    Connections {
        target: window.reader
        function onImagePut(page, name) {
            if (name === "") { notice.show(qsTr("Esa imagen no se puede leer"), false); return }
            if (page < 0) { window.holdAgain(); notice.show(qsTr("Imagen cambiada")); return }
            if (window.drawing) window.stopDrawing()
            window.hold(page, name)
            notice.show(qsTr("Imagen puesta"))
        }
    }
    function turnPicked() { if (picked && (picked.thing ? reader.things.turn("right") : reader.pieces.turn())) holdAgain() }
    // Something of the page, in the hand: its handles, and what can be done.
    function hold(page, name) { picked = reader.pieces.hold(page, name) }
    function holdAgain() {
        if (!picked) return
        if (picked.thing !== undefined) picked = reader.things.again() || null
        else hold(picked.page, picked.name)
    }
    // A touch on what is held already: a note opens, the rest is let go.
    function touchPicked() {
        var it = picked
        picked = null
        if (it.thing !== undefined) return
        if (it.editable && it.kind === "text_box") writeIn(it)
        else if (it.editable) noteEditor.made().openNote(it)
        else if (it.kind === "note" && it.sayable) conversation.made().ask(it.page, it.name)
    }
    function restylePicked(name, value) {
        if (picked && pieces.restyle(name, value)) holdAgain()
    }
    function duplicatePicked() {
        if (!picked) return
        var page = picked.page, name = reader.pieces.duplicate()
        if (name !== "") { hold(page, name); notice.show(qsTr("Duplicado")) }
    }
    function askColour(now, then) { colourPanel.made().ask(now, then) }
    // Black or white, whichever is seen on a colour.
    function clearOn(colour) {
        var c = Qt.color(colour || "#ffffff")
        return 0.3 * c.r + 0.59 * c.g + 0.11 * c.b > 0.6 ? "#1f1f1f" : "#ffffff"
    }
    readonly property var kindNames: ({ highlight: qsTr("Resaltado"), underline: qsTr("Subrayado"),
                                        strikeout: qsTr("Tachado"), squiggly: qsTr("Ondulado"), ink: qsTr("Dibujo"),
                                        note: qsTr("Nota"), text_box: qsTr("Texto"), picture: qsTr("Imagen") })

    // The page and the place on it (fractions) under a point of the window.
    function placeOf(scenePoint) {
        var p = pages.mapFromItem(null, scenePoint.x, scenePoint.y)
        var index = pages.indexAt(pages.contentX + p.x, pages.contentY + p.y)
        if (index < 0) return null
        var item = pages.itemAtIndex(index)
        if (!item) return null
        var local = item.mapFromItem(null, scenePoint.x, scenePoint.y)
        return { page: index, fx: local.x / item.width, fy: local.y / item.height }
    }
    // The other way: a place of a page in the window (null if not laid out).
    function sceneOf(page, fx, fy) {
        var item = pages.itemAtIndex(page)
        if (!item) return null
        return item.mapToItem(null, fx * item.width, fy * item.height)
    }
    function select(scenePoint) {
        var place = placeOf(scenePoint)
        if (!place) return false
        // On something that can be moved (a note too), it takes it.
        var under = marks.markAt(place.page, place.fx, place.fy)
        if (under && ["highlight", "underline", "strikeout", "squiggly"].indexOf(under.kind) < 0) {
            clearSelection()
            hold(place.page, under.name)
            reader.log("Elegido: " + (kindNames[under.kind] || toolNames[under.kind] || under.kind))
            return true
        }
        var word = marks.wordAt(place.page, place.fx, place.fy)
        picked = null
        if (!word) {
            // Where there is no text, a long press puts a note.
            clearSelection()
            noteEditor.made().openNew(place)
            return true
        }
        setSelection({ page: place.page, start: word.start, endPage: place.page, stop: word.stop })
        reader.log("Seleccionado: «" + selectedText() + "»")
        return true
    }
    function selectedText() {
        return sel ? marks.selectedText(sel.page, sel.start, sel.endPage, sel.stop) : ""
    }
    function setSelection(selection) {
        var rects = {}
        selFirst = null
        selLast = null
        if (selection) {
            for (var page = selection.page; page <= selection.endPage; page++) {
                rects[page] = marks.selectionRects(page, selection.page, selection.start,
                                                   selection.endPage, selection.stop)
                if (rects[page].length && selFirst === null) selFirst = { page: page, r: rects[page][0] }
                if (rects[page].length) selLast = { page: page, r: rects[page][rects[page].length - 1] }
            }
        }
        sel = selection
        selRects = rects
    }
    function clearSelection() { setSelection(null) }
    function markSelection(kind, colour) {
        if (!sel) return
        var s = sel
        clearSelection()
        if (marks.markText(kind, s.page, s.start, s.endPage, s.stop, colour)) notice.show(kindNames[kind])
    }
    function copySelection() {
        if (!sel) return
        marks.copy(sel.page, sel.start, sel.endPage, sel.stop)
        clearSelection()
        notice.show(qsTr("Copiado"), false)
    }
    function linkSelection() {
        if (!sel) return
        var s = sel, now = reader.links.take(s.page, s.start, s.endPage, s.stop)
        clearSelection()
        linkEditor.made().ask(now)
    }
    // A note for the selected text: its icon just after the first line.
    function noteForSelection() {
        if (!sel || !selFirst) return
        var at = { page: selFirst.page, fx: Math.min(selFirst.r[2] + 0.02, 0.97), fy: selFirst.r[1] }
        clearSelection()
        noteEditor.made().openNew(at)
    }
    // A touch on the page: is something marked or drawn there?
    function pick(scenePoint) {
        var place = placeOf(scenePoint)
        var found = place ? marks.markAt(place.page, place.fx, place.fy) : null
        if (!found) return false
        found.page = place.page
        if (found.editable) {  // a note of this program: it opens, to read or change it
            noteEditor.made().openNote(found)
            return true
        }
        if (found.talks && found.kind === "note") {  // what somebody else wrote, and the answers
            conversation.made().ask(place.page, found.name)
            return true
        }
        hold(place.page, found.name)
        reader.log("Elegido: " + (kindNames[found.kind] || toolNames[found.kind] || found.kind))
        return true
    }
    // A touch on a link of the PDF: to its page (with a way back), or out to
    // the browser, saying where before.
    function followLink(scenePoint) {
        var place = placeOf(scenePoint)
        var link = place ? reader.linkAt(place.page, place.fx, place.fy) : null
        if (!link) return false
        if (link.url !== undefined) {
            linkQuestion.made().url = link.url
            linkQuestion.made().place = place
            linkQuestion.open()
            return true
        }
        holdPlace()
        var from = held
        jumpTo(link.page, link.top)
        offerWayBack(from)
        return true
    }
    // A place of a page, near the top of what is seen.
    function jumpTo(page, top) {
        showPlace(page)
        var item = pages.itemAtIndex(page)
        if (item && top > 0.02) pages.contentY = clampY(item.y + top * item.height - topCover - 24)
        reader.log("Ir a la página " + (page + 1))
    }
    function offerWayBack(from) {
        if (!from) return
        notice.offer(qsTr("Página %1").arg(pages.currentPage + 1), qsTr("Volver"), function () {
            window.showPlace(from.page, from.top, from.left)
            window.reader.log("Vuelta a la página " + (from.page + 1))
        })
    }
    function recolorPicked(colour) {
        if (!picked) return
        if (pieces.recolor(colour)) { holdAgain(); notice.show(qsTr("Color cambiado")) }
    }
    function removePicked() {
        if (!picked) return
        var p = picked
        picked = null
        if (p.thing !== undefined) {
            if (reader.things.remove()) notice.show(qsTr("Quitado"))
            return
        }
        if (marks.remove(p.page, p.name)) notice.show(qsTr("Borrado"))
    }
    // ---- Tapar datos: boxes first, taken out all at once with «Tapar» (app/tapar.py). ----
    // The finger draws them as it draws a shape: it is one more tool, with its own bar.
    readonly property bool covering: drawing && tool === "cover"
    property var covers: []          // [page, x0, y0, x1, y1], as fractions
    property bool coverMade: false
    function startCovering() {
        startDrawing()
        tool = "cover"
        covers = []
        coverMade = true
        reader.log("Tapar: sí")
        if (reader.signed) notice.show(qsTr("Este PDF está firmado: si tapas algo, la firma dejará de valer."), false)
        else notice.show(qsTr("Pasa el dedo por lo que quieras tapar. Un toque quita la caja."), false)
    }
    function addCover(page, a, b) {
        var box = [page, Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.max(a[0], b[0]), Math.max(a[1], b[1])]
        covers = covers.concat([box])
        reader.log("Tapar: " + covers.length)
    }
    // Boxes on the screen cover nothing yet: they must not be taken for done.
    function leaveCovering() {
        if (covers.length > 0) { coverQuestion.open(); return }
        stopDrawing()
    }
    Later {
        id: coverQuestion
        AskDialog {
            id: coverQuestionPanel
            objectName: "coverQuestion"
            parent: Overlay.overlay
            modal: true
            x: (window.width - width) / 2; y: (window.height - height) / 2
            width: Math.min(window.width - 32, 420)
            title: qsTr("Aún no se ha tapado")
            background: Rectangle { color: window.barColor; radius: 16 }
            contentItem: Label {
                wrapMode: Text.WordWrap
                font.pixelSize: 16
                color: window.inkColor
                text: qsTr("Las cajas solo están marcadas: lo que hay debajo sigue en el PDF hasta que pulses «Tapar».")
            }
            footer: DialogButtonBox {
                Button {
                    objectName: "tapar-salir"
                    text: qsTr("Salir sin tapar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                    onClicked: window.stopDrawing()
                }
                Button {
                    objectName: "tapar-si"
                    text: qsTr("Tapar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                    onClicked: window.reader.covering.cover(window.covers)
                }
            }
        }
    }
    function uncoverAt(p) {
        var at = placeOf(p)
        if (!at) return
        for (var i = covers.length - 1; i >= 0; i--) {
            var c = covers[i], item = pages.itemAtIndex(c[0])
            var near = item ? 8 / item.width : 0  // a line of text is thin for a finger
            if (c[0] === at.page && at.fx > c[1] - near && at.fx < c[3] + near && at.fy > c[2] - near && at.fy < c[4] + near) {
                covers = covers.filter((_, n) => n !== i)
                reader.log("Tapar: " + covers.length)
                return
            }
        }
    }
    Connections {
        target: window.coverMade ? window.reader.pageWork : null
        function onDone(what, first, count) {
            if (what !== "tapadas") return
            window.covers = []
            notice.show(count === 1 ? qsTr("Tapado 1 sitio. Guarda para que quede borrado en el archivo.")
                                    : qsTr("Tapados %1 sitios. Guarda para que queden borrados en el archivo.").arg(count))
        }
        function onFailed(why) { if (window.covering) notice.show(qsTr("No se ha podido tapar"), false) }
    }
    // ---- Comparar with another version (app/comparar.py): the changes, one by one. ----
    property bool comparing: false
    property int changeNow: 0
    readonly property var changes: comparing ? reader.comparing.changes : []
    readonly property var changeColours: ({ added: "#2e8b57", removed: "#c9433a", changed: "#d9861a" })
    function showChange(i) {
        clearSelection()
        picked = null
        if (!comparing) { stopScrolling(); if (voicing) reader.reading.stop() }
        comparing = true
        if (changes.length === 0) return
        changeNow = (i + changes.length) % changes.length
        var one = changes[changeNow]
        if (one.rects.length) showPlace(one.page, one.rects[0][2], one.rects[0][1])
        else showPlace(one.page)
        reader.log("Cambio " + (changeNow + 1) + " de " + changes.length + ": página " + (one.page + 1))
        // What is not in this version cannot be seen on its page: it is told.
        if (one.gap) notice.show((one.kind === "added" ? qsTr("Aquí la otra tiene: «%1»") : qsTr("Aquí ponía: «%1»"))
                                     .replace("%1", () => cut(one.old || one.new)), false)
        else if (one.kind === "changed") notice.show(qsTr("En la otra versión: «%1»").replace("%1", () => cut(reader.comparing.otherText(changeNow))), false)
        else notice.hush()
        reportBars.restart()
    }
    function cut(text) { return text.length > 90 ? text.slice(0, 90) + "…" : text }
    function stopComparing() {
        comparing = false
        notice.hush()
        reader.comparing.forget()
    }
    function changesOn(page) {
        var found = []
        for (var i = 0; i < changes.length; i++)
            for (var j = 0; j < changes[i].rects.length; j++)
                if (changes[i].rects[j][0] === page)
                    found.push({ r: changes[i].rects[j].slice(1), kind: changes[i].kind, gap: changes[i].gap, now: i === changeNow })
        return found
    }
    Later { id: printPanel; PrintPanel { app: window } }
    Later {
        id: certificatePanel
        CertificatePanel {
            app: window
            onPlace: window.startPlacing("certificado")
            onDone: (path) => window.openKept(path)
        }
    }
    Later { id: signaturesPanel; SignaturesPanel { app: window } }
    Later { id: translatePanel; TranslatePanel { app: window } }
    readonly property bool manyOpened: manyPanel.panel !== null && manyPanel.panel.opened
    Later { id: manyPanel; ManyPanel { app: window } }
    Later { id: comparePanel; ComparePanel { app: window } }
    Later { id: filesPanel; FilesPanel { app: window; onTold: (text) => notice.show(text, false) } }
    // ---- Medir en un plano: distances, perimeters and areas at its scale (app/medir.py). ----
    readonly property bool measuring: drawing && ["distance", "perimeter", "area"].indexOf(tool) >= 0
    property bool knowing: false     // the next distance is only to know the scale
    readonly property string scaleNow: {
        if (!measuring) return ""
        measureTicks
        return reader.measuring.scaleOf(pages.currentPage)
    }
    property int measureTicks: 0
    onMeasuringChanged: reportBars.restart()
    Connections { target: window.measuring ? window.reader.measuring : null; function onChanged() { window.measureTicks++ } }
    Later {
        id: scalePanel
        ScalePanel {
            app: window
            onDone: (put) => { window.measureTicks++; window.toldMeasure(put) }
            onMeasureKnown: {
                if (!window.measuring) window.startMeasuring()
                window.takeMeasure("distance")
                window.knowing = true
                notice.show(qsTr("Arrastra de un extremo al otro de algo que sepas cuánto mide."), false)
            }
        }
    }
    Later {
        id: measuresPanel
        MeasuresPanel {
            app: window
            onTold: (text) => notice.show(text, false)
            onGo: (page, name, top) => { window.jumpTo(page, top); window.hold(page, name) }
        }
    }
    function startMeasuring() {
        startDrawing()
        takeMeasure("distance")
    }
    function takeMeasure(kind) {
        dropCorners()
        knowing = false
        tool = kind
        erasing = false
        seePlan()
        notice.show(kind === "distance" ? qsTr("Arrastra de un extremo al otro. Se pega solo a las líneas del plano.")
                    : kind === "perimeter" ? qsTr("Toca cada esquina del recorrido. Al final, «Terminar».")
                    : qsTr("Toca cada esquina de la habitación. Al final, «Terminar»."), false)
        reader.log("Medir: " + kind)
    }
    function seePlan() {
        var item = pages.itemAtIndex(pages.currentPage)
        if (item) reader.measuring.seenAt(pages.currentPage, item.width / pointWidths[pages.currentPage])
    }
    function putMeasure(page, points) {
        var put = reader.measuring.put(page, knowing ? "known" : tool, points)
        if (!put) return false
        knowing = false
        if (put.ask) scalePanel.made().ask(page)
        else toldMeasure(put)
        return true
    }
    function toldMeasure(put) {
        if (!put) return
        if (put.crossed) notice.show(qsTr("Los lados se cruzan: así la superficie no es fiable."))
        else notice.show(qsTr("Medida: %1").arg(put.text))
    }
    // ---- Crear formulario: fields put, moved and taken away (app/disenar.py). ----
    // One more tool of the finger, as «Tapar datos»: dragging makes a new one,
    // or moves the one in the hand; a touch takes one, or puts one of the usual size.
    readonly property bool designing: drawing && tool === "field"
    property string fieldKind: "text"
    property var draft: null         // while the finger drags: [page, x0, y0, x1, y1]
    readonly property var heldField: designing ? reader.designer.held || null : null
    onHeldFieldChanged: if (designing) reportBars.restart()
    readonly property var fieldKinds: ["text", "check", "radio", "combo", "list", "date", "signature"]
    readonly property var fieldNames: ({ text: qsTr("Texto"), check: qsTr("Casilla"), radio: qsTr("Opción"), combo: qsTr("Desplegable"),
                                         list: qsTr("Lista"), date: qsTr("Fecha"), signature: qsTr("Firma"), button: qsTr("Botón") })
    readonly property var fieldIcons: ({
        text: "M3 7h18v10H3z M7 10v4", check: "M5 5h14v14H5z M8.5 12l2.500 2.500l4.500-5",
        radio: "M12 4a8 8 0 1 0 .01 0z M12 9.500a2.500 2.500 0 1 0 .01 0z", combo: "M3 7h18v10H3z M14 11l2.500 2.500L19 11",
        list: "M4 4h16v16H4z M7.5 8.500h9 M7.5 12h9 M7.5 15.500h9", date: "M4 6h16v14H4z M4 10.500h16 M8.5 3.500v4 M15.500 3.500v4",
        signature: "M3 19h18 M5 15c3-1 7-10 5-11s-3 11 0 11s3-4 4.500-4s0 3.500 2 3.500s1.500-1 2.500-1" })
    function startDesigning() {
        startDrawing()
        tool = "field"
        draft = null
        reader.designer.setNames(Object.assign({ group: qsTr("Pregunta"), choice: qsTr("Opción") }, fieldNames))
        reader.log("Crear formulario: sí")
        if (reader.signed) notice.show(qsTr("Este PDF está firmado: si cambias el formulario, la firma dejará de valer."), false)
        else notice.show(qsTr("Toca donde vaya el campo, o arrastra para hacerlo a medida."), false)
    }
    function stopDesigning() {
        reader.designer.stop()
        reader.designer.letGo()
        stopDrawing()
        reader.log("Crear formulario: no")
    }
    function takeField(kind) {
        fieldKind = kind
        reader.log("Campo: " + kind)
        if (kind === "radio") notice.show(qsTr("Toca una vez por cada opción de la pregunta."), false)
        else notice.show(qsTr("Toca donde vaya el campo, o arrastra para hacerlo a medida."), false)
    }
    function touchDesign(p) {
        var at = placeOf(p), item = at ? pages.itemAtIndex(at.page) : null
        if (!item) return
        var what = reader.designer.tap(at.page, at.fx, at.fy, item.width / pointWidths[at.page], fieldKind)
        reader.log("Formulario, toque: " + (what || "nada"))
    }
    property bool designMade: false
    Connections {
        target: window.designMade ? window.reader.designer : null
        function onFound(count) {
            window.reader.log("Huecos: " + count)
            notice.show(count === 0 ? qsTr("No se ha encontrado ningún hueco. Ponlos con un toque.")
                      : count === 1 ? qsTr("Puesto 1 campo. Repásalo: «Deshacer» lo quita.")
                                    : qsTr("Puestos %1 campos. Repásalos: «Deshacer» los quita.").arg(count), false)
        }
    }
    onDesigningChanged: { if (designing) designMade = true; reportBars.restart() }
    Later { id: fieldTray; FieldTray { app: window } }
    Later { id: fieldPanel; FieldPanel { app: window } }
    onCoveringChanged: { if (!covering) covers = []; reportBars.restart() }
    Later {
        id: coverFind
        CoverFind {
            app: window
            onChosen: (areas, things) => {
                window.covers = window.covers.concat(areas.map((one) => [one[0]].concat(one[1])))
                window.reader.log("Tapar: " + window.covers.length)
                if (areas.length) pages.positionViewAtIndex(areas[0][0], ListView.Contain)
                notice.show(qsTr("Mira las cajas y, si están bien, «Tapar»."), false)
            }
        }
    }
    function startDrawing() {
        stopEditing()
        clearSelection()
        picked = null
        drawing = true
        erasing = false
        tool = "pen"
        notice.show(qsTr("Dibuja con un dedo. Con dos, mueve y amplía."), false)
        reader.log("Anotar: dibujar")
    }
    function stopDrawing() {
        if (corners.length > 1) finishCorners()  // what was being put stays
        dropCorners()
        knowing = false
        drawing = false
        erasing = false
        tool = "pen"
        reader.log("Anotar: listo")
    }
    onDrawingChanged: reportBars.restart()
    onReviewingChanged: reportBars.restart()
    onSigningChanged: { reportBars.restart(); if (signing) stopEditing() }
    onEditingChanged: reportBars.restart()
    onCornersChanged: if (corners.length < 3) reportBars.restart()
    onMovingChanged: reportBars.restart()
    onHasFormChanged: reportBars.restart()

    // ---- Search: as in the desktop program, "articulo" finds "Artículo". ----
    property bool searching: false
    property var hits: []          // [{page, rects, nextRects, before, match, after}]
    property var hitStarts: ({})   // page -> the first of its results in ``hits``
    property int hitIndex: -1
    property int searchNumber: 0
    property bool searchDone: true
    property string lastQuery: ""
    property bool wholeWord: false // «Palabra completa»
    property bool exactText: false // «Tildes y mayúsculas» count
    onWholeWordChanged: searchAgain()
    onExactTextChanged: searchAgain()
    function searchAgain() {
        var query = lastQuery
        lastQuery = ""
        if (searching) runSearch(query)
    }
    property int searchFrom: 0     // the page where the search started
    // Reemplazar: what is found becomes something else, here or everywhere.
    property bool replacing: false
    property int resumeAt: -1      // after changing one, the result to go on with
    function startReplacing() {
        if (!searching) openSearch()
        edits = reader.edits
        replacing = true
        if (lastQuery !== "") newText.forceActiveFocus()
        reader.log("Reemplazar: sí")
        reportReplace.restart()
        if (hitIndex >= 0) Qt.callLater(showHit, hitIndex)  // the bar is taller now
        if (reader.signed)
            notice.show(qsTr("Este PDF está firmado: si cambias su texto, la firma dejará de valer."), false)
    }
    function replaceIn(everywhere) {
        if (changingText || !hits.length) return
        var hit = hits[Math.max(0, hitIndex)]
        // (The new text may have what was looked for: that one is not it.)
        var again = newText.text.toLowerCase().indexOf(lastQuery.trim().toLowerCase()) >= 0
        resumeAt = everywhere ? -1 : Math.max(0, hitIndex) + (again ? 1 : 0)
        Qt.inputMethod.hide()
        edits.replace(lastQuery, newText.text, wholeWord, exactText, everywhere ? -1 : hit.page, everywhere ? [] : hit.rects)
    }

    function openSearch() {
        stopEditing()
        searching = true
        barsShown = true
        searchField.forceActiveFocus()
        Qt.inputMethod.show()
    }
    // From «Buscar en todos»: the same words, in this document from that page on.
    function findHere(words, page) {
        if (page >= 0) showPlace(page)
        stopEditing()
        searching = true
        barsShown = true
        searchField.text = words
        lastQuery = ""
        runSearch(words)
        if (page >= 0) searchFrom = page
    }
    function findAtStart() { if (reader.startSearch !== "") findHere(reader.startSearch, -1) }
    function closeSearch() {
        Qt.inputMethod.hide()
        searchField.text = ""
        runSearch("")
        searching = false
        replacing = false
        newText.text = ""
        pages.forceActiveFocus()
        reader.log("Búsqueda cerrada")
    }
    function runSearch(query) {
        if (query === lastQuery) return
        lastQuery = query
        hitStarts = {}
        hits = []
        hitIndex = -1
        searchFrom = pages.currentPage
        searchDone = query.trim() === ""
        searchNumber = reader.search(query, wholeWord, exactText)
    }
    function showHit(i) {
        if (i < 0 || i >= hits.length) return
        hitIndex = i
        var hit = hits[i], r = hit.rects[0]
        showPlace(hit.page, r[1], r[0])
        reader.log("Resultado " + (i + 1) + " de " + hits.length + ": página " + (hit.page + 1))
    }
    function stepHit(step) {
        if (hits.length) showHit((hitIndex + step + hits.length) % hits.length)
    }
    // The marks of one page: [{r: [x0, y0, x1, y1], current}], fractions of the page.
    function marksOn(page) {
        var marks = []
        var count = hits.length, start = hitStarts[page - 1] !== undefined ? hitStarts[page - 1] : hitStarts[page]
        for (var i = start === undefined ? count : start; i < count; i++) {
            var hit = hits[i], rects = []
            if (hit.page === page) rects = hit.rects
            else if (hit.page === page - 1) rects = hit.nextRects
            else if (hit.page > page) break
            for (var j = 0; j < rects.length; j++)
                marks.push({ r: rects[j], current: i === hitIndex })
        }
        return marks
    }
    Connections {
        target: window.reader
        function onSavedDone(ok, why) {
            if (ok && !window.quietSave) notice.show(qsTr("Guardado"), false)
            else if (!ok) notice.show(qsTr("No se ha podido guardar. Los cambios siguen aquí, no se pierden."), false)
            if (ok && saveQuestion.panel && saveQuestion.panel.leaving) window.reader.leave()
            if (saveQuestion.panel) saveQuestion.panel.leaving = false
            window.quietSave = false
            if (ok && window.autoSaving && window.marks.changed) autoSaveTimer.restart()  // changed while saving
        }
        function onSearchFound(number, found) {
            if (number !== window.searchNumber) return
            var here = -1  // the first one from where the reader was
            for (var i = 0; i < found.length; i++) {
                var page = found[i].page, at = window.hits.length + i
                if (window.hitStarts[page] === undefined) window.hitStarts[page] = at
                if (here < 0 && page >= window.searchFrom) here = at
            }
            window.hits = window.hits.concat(found)
            if (window.resumeAt >= 0) {
                if (window.hits.length > window.resumeAt) { window.showHit(window.resumeAt); window.resumeAt = -1 }
            }
            else if (window.hitIndex < 0 && here >= 0) window.showHit(here)
        }
        function onSearchFinished(number, total) {
            if (number !== window.searchNumber) return
            window.searchDone = true
            window.resumeAt = -1
            if (window.hitIndex < 0 && window.hits.length) window.showHit(0)
        }
    }
    Timer {
        id: typing
        interval: 400
        onTriggered: if (searchField.text.trim().length >= 2) window.runSearch(searchField.text)
    }

    // Waits until scrolling or zooming stops before drawing the sharp pieces.
    Timer {
        id: settleTimer
        interval: 150
        onTriggered: {
            if (pages.moving || pinch.active || zoomAnimation.running) restart()
            else window.settled++
        }
    }

    ListView {
        id: pages
        objectName: "pages"  // for the gesture test
        anchors.fill: parent
        clip: true
        model: window.pageCount
        spacing: window.gap
        cacheBuffer: height
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.HorizontalAndVerticalFlick
        contentWidth: width * window.zoom
        // While drawing, one finger draws: two fingers move (see pinch).
        interactive: !pinch.active && !window.drawing && !drag.active
        // The first page starts below the bar, but scrolls under it; the
        // last one can be scrolled above the bottom bar.
        header: Item { height: topBar.height }
        footer: Item { height: bottomBar.height + window.gap * 2 }
        // The page a third of the way down; in the gap between two pages, the
        // next one (not 0, which made the counter show "1 / 39" for a moment).
        property int currentPage: {
            var x = contentX + width / 2, y = contentY + height / 3
            var found = indexAt(x, y)
            if (found < 0) found = indexAt(x, y + spacing + 1)
            if (found < 0) found = indexAt(x, y - spacing - 1)
            return Math.max(0, found)
        }
        onCurrentPageChanged: savePage.restart()
        onContentXChanged: settleTimer.restart()
        onContentYChanged: settleTimer.restart()
        onWidthChanged: { turned.restart(); settleTimer.restart() }

        delegate: Rectangle {
            id: pageItem
            Accessible.role: Accessible.Graphic
            Accessible.name: qsTr("Página %1").arg(index + 1)
            required property int index
            // Not asked to Python here: while Python draws a page, a call from
            // the screen would wait for it, and the fingers would feel stuck.
            readonly property real ratio: window.ratios[index] || 1.414
            width: pages.width * window.zoom
            height: width * ratio
            color: window.paperColor
            // How wide it is drawn: as the screen. Of a very long one (a web
            // page, a receipt) less, or it alone would fill the phone's memory;
            // what is on the screen is then drawn sharp, as when zoomed in.
            readonly property int drawn: Math.ceil(Math.min(pages.width * window.dpr, window.longestDrawn / ratio))
            readonly property bool blurred: window.zoom > 1.05 || drawn < pages.width * window.dpr * 0.95

            // The whole page, as wide as the screen: always there, drawn once.
            // Zoomed in it looks blurry until the sharp piece arrives.
            Image {
                // Its own property: sourceSize changes when the image arrives,
                // and the address must not follow it (a loop).
                readonly property int pixels: pageItem.drawn
                anchors.fill: parent
                asynchronous: true
                retainWhileLoading: true  // after a mark, the old image until the new one
                sourceSize.width: pixels
                source: !window.placed || pixels < 1 ? "" : "image://pdf/page/" + window.tone + "/" + pageItem.index + "/" + pixels
                    + "/" + (window.revisions[pageItem.index] || 0) + "/" + window.reader.key
                onStatusChanged: if (status === Image.Ready) window.reader.firstPageShown()
            }

            // The sharp piece: only what is on the screen (and a bit around,
            // for small movements), at the real zoom. Two images take turns
            // so the old piece stays until the new one is ready.
            property int front: 0
            function refreshDetail() {
                var tl = pageItem.mapFromItem(pages, 0, 0)
                var w = pageItem.width, h = pageItem.height
                var shown = blurred
                    && tl.x < w && tl.y < h && tl.x + pages.width > 0 && tl.y + pages.height > 0
                if (!shown) {
                    detailA.wanted = ""; detailB.wanted = ""
                    return
                }
                var pixels = Math.round(w * window.dpr)
                var current = front === 0 ? detailA : detailB
                // Already covered by the piece on the screen?
                var vx0 = Math.max(0, tl.x) / w, vy0 = Math.max(0, tl.y) / h
                var vx1 = Math.min(w, tl.x + pages.width) / w, vy1 = Math.min(h, tl.y + pages.height) / h
                var revision = window.revisions[pageItem.index] || 0
                if (current.status === Image.Ready && current.pixels === pixels && current.tone === window.tone
                        && current.revision === revision && current.x0 <= vx0 && current.y0 <= vy0 && current.x1 >= vx1 && current.y1 >= vy1)
                    return
                // A quarter of the screen more on each side.
                var mx = pages.width / 4, my = pages.height / 4
                var next = front === 0 ? detailB : detailA
                next.x0 = Math.max(0, tl.x - mx) / w
                next.y0 = Math.max(0, tl.y - my) / h
                next.x1 = Math.min(w, tl.x + pages.width + mx) / w
                next.y1 = Math.min(h, tl.y + pages.height + my) / h
                next.pixels = pixels
                next.tone = window.tone
                next.revision = revision
                next.wanted = "image://pdf/tile/" + window.tone + "/" + pageItem.index + "/" + pixels + "/"
                    + [next.x0, next.y0, next.x1, next.y1].map(function (v) { return v.toFixed(5) }).join("/")
                    + "/" + revision + "/" + window.reader.key
            }
            Connections {
                target: window
                function onSettledChanged() { pageItem.refreshDetail() }
            }
            Component.onCompleted: if (blurred) settleTimer.restart()

            // The places of a form to fill in, in blue so they are found; what
            // is touched is handled with the page's other touches (fieldAt).
            Repeater {
                model: {
                    if (!window.hasForm || window.designing) return []
                    window.revisions[pageItem.index]
                    return window.reader.forms.fields(pageItem.index).concat(window.reader.forms.signPlaces(pageItem.index))
                }
                delegate: Rectangle {
                    required property var modelData
                    required property int index
                    objectName: "campo-" + pageItem.index + "-" + index
                    x: modelData.rect[0] * pageItem.width; y: modelData.rect[1] * pageItem.height
                    width: (modelData.rect[2] - modelData.rect[0]) * pageItem.width
                    height: (modelData.rect[3] - modelData.rect[1]) * pageItem.height
                    color: window.night ? "#308db4e2" : "#263b6ea8"
                    border.width: 1
                    border.color: window.night ? "#668db4e2" : "#553b6ea8"
                }
            }

            // Editar texto: a frame around each paragraph that can be changed.
            Loader {
                anchors.fill: parent
                active: window.editing && !window.arranging
                sourceComponent: Item {
                    Component.onCompleted: window.edits.ask(pageItem.index)
                    Connections {
                        target: window.edits
                        function onStale(page) { if (page === pageItem.index) window.edits.ask(page) }
                    }
                    Repeater {
                        model: window.frames[pageItem.index] || []
                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            objectName: "parrafo-" + pageItem.index + "-" + index
                            readonly property var written: textEditor.panel ? textEditor.panel.what : null
                            readonly property bool now: written !== null && written.page === pageItem.index && written.index === index
                            x: modelData[0] * pageItem.width - 4; y: modelData[1] * pageItem.height - 2
                            width: (modelData[2] - modelData[0]) * pageItem.width + 8
                            height: (modelData[3] - modelData[1]) * pageItem.height + 4
                            radius: 4
                            color: Qt.alpha(window.accentColor, 0.06)
                            border.width: now ? 2 : 1; border.color: now ? window.accentColor : Qt.alpha(window.accentColor, 0.55)
                        }
                    }
                }
            }

            // Imágenes y líneas: a frame around each picture.
            Loader {
                anchors.fill: parent
                active: window.arranging
                sourceComponent: Item {
                    readonly property int revision: window.revisions[pageItem.index] || 0
                    onRevisionChanged: window.reader.things.ask(pageItem.index)
                    Component.onCompleted: window.reader.things.ask(pageItem.index)
                    Repeater {
                        model: window.pictures[pageItem.index] || []
                        delegate: Rectangle {
                            required property var modelData
                            required property int index
                            objectName: "dibujo-" + pageItem.index + "-" + index
                            visible: window.picked === null
                            x: modelData[0] * pageItem.width; y: modelData[1] * pageItem.height
                            width: (modelData[2] - modelData[0]) * pageItem.width
                            height: (modelData[3] - modelData[1]) * pageItem.height
                            radius: 4
                            color: Qt.alpha(window.accentColor, 0.06)
                            border.width: 1.5; border.color: Qt.alpha(window.accentColor, 0.7)
                        }
                    }
                }
            }

            // Tapar datos: the boxes, still to be done.
            Repeater {
                model: window.covering ? window.covers.filter((c) => c[0] === pageItem.index) : []
                delegate: Rectangle {
                    required property var modelData
                    objectName: "tapar-caja"
                    x: modelData[1] * pageItem.width; y: modelData[2] * pageItem.height
                    width: (modelData[3] - modelData[1]) * pageItem.width; height: (modelData[4] - modelData[2]) * pageItem.height
                    color: "#99000000"
                    border { width: 2; color: "#e0584f" }
                }
            }
            // Crear formulario: every field in its frame, with its name; the
            // one in the hand, with the corners that make it bigger or smaller.
            Loader {
                anchors.fill: parent
                active: window.designing
                sourceComponent: Item {
                    id: designs
                    property var fields: []
                    function look() { fields = window.reader.designer.fields(pageItem.index) }
                    Component.onCompleted: look()
                    Connections { target: window.reader.designer; function onChanged() { designs.look() } }
                    Repeater {
                        model: designs.fields
                        delegate: Rectangle {
                            id: one
                            required property var modelData
                            required property int index
                            readonly property bool mine: modelData.held
                            // It follows the finger while it is dragged.
                            readonly property var box: mine && window.draft !== null && window.draft[5] ? window.draft.slice(1, 5) : modelData.box
                            objectName: "diseno-" + pageItem.index + "-" + index
                            x: box[0] * pageItem.width; y: box[1] * pageItem.height
                            width: (box[2] - box[0]) * pageItem.width; height: (box[3] - box[1]) * pageItem.height
                            color: mine ? "#40e08a3c" : "#263b6ea8"
                            border.width: mine ? 2 : 1
                            border.color: mine ? "#d9731a" : "#3b6ea8"
                            z: mine ? 1 : 0
                            Label {
                                anchors { fill: parent; leftMargin: 4; rightMargin: 2 }
                                visible: parent.width > 44 && parent.height > 11 && one.modelData.kind !== "list"  // a list shows its own
                                         && !one.modelData.filled  // and what it holds would show through
                                verticalAlignment: Text.AlignVCenter
                                elide: Text.ElideRight
                                text: one.modelData.title
                                font.pixelSize: Math.max(9, Math.min(13, parent.height * 0.6))
                                color: "#1d3f66"  // over the paper, white also at night
                            }
                            Repeater {
                                model: one.mine ? 4 : 0
                                Rectangle {
                                    required property int index
                                    readonly property real out: Math.max(one.width, one.height) < 44 ? 14 : 0  // clear of a tiny one
                                    x: (index % 2 ? one.width + out : -out) - 7; y: (index > 1 ? one.height + out : -out) - 7
                                    width: 14; height: 14; radius: 7
                                    color: "white"
                                    border { width: 2; color: "#d9731a" }
                                }
                            }
                        }
                    }
                    Rectangle {  // the new one, while the finger makes it
                        readonly property var at: window.draft !== null && !window.draft[5] && window.draft[0] === pageItem.index ? window.draft : null
                        visible: at !== null
                        x: at ? at[1] * pageItem.width : 0; y: at ? at[2] * pageItem.height : 0
                        width: at ? (at[3] - at[1]) * pageItem.width : 0; height: at ? (at[4] - at[2]) * pageItem.height : 0
                        color: "#40e08a3c"
                        border { width: 2; color: "#d9731a" }
                    }
                }
            }
            // Comparar: what changed; the one being looked at, stronger.
            Repeater {
                model: window.comparing ? window.changesOn(pageItem.index) : []
                delegate: Rectangle {
                    required property var modelData
                    objectName: "cambio"
                    x: modelData.r[0] * pageItem.width - 1; y: modelData.r[1] * pageItem.height - 1
                    width: Math.max(3, (modelData.r[2] - modelData.r[0]) * pageItem.width + 2)
                    height: (modelData.r[3] - modelData.r[1]) * pageItem.height + 2
                    radius: 2
                    color: Qt.alpha(window.changeColours[modelData.kind], modelData.gap ? 0.9 : modelData.now ? 0.5 : 0.25)
                    border { width: modelData.now ? 2 : 0; color: window.changeColours[modelData.kind] }
                }
            }
            // Leer en voz alta: the sentence, and in it the word.
            Repeater {
                model: window.saidRects[pageItem.index] || []
                delegate: Rectangle {
                    required property var modelData
                    objectName: "frase"
                    x: modelData[0] * pageItem.width - 2; y: modelData[1] * pageItem.height - 1
                    width: (modelData[2] - modelData[0]) * pageItem.width + 4
                    height: (modelData[3] - modelData[1]) * pageItem.height + 2
                    radius: 3
                    color: Qt.alpha(window.accentColor, 0.2)
                }
            }
            Repeater {
                model: window.wordRects[pageItem.index] || []
                delegate: Rectangle {
                    required property var modelData
                    objectName: "palabra-leida"
                    x: modelData[0] * pageItem.width - 2; y: modelData[1] * pageItem.height - 1
                    width: (modelData[2] - modelData[0]) * pageItem.width + 4
                    height: (modelData[3] - modelData[1]) * pageItem.height + 2
                    radius: 3
                    color: Qt.alpha(window.accentColor, 0.35)
                }
            }

            // Modo repaso: a cover over each thing highlighted.
            Repeater {
                z: 2
                model: {
                    if (!window.reviewing) return []
                    window.revisions[pageItem.index]  // read again after a change
                    var list = []
                    window.marks.highlights(pageItem.index).forEach(function (mark) {
                        mark.rects.forEach(function (r) { list.push({ name: mark.name, r: r }) })
                    })
                    return list
                }
                delegate: Rectangle {
                    required property var modelData
                    z: 2
                    objectName: "tapado"
                    visible: !window.uncovered[modelData.name]
                    x: modelData.r[0] * pageItem.width - 1; y: modelData.r[1] * pageItem.height - 1
                    width: (modelData.r[2] - modelData.r[0]) * pageItem.width + 2
                    height: (modelData.r[3] - modelData.r[1]) * pageItem.height + 2
                    radius: 3
                    color: window.night ? "#5a6472" : "#8fa3b8"
                }
            }

            component Detail: Image {
                property int turn
                property real x0; property real y0; property real x1; property real y1
                property int pixels
                property string tone
                property int revision
                property string wanted
                // The piece keeps its place on the page while a pinch scales it.
                x: x0 * parent.width; y: y0 * parent.height
                width: (x1 - x0) * parent.width; height: (y1 - y0) * parent.height
                asynchronous: true
                cache: false
                source: wanted
                visible: wanted !== "" && parent.front === turn && status === Image.Ready
                    && tone === window.tone
                onStatusChanged: if (status === Image.Ready && wanted !== "") parent.front = turn
            }
            Detail { id: detailA; turn: 0 }
            Detail { id: detailB; turn: 1 }

            // What the search found on this page; the current one stands out.
            Repeater {
                model: window.marksOn(pageItem.index)
                Rectangle {
                    required property var modelData
                    x: modelData.r[0] * pageItem.width - 2
                    y: modelData.r[1] * pageItem.height - 1
                    width: (modelData.r[2] - modelData.r[0]) * pageItem.width + 4
                    height: (modelData.r[3] - modelData.r[1]) * pageItem.height + 2
                    radius: 3
                    color: modelData.current ? "#f59e0b" : "#fde047"
                    opacity: modelData.current ? 0.55 : 0.45
                    border.width: modelData.current ? 2 : 0
                    border.color: "#c2410c"
                }
            }
            // The selected text, in the system's selection blue.
            Repeater {
                model: window.selRects[pageItem.index] || []
                Rectangle {
                    required property var modelData
                    x: modelData[0] * pageItem.width - 1
                    y: modelData[1] * pageItem.height - 1
                    width: (modelData[2] - modelData[0]) * pageItem.width + 2
                    height: (modelData[3] - modelData[1]) * pageItem.height + 2
                    color: "#3b82f6"
                    opacity: 0.3
                }
            }
            // What was touched to be removed: a dashed frame around it.
            Repeater {
                model: window.picked !== null && !window.picked.movable && window.picked.page === pageItem.index ? window.picked.rects : []
                Shape {
                    id: frame
                    required property var modelData
                    x: modelData[0] * pageItem.width - 4
                    y: modelData[1] * pageItem.height - 4
                    width: (modelData[2] - modelData[0]) * pageItem.width + 8
                    height: (modelData[3] - modelData[1]) * pageItem.height + 8
                    ShapePath {
                        strokeColor: window.accentColor; strokeWidth: 2; fillColor: "#203b82f6"
                        strokeStyle: ShapePath.DashLine; dashPattern: [3, 2]
                        PathRectangle { width: frame.width; height: frame.height; radius: 4 }
                    }
                }
            }
        }

        PinchHandler {
            id: pinch
            target: null
            property real startZoom: 1
            property real endedAt: 0
            property point lastCentre
            onActiveChanged: {
                if (active) lastCentre = centroid.scenePosition
                if (active) startZoom = window.zoom
                else {
                    endedAt = Date.now()
                    window.reader.log("Pellizco: zoom " + window.zoom.toFixed(2))
                    settleTimer.restart()
                }
            }
            // Handlers inside a ListView live in its moving content: the
            // fingers' place on the screen comes from scenePosition.
            onActiveScaleChanged: {
                var c = pages.mapFromItem(null, centroid.scenePosition)
                window.zoomTo(startZoom * activeScale, c.x, c.y)
            }
            // While drawing, the page cannot be moved with one finger: two move it.
            onCentroidChanged: if (active && window.drawing) {
                var c = centroid.scenePosition
                pages.contentX = window.clampX(pages.contentX - (c.x - lastCentre.x))
                pages.contentY = window.clampY(pages.contentY - (c.y - lastCentre.y))
                lastCentre = c
            }
        }

        TapHandler {
            // Qt reports the first tap of a double tap as a single tap too, so a
            // single tap waits a moment (singleTap) in case a second one comes.
            // The last finger of a pinch leaving the screen is not a tap.
            onSingleTapped: (eventPoint) => {
                if (Date.now() - pinch.endedAt <= 600) return
                if (window.drawing) { inkLayer.touched(eventPoint.scenePosition); return }
                singleTap.where = eventPoint.scenePosition
                singleTap.restart()
            }
            // A long press on a word selects it (not while drawing: the finger draws).
            // (In "Editar texto" it takes a paragraph, to move it.)
            onLongPressed: {
                if (window.arranging) window.takeThing(point.scenePosition)
                else if (window.editing) { if (!window.moving) window.takeParagraph(point.scenePosition) }
                else if (!window.drawing && !window.searching && !window.signing) window.select(point.scenePosition)
            }
            onDoubleTapped: (eventPoint) => {
                if (window.drawing) { inkLayer.touched(eventPoint.scenePosition); return }
                singleTap.stop()
                var c = pages.mapFromItem(null, eventPoint.scenePosition)
                window.animateZoomTo(window.zoom > 1.01 ? 1 : 2.5, c.x, c.y)
            }
        }
        Timer {
            id: singleTap
            interval: Qt.styleHints.mouseDoubleClickInterval
            property point where
            onTriggered: {
                // While searching the bars stay: a tap only puts the keyboard away.
                if (window.searching) {
                    Qt.inputMethod.hide()
                    return
                }
                if (window.signing) { stamp.goTo(where); return }
                if (window.editing && where.y >= bottomBar.y) return  // a button that cannot be used now
                if (window.arranging) { window.takeThing(where); return }
                if (window.editing) { if (!window.moving) window.editAt(where); return }
                if (window.reviewing && window.uncover(where)) return
                if (window.voicing && window.readFrom(where)) return
                // A tap lets go of what is selected or touched; on something
                // marked, it offers to remove it.
                if (window.sel !== null || window.picked !== null) {
                    window.clearSelection()
                    window.picked = null
                    return
                }
                if (!window.reviewing && window.pick(where)) return
                if (window.touchField(where)) return
                if (window.followLink(where)) return
                window.barsShown = !window.barsShown
                window.reader.log(window.barsShown ? "Barras: se ven" : "Barras: ocultas")
            }
        }

        onMovingChanged: { if (moving) bubbleTimer.restart(); window.movedAt = Date.now() }
    }

    // ---- Drawing: one finger in "Anotar", a pen always. ----
    // Above the pages: what it does not take (a finger while reading, two
    // fingers while drawing) goes on to them.
    Item {
        id: inkLayer
        objectName: "inkLayer"
        anchors.fill: parent
        property var points: []   // the stroke being drawn, in the window
        property var place: null  // where it started: {page, ...}
        property real lastErase: 0
        readonly property real scale: {
            pages.width; window.zoom
            var item = place ? pages.itemAtIndex(place.page) : null
            return item ? item.width / window.pointWidths[place.page] : pages.width * window.zoom / 595
        }
        property var pressures: []  // how hard a pen pressed at each point
        property bool shape: false  // a shape, not a stroke
        property bool going: false  // a finger or a pen is drawing
        // A touch without moving: a corner, or something of the page to take.
        function touched(p) {
            if (going) return  // it did move, a little: the drawing has it
            if (window.covering) { window.uncoverAt(p); return }
            if (window.designing) { window.touchDesign(p); return }
            if (window.picked !== null) { window.picked = null; return }
            if (window.byCorners && !window.erasing) {
                place = window.placeOf(p)
                shape = true
                notice.hush()
                if (window.measuring && place) {
                    // On the number of another one it takes it: a corner can go anywhere else.
                    var there = window.corners.length === 0 ? window.reader.measuring.numberAt(place.page, place.fx, place.fy) : ""
                    if (there !== "") { window.hold(place.page, there); return }
                    window.reader.measuring.seenAt(place.page, scale)
                }
                addCorner(p)
                window.reader.log("Esquinas: " + window.corners.length)
            } else if (window.erasing) {
                place = null
                follow(p, 0, false)
            } else if (!window.pick(p) && window.tool === "text") {
                notice.hush()
                var at = window.placeOf(p)
                if (at) window.writeAt(at)
            }
        }
        property bool added: false  // this touch put a corner
        // Where a point of the window is on a page, never out of it.
        function onPage(page, p) {
            var item = pages.itemAtIndex(page)
            if (!item) return null
            var local = item.mapFromItem(null, p.x, p.y)
            return [Math.max(0, Math.min(1, local.x / item.width)), Math.max(0, Math.min(1, local.y / item.height))]
        }
        // Measuring, a point goes by itself to the line of the plan near it.
        property var aim: null  // {page, at: [fx, fy, what]}
        property string aimSays: ""
        function settle(page, at) {
            if (!window.measuring || !at) return at
            var to = window.reader.measuring.snap(page, at[0], at[1])
            aim = { page: page, at: to }
            return [to[0], to[1]]
        }
        function settledScene(p) {
            if (!window.measuring || !place) return p
            var at = settle(place.page, onPage(place.page, p))
            return at ? window.sceneOf(place.page, at[0], at[1]) : p
        }
        function sayAim() {
            if (!window.measuring || !aim) { aimSays = ""; return }
            var from = window.byCorners ? window.corners : points.map((p) => onPage(aim.page, p))
            aimSays = from.length > 1 ? window.reader.measuring.live(aim.page, window.knowing ? "known" : window.tool, from) : ""
        }
        readonly property var aimSpot: {
            if (!going || !window.measuring || !aim || pinch.active) return null
            pages.contentX; pages.contentY; window.zoom
            return window.sceneOf(aim.page, aim.at[0], aim.at[1])
        }
        // Corner by corner: a touch puts one, and it goes with the finger.
        function addCorner(p) {
            added = false
            if (window.corners.length === 0) window.cornersPage = place ? place.page : -1
            var at = window.cornersPage >= 0 ? settle(window.cornersPage, onPage(window.cornersPage, p)) : null
            if (!at) return
            window.corners = window.corners.concat([at])
            added = true
        }
        function takeCornerAway() {
            window.corners = window.corners.slice(0, -1)
            if (window.corners.length === 0) window.cornersPage = -1
        }
        // The lines of what is being drawn, in the window.
        readonly property var lines: {
            pages.contentX; pages.contentY; window.zoom
            if (window.corners.length > 0) {
                var seen = window.corners.map(function (c) { return window.sceneOf(window.cornersPage, c[0], c[1]) })
                if (seen.indexOf(null) >= 0) return []
                if ((window.tool === "polygon" || window.tool === "area") && seen.length > 2) seen.push(seen[0])
                return [seen]
            }
            if (points.length < 2 || window.designing) return []
            if (!shape || window.byCorners) return [points]
            if (window.tool === "text") return []
            if (window.measuring) return [points]
            var a = points[0], b = points[points.length - 1]
            return window.reader.pieces.outline(window.covering ? "zone" : window.tool, a.x, a.y, b.x, b.y, window.penPoints[window.penWidth], scale)
                .map(function (line) { return line.map(function (p) { return Qt.point(p[0], p[1]) }) })
        }
        function begin(p) {
            window.clearSelection()
            window.picked = null
            place = window.placeOf(p)
            points = window.erasing ? [] : [p]
            shape = window.tool !== "pen" && !window.erasing && window.drawing
            aim = null
            aimSays = ""
            if (window.measuring && place) {
                window.reader.measuring.seenAt(place.page, scale)
                if (!window.byCorners) points = [settledScene(p)]
            }
            if (window.designing) {
                window.draft = null
                var where = place ? onPage(place.page, p) : null
                grabbed = where ? window.reader.designer.press(place.page, where[0], where[1], scale, window.fieldKind) : ""
            }
            if (shape && window.byCorners) addCorner(p)
            pressures = []
            notice.hush()
            going = true
            clearInk.stop()
        }
        property string grabbed: ""  // Crear formulario: what the finger has
        function dragField(p) {
            points = [points[0], p]
            // A finger on its way to a touch moves a little.
            if (!grabbed || !place || window.draft === null && Math.hypot(p.x - points[0].x, p.y - points[0].y) < 8) return
            var at = onPage(place.page, p)
            var box = at ? window.reader.designer.follow(at[0], at[1]) : []
            if (box.length) window.draft = [place.page].concat(box, [grabbed !== "new"])
        }
        function dropField(cancelled) {
            var dragged = window.draft !== null, p = points[0]
            points = []
            if (cancelled) window.draft = null
            else if (!dragged) { if (p) window.touchDesign(p) }
            else {
                var done = window.reader.designer.drop()
                window.draft = null
                window.reader.log("Formulario, " + (grabbed || "nada") + ": " + (done ? "sí" : "no"))
            }
        }
        function follow(p, pressure, felt) {
            if (window.designing) { dragField(p); return }
            if (window.erasing) {
                if (Date.now() - lastErase < 60) return
                lastErase = Date.now()
                var under = window.placeOf(p)
                var found = under ? window.marks.markAt(under.page, under.fx, under.fy) : null
                if (found) window.marks.remove(under.page, found.name)
                return
            }
            if (shape) {
                if (window.byCorners && added) {
                    var at = settle(window.cornersPage, onPage(window.cornersPage, p))
                    if (at) window.corners = window.corners.slice(0, -1).concat([at])
                }
                points = [points[0], window.byCorners ? p : settledScene(p)]
                sayAim()
                return
            }
            var copy = points.slice()
            copy.push(p)
            if (felt) {
                var pressed = pressures.slice()
                while (pressed.length < copy.length) pressed.push(pressure)
                pressures = pressed
            }
            points = copy
        }
        // The finger, only in "Anotar".
        DragHandler {
            id: pen
            target: null
            dragThreshold: 0
            maximumPointCount: 1
            enabled: window.drawing && !pieceFrame.held
            acceptedDevices: PointerDevice.TouchScreen | PointerDevice.Mouse
            onActiveChanged: {
                if (active) {
                    inkLayer.begin(centroid.scenePressPosition)  // where it went down, not where it is seen moving
                    inkLayer.follow(centroid.scenePosition, 0, false)
                }
                // A second finger turns it into a pinch: then nothing is drawn.
                else commit.restart()
            }
            onCentroidChanged: if (active) inkLayer.follow(centroid.scenePosition, 0, false)
        }
        // A pen draws always, and how hard it presses makes the line thicker.
        DragHandler {
            id: stylus
            target: null
            dragThreshold: 0
            acceptedDevices: PointerDevice.Stylus
            onActiveChanged: {
                if (active) {
                    inkLayer.begin(centroid.scenePressPosition)
                    inkLayer.pressures = [centroid.pressure]
                    inkLayer.follow(centroid.scenePosition, centroid.pressure, true)
                } else commit.restart()
            }
            onCentroidChanged: if (active) inkLayer.follow(centroid.scenePosition, centroid.pressure, true)
        }
        Timer {
            id: commit
            interval: 80
            onTriggered: {
                var points = inkLayer.points
                inkLayer.going = false
                if (window.erasing) return
                if (window.designing) { inkLayer.dropField(pinch.active || Date.now() - pinch.endedAt < 300); return }
                if (inkLayer.shape && window.byCorners) {
                    inkLayer.points = []
                    if (inkLayer.added && (pinch.active || Date.now() - pinch.endedAt < 300)) inkLayer.takeCornerAway()
                    else window.reader.log("Esquinas: " + window.corners.length)
                    return
                }
                // Not moved: a touch. On something of the page, it takes it.
                var far = points.some(function (p) { return Math.hypot(p.x - points[0].x, p.y - points[0].y) > 6 })
                if (points.length && !far && !pinch.active && Date.now() - pinch.endedAt >= 300) {
                    var touched = points[0]
                    inkLayer.points = []
                    if (window.covering) { window.uncoverAt(touched); return }
                    if (!window.pick(touched) && window.tool === "text" && inkLayer.place) window.writeAt(inkLayer.place)
                    return
                }
                if (pinch.active || Date.now() - pinch.endedAt < 300 || points.length < 2 || !inkLayer.place) {
                    inkLayer.points = []
                    return
                }
                var page = inkLayer.place.page
                var item = pages.itemAtIndex(page)
                if (!item) { inkLayer.points = []; return }
                var fractions = points.map(function (p) { return inkLayer.onPage(page, p) })
                if (inkLayer.shape) {
                    var first = fractions[0], last = fractions[fractions.length - 1]
                    if (window.covering) { inkLayer.points = []; window.addCover(page, first, last); return }
                    if (window.tool === "text") { inkLayer.points = []; window.writeAt(inkLayer.place) }
                    else if (window.tool === "callout") { inkLayer.points = []; window.calloutAt(page, first, last) }
                    else if (window.tool === "zone") {
                        if (!window.reader.pieces.markZone(page, first[0], first[1], last[0], last[1], window.zoneColour))
                            inkLayer.points = []
                    } else if (window.measuring) { if (!window.putMeasure(page, fractions)) inkLayer.points = [] }
                    else if (window.putShape(page, fractions) === "") inkLayer.points = []
                    clearInk.restart()
                    return
                }
                var pressures = inkLayer.pressures.length === points.length ? inkLayer.pressures : []
                window.marks.draw(page, fractions, window.penColour, window.penWidth, pressures, window.penOpacity)
                clearInk.restart()  // the page shows it once drawn again
            }
        }
        Timer { id: clearInk; interval: 600; onTriggered: inkLayer.points = [] }
        Shape {
            anchors.fill: parent
            visible: inkLayer.lines.length > 0
            opacity: window.measuring ? 1 : window.penOpacity
            preferredRendererType: Shape.CurveRenderer
            ShapePath {
                readonly property bool zone: inkLayer.shape && window.tool === "zone"
                strokeColor: zone ? "transparent" : window.measuring ? "#d92626" : window.penColour
                strokeWidth: zone || window.covering ? 1 : window.measuring ? 2 : Math.max(1, window.penPoints[window.penWidth] * inkLayer.scale)
                fillColor: zone ? Qt.alpha(window.zoneColour, 0.45) : window.covering ? "#99000000" : "transparent"
                capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
                strokeStyle: inkLayer.shape && window.penDashed && !window.measuring ? ShapePath.DashLine : ShapePath.SolidLine
                dashPattern: [3, 2]
                PathMultiline { paths: inkLayer.lines }
            }
        }
        // The corners put so far, to see where they are.
        Repeater {
            model: window.corners.length
            delegate: Rectangle {
                required property int index
                readonly property var at: {
                    pages.contentX; pages.contentY; window.zoom
                    var c = window.corners[index]
                    return c ? window.sceneOf(window.cornersPage, c[0], c[1]) : null
                }
                visible: at !== null
                x: at ? at.x - 7 : 0; y: at ? at.y - 7 : 0
                width: 14; height: 14; radius: 7
                color: "white"
                border.width: 2; border.color: window.accentColor
            }
        }
    }

    // What is held of the page: its frame and its handles.
    PieceFrame { id: pieceFrame; app: window; pages: pages }
    Loupe {
        app: window; pages: pages
        readonly property bool corner: pieceFrame.held && pieceFrame.now.measure !== undefined && pieceFrame.gripped >= 0 && pieceFrame.gripped < pieceFrame.now.handles.length
        readonly property var at: corner ? pieceFrame.now.handles[pieceFrame.gripped] : null
        spot: corner ? window.sceneOf(pieceFrame.piece.page, at[0], at[1]) : inkLayer.aimSpot
        stuck: corner ? false : inkLayer.aim !== null && inkLayer.aim.at[2] !== ""
        text: corner ? pieceFrame.now.measure : inkLayer.aimSays
    }

    component Icon: LineIcon { colour: window.inkColor }
    readonly property var icons: ({
        search: "M10.5 4a6.5 6.5 0 1 1 0 13a6.5 6.5 0 1 1 0-13z M15.3 15.3L20 20",
        outline: "M4 6.5h1.5 M8.5 6.5H20 M4 12h1.5 M8.5 12H20 M4 17.5h1.5 M8.5 17.5H20",
        page: "M6.5 3.5h7l4 4v13h-11z M13.5 3.5v4h4 M9.5 12.5h5 M9.5 16h5",
        book: "M12 6.5c-2-1.500-5-2-8-1.500v13c3-.5 6 0 8 1.500c2-1.500 5-2 8-1.500v-13c-3-.5-6 0-8 1.500z M12 6.5v13",
        play: "M8 5.5l10.500 6.500l-10.500 6.500z",
        pause: "M8.5 5.5v13 M15.5 5.5v13",
        before: "M18 6l-8 6l8 6z M6.5 6v12",
        after: "M6 6l8 6l-8 6z M17.5 6v12",
        voice: "M4 10v4h3.500l4.500 4V6l-4.500 4z M15.500 9a4 4 0 0 1 0 6 M18 6.500a8 8 0 0 1 0 11",
        lines: "M4 6h16 M4 10h16 M4 14h16 M4 18h9",
        less: "M5 12h14",
        more: "M12 5v14 M5 12h14",
        tone: "M12 4a8 8 0 1 1 0 16a8 8 0 1 1 0-16z",
        toneFill: "M12 4a8 8 0 0 1 0 16z",
        back: "M19 12H5 M11 6l-6 6l6 6",
        open: "M3.5 6.5h6l2 2h9v10.5h-17z",
        close: "M6 6l12 12 M18 6L6 18",
        up: "M6 15l6-6l6 6",
        down: "M6 9l6 6l6-6",
        pen: "M4 20l1-4.5L16 4.5l3.5 3.5L8.5 19z M14 7l3.5 3.5",
        eraser: "M8 20h12 M4.5 15.5l9-9l5 5l-8.5 8.5H8.5z M9 11l5 5",
        undo: "M9 8H15a5 5 0 0 1 0 10H8 M9 4L5 8l4 4",
        redo: "M15 8H9a5 5 0 0 0 0 10h7 M15 4l4 4l-4 4",
        ruler: "M3 8.500h18v7H3z M7 8.500v3 M11 8.500v4 M15 8.500v3 M19 8.500v2",
        scale: "M4 4v16h16 M4 20L18 6 M13 6h5v5",
        done: "M5 12.5l4.5 4.5L19 7.5",
        sliders: "M4 7h8 M16 7h4 M14 5v4 M4 12h3 M11 12h9 M9 10v4 M4 17h9 M17 17h3 M15 15v4",
        translate: "M3.500 6h10 M8.500 4v2 M11.500 6c-.8 4-3.500 7-7.500 8.500 M6 9c1 2.500 3 4.500 6 5.500 M12 20l4.250-10l4.250 10 M13.500 16.800h5.500",
        copy: "M9 9h11v11H9z M15 9V4H4v11h5",
        note: "M4 4.5h16v11.500h-9l-4 4v-4H4z",
        link: "M10 14a4 4 0 0 0 5.700 0l3-3a4 4 0 0 0-5.700-5.700l-1 1 M14 10a4 4 0 0 0-5.700 0l-3 3a4 4 0 0 0 5.700 5.700l1-1",
        camera: "M4 8h4l1.500-2.500h5L16 8h4v11H4z M12 10a3.200 3.200 0 1 1 0 6.400a3.200 3.200 0 1 1 0-6.400z",
        turn: "M19 12a7 7 0 1 1-2.500-5.400 M17 3v4h-4",
        swap: "M4 8.5h14 M14.5 5l3.5 3.5l-3.5 3.5 M20 15.5H6 M9.5 12l-3.5 3.5l3.5 3.5",
        crop: "M7 3v14h14 M3 7h14v14",
        aim: "M12 21c4-5 6.500-8 6.500-11a6.500 6.500 0 0 0-13 0c0 3 2.500 6 6.500 11z M12 7.700a2.300 2.300 0 1 1 0 4.600a2.300 2.300 0 1 1 0-4.600z",
        outward: "M20 5H9 M20 19H9 M20 12H4 M8 8l-4 4l4 4",
        inward: "M20 5H4 M20 19H4 M4 12h12 M12 8l4 4l-4 4",
        mirror: "M12 4v16 M9 7l-5.500 10H9z M15 7l5.500 10H15z",
        front: "M4 4h10v10H4z M17 9h3v11H9v-3",
        behind: "M10 10h10v10H10z M7 15H4V4h11v3",
        grid: "M4.5 4.5h6v6h-6z M13.5 4.5h6v6h-6z M4.5 13.5h6v6h-6z M13.5 13.5h6v6h-6z",
        trash: "M4.5 7h15 M9.5 7V4.5h5V7 M6.5 7l1 13h9l1-13 M10.5 11v5.5 M13.5 11v5.5"
    })

    // A button of the bottom bar: icon and word, the whole height for the thumb.
    component BarButton: ToolButton {
        id: barButton
        property string iconPath
        property string iconFill: ""
        property string label
        property bool on: false  // a tool that stays chosen (the eraser)
        Accessible.name: label
        width: parent.width / parent.buttons
        height: 64
        Rectangle {
            visible: barButton.on
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 4 }
            width: 56; height: 32; radius: 16
            color: window.accentColor
            opacity: 0.25
        }
        contentItem: Item {
            Icon {
                anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                path: barButton.iconPath; filled: barButton.iconFill
            }
            Label {
                // The whole width of the button, beyond its padding.
                anchors { left: parent.left; right: parent.right; bottom: parent.bottom; bottomMargin: 8
                          leftMargin: 1 - barButton.leftPadding; rightMargin: 1 - barButton.rightPadding }
                text: barButton.label
                horizontalAlignment: Text.AlignHCenter
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 8
                font.pixelSize: 13
                color: window.inkColor
            }
        }
    }
    component IconButton: ToolButton {
        id: iconButton
        property string iconPath
        width: window.touch + 8; height: window.touch + 8
        contentItem: Item { Icon { anchors.centerIn: parent; path: iconButton.iconPath } }
    }

    Item { id: textHolder; anchors.fill: parent }  // «Solo el texto»: over the pages, under the bars

    // Top bar: name and page (or the search box). Slides away with a single
    // tap. Its colour goes up under the status bar; the text stays below it.
    Rectangle {
        id: topBar
        width: parent.width
        // While searching, one more row: how to search.
        readonly property real extra: !window.searching ? 0 : window.touch + (window.replacing ? 56 : 0)
        height: 56 + window.statusBar + extra
        y: window.barsShown ? 0 : -height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        color: window.barColor
        Item {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                      leftMargin: window.safeLeft; rightMargin: window.safeRight; bottomMargin: topBar.extra }
            height: 56
            visible: !window.searching
            IconButton {
                id: openButton
                objectName: "abrir"
                anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.open
                onClicked: documents.open()
                Accessible.name: qsTr("Tus documentos")
            }
            // The document's name: touching it opens the document's menu.
            ItemDelegate {
                id: nameButton
                objectName: "documento"
                anchors { left: openButton.right; right: saveButton.visible ? saveButton.left : pageButton.left
                          rightMargin: 4; verticalCenter: parent.verticalCenter }
                height: window.touch + 8
                leftPadding: 4
                text: window.reader.name
                font.pixelSize: 18
                Material.foreground: window.inkColor
                contentItem: Label {
                    text: nameButton.text
                    font: nameButton.font
                    elide: Text.ElideRight
                    color: window.inkColor
                    verticalAlignment: Text.AlignVCenter
                }
                background: Item {}
                onClicked: docMenu.open()
                Accessible.name: qsTr("Documento: %1").arg(window.reader.name)
            }
            // Guardar: only while there is something to save. The changes are
            // never lost meanwhile (the journal), but the PDF only changes here.
            ToolButton {
                id: saveButton
                objectName: "guardar"
                anchors { right: pageButton.left; verticalCenter: parent.verticalCenter }
                height: window.touch + 8
                visible: window.unsaved
                enabled: !window.reader.saving
                text: window.reader.saving ? qsTr("Guardando…") : qsTr("Guardar")
                font.pixelSize: 16
                font.capitalization: Font.MixedCase
                Material.foreground: Material.accent
                onClicked: window.reader.save()
                onVisibleChanged: if (visible) reportSave.restart()
                Timer { id: reportSave; interval: 300; onTriggered: window.report("guardar", saveButton) }
            }
            // The page number; touching it asks which page to go to.
            ToolButton {
                id: pageButton
                objectName: "pageButton"
                anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                height: window.touch + 8
                text: (pages.currentPage + 1) + " / " + window.pageCount
                font.pixelSize: 16
                font.capitalization: Font.MixedCase
                Material.foreground: window.mutedColor
                onClicked: goTo.open()
            }
        }
        Item {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                      leftMargin: window.safeLeft; rightMargin: window.safeRight; bottomMargin: topBar.extra }
            height: 56
            visible: window.searching
            IconButton {
                id: backButton
                objectName: "volver"
                Accessible.name: qsTr("Cerrar la búsqueda")
                anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.back
                onClicked: window.closeSearch()
            }
            TextField {
                id: searchField
                objectName: "searchField"
                anchors { left: backButton.right; right: clearButton.left; verticalCenter: parent.verticalCenter }
                // Not placeholderText: Material floats it above, out of the bar.
                Accessible.name: hint.text
                Label {
                    id: hint
                    x: parent.leftPadding
                    width: parent.width - x
                    anchors.verticalCenter: parent.verticalCenter
                    visible: parent.text === "" && parent.preeditText === ""
                    text: qsTr("Buscar en el documento")
                    font.pixelSize: 18
                    fontSizeMode: Text.HorizontalFit; minimumPixelSize: 13
                    color: window.mutedColor
                }
                font.pixelSize: 18
                color: window.inkColor
                // What is typed is what is searched: no suggestions or corrections.
                inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                background: null
                onTextEdited: typing.restart()
                onAccepted: {
                    typing.stop()
                    window.runSearch(text)
                    Qt.inputMethod.hide()
                }
            }
            IconButton {
                id: clearButton
                Accessible.name: qsTr("Borrar lo escrito")
                anchors { right: parent.right; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.close
                visible: searchField.text !== ""
                onClicked: {
                    searchField.text = ""
                    window.runSearch("")
                    searchField.forceActiveFocus()
                }
            }
        }
    }

    component SearchOption: ToolButton {
        id: option
        checkable: true
        height: window.touch
        leftPadding: 12; rightPadding: 12
        contentItem: Label {
            text: (option.checked ? "✓ " : "") + option.text
            font.pixelSize: 14
            color: option.checked ? window.accentColor : window.mutedColor
            verticalAlignment: Text.AlignVCenter
        }
        background: Item {
            Rectangle {
                anchors { fill: parent; topMargin: 7; bottomMargin: 7; leftMargin: 2; rightMargin: 2 }
                radius: height / 2
                color: option.checked ? Qt.alpha(window.accentColor, 0.15) : "transparent"
                border.width: 1
                border.color: option.checked ? window.accentColor : Qt.alpha(window.mutedColor, 0.5)
            }
        }
    }
    // Reemplazar: what to write instead, in this place or in all.
    Item {
        parent: topBar
        visible: window.searching && window.replacing
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom
                  leftMargin: window.safeLeft + 12; rightMargin: window.safeRight + 4; bottomMargin: window.touch }
        height: 56
        TextField {
            id: newText
            objectName: "texto-nuevo"
            anchors { left: parent.left; right: replaceOne.left; rightMargin: 4; verticalCenter: parent.verticalCenter }
            height: 46
            topPadding: 0; bottomPadding: 0; leftPadding: 10
            verticalAlignment: TextInput.AlignVCenter
            font.pixelSize: 17
            color: window.inkColor
            inputMethodHints: Qt.ImhNoAutoUppercase
            Accessible.name: newHint.text
            background: Rectangle {
                radius: 8; color: "transparent"
                border.width: newText.activeFocus ? 2 : 1
                border.color: newText.activeFocus ? window.accentColor : Qt.alpha(window.mutedColor, 0.5)
            }
            Label {
                id: newHint
                x: parent.leftPadding
                width: parent.width - x - 4
                anchors.verticalCenter: parent.verticalCenter
                visible: parent.text === "" && parent.preeditText === ""
                text: qsTr("Cambiar por")
                font.pixelSize: 17
                fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
                color: window.mutedColor
            }
            onAccepted: Qt.inputMethod.hide()
        }
        ToolButton {
            id: replaceOne
            objectName: "cambiar-este"
            anchors { right: replaceAll.left; verticalCenter: parent.verticalCenter }
            height: window.touch
            text: qsTr("Este"); font.pixelSize: 15; font.capitalization: Font.MixedCase
            Material.foreground: Material.accent
            enabled: window.hits.length > 0 && !window.changingText
            focusPolicy: Qt.NoFocus
            onClicked: window.replaceIn(false)
        }
        ToolButton {
            id: replaceAll
            objectName: "cambiar-todos"
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            height: window.touch
            text: qsTr("Todos"); font.pixelSize: 15; font.capitalization: Font.MixedCase
            Material.foreground: Material.accent
            enabled: window.hits.length > 0 && window.searchDone && !window.changingText
            focusPolicy: Qt.NoFocus
            onClicked: window.replaceIn(true)
        }
        Timer {
            id: reportReplace
            interval: 400
            onTriggered: {
                window.report("texto-nuevo", newText)
                window.report("cambiar-este", replaceOne)
                window.report("cambiar-todos", replaceAll)
            }
        }
    }
    Row {
        id: searchOptions
        parent: topBar
        visible: window.searching
        x: 8 + window.safeLeft
        anchors.bottom: parent.bottom
        spacing: 4
        SearchOption {
            objectName: "palabra-completa"
            text: qsTr("Palabra completa")
            checked: window.wholeWord
            onToggled: window.wholeWord = checked
        }
        SearchOption {
            objectName: "tildes-mayusculas"
            text: qsTr("Tildes y mayúsculas")
            checked: window.exactText
            onToggled: window.exactText = checked
        }
    }

    // Bottom bar, at the thumb: the reading tools, or the search results.
    Rectangle {
        id: bottomBar
        objectName: "bottomBar"
        width: parent.width
        height: 64 + window.gestureBar
        y: window.barsShown ? window.height - height : window.height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        color: window.barColor
        Row {
            id: tools
            readonly property int buttons: 5
            x: window.safeLeft
            width: parent.width - window.safeLeft - window.safeRight
            height: 64
            visible: !window.searching && !window.drawing && !window.reviewing && !window.signing && !window.editing
                     && !window.voicing && !window.scrolling && !window.comparing && !textOnly.opened
            BarButton {
                objectName: "buscar"
                iconPath: window.icons.search; label: qsTr("Buscar")
                onClicked: window.openSearch()
            }
            BarButton {
                objectName: "indice"
                iconPath: window.icons.outline; label: qsTr("Índice")
                onClicked: outlinePanel.open()
            }
            BarButton {
                objectName: "pagina"
                iconPath: window.icons.page; label: qsTr("Página")
                onClicked: thumbs.open()
            }
            BarButton {
                objectName: "anotar"
                iconPath: window.icons.pen; label: qsTr("Anotar")
                onClicked: window.startDrawing()
            }
            BarButton {
                objectName: "aspecto"
                iconPath: window.icons.book; label: qsTr("Lectura")
                onClicked: tones.open()
            }
        }
        // Firmar: what to do with the signature being placed.
        LaterRow {
            id: signTools
            on: window.signing
            Row {
                id: signToolsRow
                x: window.safeLeft + 4
                width: parent.width - window.safeLeft - window.safeRight - 8
                height: 64
                visible: window.signing
                readonly property real cell: width / 3
                ToolButton {
                    objectName: "firma-cancelar"
                    width: parent.cell; height: parent.height
                    text: window.placingMark ? qsTr("Listo") : qsTr("Cancelar")
                    font.pixelSize: 15; font.capitalization: Font.MixedCase
                    onClicked: { if (window.placing === "certificado") window.reader.certified.lock(); window.placing = "" }
                }
                ToolButton {
                    objectName: "firma-otra"
                    width: parent.cell; height: parent.height
                    text: window.placing === "firma" ? qsTr("Otra firma")
                          : window.placing === "iniciales" ? qsTr("En todas") : qsTr("Cambiar")
                    font.pixelSize: 15; font.capitalization: Font.MixedCase
                    onClicked: {
                        if (window.placing === "iniciales") { window.putStamp(true); return }
                        if (window.placing === "certificado") { window.placing = ""; certificatePanel.panel.again(); return }
                        var signature = window.placing === "firma"
                        window.placing = ""
                        if (signature) window.drawSignature("firma")
                        else stampMenu.open()
                    }
                }
                ToolButton {
                    objectName: "firma-poner"
                    width: parent.cell; height: parent.height
                    text: window.placing !== "certificado" ? qsTr("Poner aquí") : window.certifying ? qsTr("Firmando…") : qsTr("Firmar aquí")
                    font.pixelSize: 15; font.bold: true; font.capitalization: Font.MixedCase
                    Material.foreground: Material.accent
                    enabled: stamp.visible && !window.certifying
                    onClicked: window.putStamp(false)
                }
            }
        }
        // Tapar datos.
        LaterRow {
            id: coverTools
            on: window.covering
            Row {
                id: coverToolsRow
                readonly property int buttons: 4
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.covering
                BarButton {
                    objectName: "tapar-buscar"
                    iconPath: window.icons.search; label: qsTr("Buscar datos")
                    onClicked: coverFind.made().begin()
                }
                BarButton {
                    objectName: "tapar-deshacer"
                    iconPath: window.icons.undo; label: qsTr("Deshacer")
                    enabled: window.covers.length > 0 || window.marks.canUndo
                    opacity: enabled ? 1 : 0.4
                    onClicked: if (window.covers.length > 0) window.covers = window.covers.slice(0, -1); else window.marks.undo()
                }
                BarButton {
                    objectName: "tapar-ya"
                    iconPath: "M4 7h16v10H4z"; iconFill: "M4 7h16v10H4z"
                    label: window.covers.length > 0 ? qsTr("Tapar (%1)").arg(window.covers.length) : qsTr("Tapar")
                    enabled: window.covers.length > 0 && !window.reader.pageWork.busy
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.reader.covering.cover(window.covers)
                }
                BarButton {
                    objectName: "tapar-listo"
                    iconPath: window.icons.done; label: qsTr("Listo")
                    onClicked: window.leaveCovering()
                }
            }
        }
        // Comparar: from one change to the next.
        LaterRow {
            id: compareTools
            on: window.comparing && !window.drawing && !window.searching && !window.reviewing && !window.signing && !window.editing
                     && !window.voicing && !window.scrolling && !textOnly.opened
            Row {
                id: compareToolsRow
                readonly property int buttons: 4
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.comparing && !window.drawing && !window.searching && !window.reviewing && !window.signing && !window.editing
                         && !window.voicing && !window.scrolling && !textOnly.opened
                BarButton {
                    objectName: "cambio-antes"
                    iconPath: window.icons.up; label: qsTr("Anterior")
                    enabled: window.changes.length > 1; opacity: enabled ? 1 : 0.4
                    onClicked: window.showChange(window.changeNow - 1)
                }
                BarButton {
                    objectName: "cambio-despues"
                    iconPath: window.icons.down; label: qsTr("Siguiente")
                    enabled: window.changes.length > 1; opacity: enabled ? 1 : 0.4
                    onClicked: window.showChange(window.changeNow + 1)
                }
                BarButton {
                    objectName: "cambio-lista"
                    iconPath: window.icons.outline; label: qsTr("%1 de %2").arg(window.changeNow + 1).arg(window.changes.length)
                    onClicked: comparePanel.made().list()
                }
                BarButton {
                    objectName: "cambio-fin"
                    iconPath: window.icons.close; label: qsTr("Cerrar")
                    onClicked: window.stopComparing()
                }
            }
        }
        // Crear formulario: what to put; with one in the hand, what to do with it.
        LaterRow {
            id: designTools
            on: window.designing && window.reader.designer.toSearch === 0
            Row {
                id: designToolsRow
                readonly property bool one: window.heldField !== null
                readonly property int buttons: 4
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.designing && window.reader.designer.toSearch === 0
                BarButton {
                    objectName: "campo-tipo"
                    visible: !designToolsRow.one
                    iconPath: window.fieldIcons[window.fieldKind]; label: window.fieldNames[window.fieldKind]
                    on: true
                    onClicked: fieldTray.open()
                }
                BarButton {
                    objectName: "campo-huecos"
                    visible: !designToolsRow.one
                    iconPath: window.icons.search; label: qsTr("Buscar huecos")
                    onClicked: window.reader.designer.search()
                }
                BarButton {
                    objectName: "campo-deshacer"
                    visible: !designToolsRow.one
                    iconPath: window.icons.undo; label: qsTr("Deshacer")
                    enabled: window.marks.canUndo
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.marks.undo()
                }
                BarButton {
                    objectName: "campo-cambiar"
                    visible: designToolsRow.one
                    iconPath: window.icons.sliders; label: qsTr("Cómo es")
                    enabled: designToolsRow.one && window.heldField.canChange
                    opacity: enabled ? 1 : 0.4
                    onClicked: fieldPanel.made().ask()
                }
                BarButton {
                    objectName: "campo-duplicar"
                    visible: designToolsRow.one
                    iconPath: window.icons.copy; label: qsTr("Duplicar")
                    enabled: designToolsRow.one && window.heldField.canChange
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.reader.designer.duplicate()
                }
                BarButton {
                    objectName: "campo-quitar"
                    visible: designToolsRow.one
                    iconPath: window.icons.trash; label: qsTr("Quitar")
                    onClicked: window.reader.designer.remove()
                }
                BarButton {
                    objectName: "campo-fin"
                    iconPath: window.icons.done; label: qsTr("Listo")
                    onClicked: if (designToolsRow.one) window.reader.designer.letGo(); else window.stopDesigning()
                }
            }
        }
        LaterRow {
            id: searchingGaps
            on: window.designing && window.reader.designer.toSearch > 0
            Row {
                id: searchingGapsRow
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.designing && window.reader.designer.toSearch > 0
                Label {
                    width: parent.width - stopGaps.width
                    height: parent.height
                    leftPadding: 16
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("Buscando huecos: página %1 de %2").arg(searchingGapsRow.visible ? window.reader.designer.searched : 0).arg(searchingGapsRow.visible ? window.reader.designer.toSearch : 0)
                    font.pixelSize: 15
                    color: window.inkColor
                }
                ToolButton {
                    id: stopGaps
                    objectName: "huecos-parar"
                    height: parent.height
                    text: qsTr("Parar"); font.pixelSize: 15; font.capitalization: Font.MixedCase
                    onClicked: window.reader.designer.stop()
                }
            }
        }
        // Editar texto: what to do, and Listo.
        LaterRow {
            id: editTools
            on: window.editing && !window.moving
            Row {
                id: editToolsRow
                readonly property int buttons: 5  // the text takes the room of two
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.editing && !window.moving
                Label {
                    width: parent.width * 2 / 5
                    height: parent.height
                    leftPadding: 12; rightPadding: 4
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                    text: window.arranging ? qsTr("Toca una imagen, una línea o un recuadro")
                                           : qsTr("Toca un párrafo para cambiarlo")
                    font.pixelSize: 14; fontSizeMode: Text.Fit; minimumPixelSize: 11
                    color: window.inkColor
                }
                BarButton {
                    objectName: "editar-deshacer"
                    iconPath: window.icons.undo; label: qsTr("Deshacer")
                    enabled: window.marks.canUndo && !window.changingText
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.marks.undo()
                }
                BarButton {
                    objectName: "editar-rehacer"
                    iconPath: window.icons.redo; label: qsTr("Rehacer")
                    enabled: window.marks.canRedo && !window.changingText
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.marks.redo()
                }
                BarButton {
                    objectName: "editar-listo"
                    iconPath: window.icons.done; label: qsTr("Listo")
                    onClicked: window.stopEditing()
                }
            }
        }
        // A paragraph being moved.
        LaterRow {
            id: moveTools
            on: window.moving !== null
            Row {
                id: moveToolsRow
                x: window.safeLeft + 4
                width: parent.width - window.safeLeft - window.safeRight - 8
                height: 64
                visible: window.moving !== null
                ToolButton {
                    objectName: "mover-cancelar"
                    width: parent.width / 2; height: parent.height
                    text: qsTr("Cancelar"); font.pixelSize: 15; font.capitalization: Font.MixedCase
                    onClicked: window.stopMoving()
                }
                ToolButton {
                    objectName: "mover-poner"
                    width: parent.width / 2; height: parent.height
                    text: qsTr("Poner aquí"); font.pixelSize: 15; font.bold: true; font.capitalization: Font.MixedCase
                    Material.foreground: Material.accent
                    enabled: !window.changingText
                    onClicked: window.putParagraph()
                }
            }
        }
        // Leer en voz alta. A touch on the page: from there.
        LaterRow {
            id: voiceTools
            on: window.voicing
            Row {
                id: voiceToolsRow
                readonly property int buttons: 5
                readonly property string state: window.voicing ? window.reader.reading.state : ""
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.voicing
                BarButton {
                    objectName: "voz-antes"
                    iconPath: window.icons.before; label: qsTr("Anterior")
                    onClicked: window.reader.reading.step(-1)
                }
                BarButton {
                    objectName: "voz-pausa"
                    enabled: voiceToolsRow.state !== "espera"
                    iconPath: voiceToolsRow.state === "pausa" ? window.icons.play : window.icons.pause
                    label: voiceToolsRow.state === "pausa" ? qsTr("Seguir") : qsTr("Pausa")
                    onClicked: window.reader.reading.playOrPause()
                }
                BarButton {
                    objectName: "voz-despues"
                    iconPath: window.icons.after; label: qsTr("Siguiente")
                    onClicked: window.reader.reading.step(1)
                }
                BarButton {
                    objectName: "voz-cual"
                    iconPath: window.icons.voice; label: qsTr("Voz")
                    onClicked: voicePanel.open()
                }
                BarButton {
                    objectName: "voz-fin"
                    iconPath: window.icons.close; label: qsTr("Cerrar")
                    onClicked: window.reader.reading.stop()
                }
            }
        }
        // Desplazamiento automático.
        LaterRow {
            id: scrollTools
            on: window.scrolling
            Row {
                id: scrollToolsRow
                readonly property int buttons: 4
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.scrolling
                BarButton {
                    objectName: "despacio"
                    iconPath: window.icons.less; label: qsTr("Más despacio")
                    enabled: window.scrollSpeed > 1; opacity: enabled ? 1 : 0.4
                    onClicked: window.setScrollSpeed(window.scrollSpeed - 1)
                }
                BarButton {
                    objectName: "desplaza-pausa"
                    iconPath: window.scrollPaused ? window.icons.play : window.icons.pause
                    label: window.scrollPaused ? qsTr("Seguir") : qsTr("Pausa")
                    onClicked: { window.scrollPaused = !window.scrollPaused; window.reader.reading.keepAwake(!window.scrollPaused) }
                }
                BarButton {
                    objectName: "deprisa"
                    iconPath: window.icons.more; label: qsTr("Más deprisa")
                    enabled: window.scrollSpeed < 20; opacity: enabled ? 1 : 0.4
                    onClicked: window.setScrollSpeed(window.scrollSpeed + 1)
                }
                BarButton {
                    objectName: "desplaza-fin"
                    iconPath: window.icons.close; label: qsTr("Cerrar")
                    onClicked: window.stopScrolling()
                }
            }
        }
        // Solo el texto.
        LaterRow {
            id: textTools
            on: textOnly.opened && !window.voicing && !window.scrolling
            Row {
                id: textToolsRow
                readonly property int buttons: 5
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: textOnly.opened && !window.voicing && !window.scrolling
                BarButton {
                    objectName: "letra-menos"
                    iconPath: "M3 18l5-12l5 12 M5 14h6 M16 12h6"; label: qsTr("Más pequeña")
                    onClicked: textOnly.panel.bigger(-2)
                }
                BarButton {
                    objectName: "letra-mas"
                    iconPath: "M3 18l5-12l5 12 M5 14h6 M16 12h6 M19 9v6"; label: qsTr("Más grande")
                    onClicked: textOnly.panel.bigger(2)
                }
                BarButton {
                    objectName: "letra-cual"
                    iconPath: "M5 19h5 M14 19h5 M7.5 19l4.500-14l4.500 14 M9 14.500h6"; label: qsTr("Letra")
                    on: textOnly.opened && textOnly.panel.serif
                    onClicked: { var p = textOnly.panel; p.serif = !p.serif; window.reader.reading.keep("solo-texto/con-remates", p.serif) }
                }
                BarButton {
                    objectName: "texto-voz"
                    iconPath: window.icons.voice; label: qsTr("Leer")
                    onClicked: window.startVoice()
                }
                BarButton {
                    objectName: "texto-fin"
                    iconPath: window.icons.close; label: qsTr("Cerrar")
                    onClicked: textOnly.close()
                }
            }
        }
        // Modo repaso: cover everything again, or back to reading.
        LaterRow {
            id: reviewTools
            on: window.reviewing && !window.searching && !window.drawing
            Row {
                id: reviewToolsRow
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.reviewing && !window.searching && !window.drawing
                Label {
                    width: parent.width - coverAll.width - reviewDone.width
                    height: parent.height
                    leftPadding: 16
                    verticalAlignment: Text.AlignVCenter
                    wrapMode: Text.WordWrap
                    text: qsTr("Toca lo tapado para verlo")
                    font.pixelSize: 15
                    color: window.inkColor
                }
                ToolButton {
                    id: coverAll
                    objectName: "tapar-todo"
                    height: parent.height
                    text: qsTr("Tapar todo"); font.pixelSize: 15; font.capitalization: Font.MixedCase
                    onClicked: window.uncovered = ({})
                }
                ToolButton {
                    id: reviewDone
                    objectName: "fin-repaso"
                    height: parent.height
                    text: qsTr("Listo"); font.pixelSize: 15; font.capitalization: Font.MixedCase
                    Material.foreground: Material.accent
                    onClicked: window.stopReview()
                }
            }
        }
        // Anotar: the pen's colour and thickness, the eraser, Deshacer,
        // Rehacer and Listo (back to reading).
        LaterRow {
            id: drawTools
            on: window.drawing && !window.covering && !window.designing && !window.measuring && !window.searching && window.corners.length === 0
            Row {
                id: drawToolsRow
                readonly property int buttons: 6
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.drawing && !window.covering && !window.designing && !window.measuring && !window.searching && window.corners.length === 0
                BarButton {
                    objectName: "herramienta"
                    iconPath: window.toolIcons[window.tool] || ""; label: window.toolNames[window.tool] || ""
                    on: !window.erasing
                    onClicked: toolTray.open()
                }
                BarButton {
                    id: colourButton
                    objectName: "lapiz-color"
                    label: qsTr("Trazo")
                    readonly property color shown: window.tool === "zone" ? window.zoneColour : window.penColour
                    enabled: window.tool !== "text"  // its letter is chosen while it is written
                    opacity: enabled ? 1 : 0.4
                    onClicked: penColours.open()
                    Rectangle {
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                        width: 24; height: 24; radius: 12
                        color: colourButton.shown
                        border.width: 1; border.color: window.mutedColor
                    }
                    // How thick it is, on its own colour.
                    Rectangle {
                        anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 20 - height / 2 }
                        width: 14; height: [1.5, 3, 5, 9][window.penWidth]; radius: height / 2
                        visible: window.tool !== "zone"
                        color: window.clearOn(window.penColour)
                    }
                }
                BarButton {
                    objectName: "goma"
                    iconPath: window.icons.eraser; label: qsTr("Borrar")
                    on: window.erasing
                    onClicked: {
                        window.erasing = !window.erasing
                        window.reader.log(window.erasing ? "Goma: sí" : "Goma: no")
                    }
                }
                BarButton {
                    objectName: "deshacer"
                    iconPath: window.icons.undo; label: qsTr("Deshacer")
                    enabled: window.marks.canUndo
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.marks.undo()
                }
                BarButton {
                    objectName: "rehacer"
                    iconPath: window.icons.redo; label: qsTr("Rehacer")
                    enabled: window.marks.canRedo
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.marks.redo()
                }
                BarButton {
                    objectName: "listo"
                    iconPath: window.icons.done; label: qsTr("Listo")
                    onClicked: window.stopDrawing()
                }
            }
        }
        // Medir: what to measure, the scale and what there is.
        LaterRow {
            id: measureTools
            on: window.measuring && !window.searching && window.corners.length === 0
            Row {
                id: measureToolsRow
                readonly property int buttons: 6
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.measuring && !window.searching && window.corners.length === 0
                BarButton { objectName: "medir-distance"; iconPath: window.icons.ruler; label: window.toolNames.distance; on: window.tool === "distance"; onClicked: window.takeMeasure("distance") }
                BarButton { objectName: "medir-perimeter"; iconPath: window.toolIcons.polyline; label: window.toolNames.perimeter; on: window.tool === "perimeter"; onClicked: window.takeMeasure("perimeter") }
                BarButton { objectName: "medir-area"; iconPath: window.toolIcons.polygon; label: window.toolNames.area; on: window.tool === "area"; onClicked: window.takeMeasure("area") }
                BarButton { objectName: "medir-escala"; iconPath: window.icons.scale; label: window.scaleNow || qsTr("Escala"); onClicked: scalePanel.made().ask(pages.currentPage) }
                BarButton { objectName: "medir-lista"; iconPath: window.icons.outline; label: qsTr("Lista"); onClicked: measuresPanel.made().ask("") }
                BarButton { objectName: "medir-listo"; iconPath: window.icons.done; label: qsTr("Listo"); onClicked: window.stopDrawing() }
            }
        }
        // Putting a shape corner by corner.
        LaterRow {
            id: cornerTools
            on: window.drawing && window.corners.length > 0
            Row {
                id: cornerToolsRow
                readonly property int buttons: 3
                x: window.safeLeft
                width: parent.width - window.safeLeft - window.safeRight
                height: 64
                visible: window.drawing && window.corners.length > 0
                BarButton {
                    objectName: "esquina-quitar"
                    iconPath: window.icons.undo; label: qsTr("Quitar última")
                    onClicked: inkLayer.takeCornerAway()
                }
                BarButton {
                    objectName: "esquinas-cancelar"
                    iconPath: window.icons.close; label: qsTr("Cancelar")
                    onClicked: window.dropCorners()
                }
                BarButton {
                    objectName: "esquinas-terminar"
                    iconPath: window.icons.done; label: qsTr("Terminar")
                    enabled: window.corners.length >= (window.tool === "polygon" || window.tool === "area" ? 3 : 2)
                    opacity: enabled ? 1 : 0.4
                    onClicked: window.finishCorners()
                }
            }
        }
        Item {
            x: window.safeLeft
            width: parent.width - window.safeLeft - window.safeRight
            height: 64
            visible: window.searching
            // The count; touching it lists every result with its sentence.
            ToolButton {
                id: resultsButton
                objectName: "listaResultados"
                anchors { left: parent.left; leftMargin: 8; right: replaceButton.left; verticalCenter: parent.verticalCenter }
                height: window.touch + 8
                enabled: window.hits.length > 0
                font.pixelSize: 16
                font.capitalization: Font.MixedCase
                text: window.lastQuery.trim() === "" ? qsTr("Escribe lo que buscas")
                    : !window.searchDone && window.hits.length === 0 ? qsTr("Buscando…")
                    : window.hits.length === 0 ? qsTr("No está en el documento")
                    : qsTr("%1 de %2").arg(window.hitIndex + 1).arg(window.hits.length)
                      + (window.searchDone ? "" : "…") + "   ·   " + qsTr("Lista")
                contentItem: Label {
                    text: resultsButton.text
                    font: resultsButton.font
                    fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    color: window.inkColor
                    opacity: resultsButton.enabled ? 1 : 0.6
                }
                onClicked: results.open()
            }
            IconButton {
                id: replaceButton
                objectName: "reemplazar"
                anchors { right: previous.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.swap
                Accessible.name: qsTr("Reemplazar")
                Rectangle {
                    visible: window.replacing
                    anchors.centerIn: parent
                    width: 40; height: 36; radius: 8
                    color: window.accentColor; opacity: 0.25
                }
                onClicked: if (window.replacing) window.replacing = false; else window.startReplacing()
            }
            IconButton {
                id: previous
                objectName: "anterior"
                Accessible.name: qsTr("Resultado anterior")
                anchors { right: next.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.up
                enabled: window.hits.length > 1
                onClicked: window.stepHit(-1)
            }
            IconButton {
                id: next
                objectName: "siguiente"
                Accessible.name: qsTr("Resultado siguiente")
                anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.down
                enabled: window.hits.length > 1
                onClicked: window.stepHit(1)
            }
        }
    }

    // Handle on the right edge to jump through the document. Big enough for
    // a thumb, only visible while scrolling or holding it. Kept off the
    // system bars, where Android's own gestures live.
    Item {
        id: fastScroll
        width: window.touch
        anchors { right: parent.right; top: parent.top; bottom: parent.bottom
                  rightMargin: window.safeRight
                  topMargin: window.barsShown ? topBar.height : window.safeTop + 8
                  bottomMargin: 8 + (window.barsShown ? bottomBar.height : window.safeBottom) }
        readonly property bool shown: pages.moving || drag.active || bubbleTimer.running
        opacity: shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        visible: window.pageCount > 3

        readonly property real travel: height - thumb.height
        property real dragFraction: 0
        readonly property real fraction: pages.contentHeight > pages.height
            ? Math.max(0, Math.min(1, (pages.contentY - pages.originY) / (pages.contentHeight - pages.height))) : 0

        Rectangle {
            id: thumb
            objectName: "fastScrollThumb"
            width: 8; height: 56; radius: 4
            anchors.right: parent.right
            anchors.rightMargin: 4
            y: (drag.active ? fastScroll.dragFraction : fastScroll.fraction) * fastScroll.travel
            color: drag.active ? window.accentColor : window.night ? "#99ffffff" : "#88000000"
        }
        // Where the finger takes the handle: the handle and a finger around
        // it, only while it is seen (else the edge scrolls like the rest). The
        // handle keeps the finger: the pages must not take it over.
        Item {
            id: grip
            width: parent.width
            height: thumb.height + window.touch
            y: thumb.y - window.touch / 2
            enabled: fastScroll.visible && (fastScroll.opacity > 0 || drag.active)
            // Takes the finger on touching, so the list under it never starts
            // scrolling; the drag then takes it from here.
            TapHandler {
                gesturePolicy: TapHandler.ReleaseWithinBounds
                onPressedChanged: if (pressed) window.reader.log("Asa del borde: tocada")
            }
            DragHandler {
                id: drag
                target: null
                xAxis.enabled: false
                dragThreshold: 2
                grabPermissions: PointerHandler.CanTakeOverFromAnything
                onCentroidChanged: if (active) {
                    var y = fastScroll.mapFromItem(null, centroid.scenePosition.x, centroid.scenePosition.y).y
                    var f = Math.max(0, Math.min(1, (y - thumb.height / 2) / fastScroll.travel))
                    fastScroll.dragFraction = f
                    pages.positionViewAtIndex(Math.round(f * (window.pageCount - 1)), ListView.Beginning)
                }
                onActiveChanged: {
                    if (active) fastScroll.dragFraction = fastScroll.fraction
                    bubbleTimer.restart()
                    window.reader.log("Asa del borde: " + (active ? "cogida" : "suelta en la página " + (pages.currentPage + 1)))
                }
            }
        }

        // Bubble with the page, beside the thumb, while dragging it.
        Rectangle {
            visible: drag.active
            anchors { right: thumb.left; rightMargin: 12; verticalCenter: thumb.verticalCenter }
            width: bubbleText.implicitWidth + 28; height: 44; radius: 22
            color: window.accentColor
            Label {
                id: bubbleText
                anchors.centerIn: parent
                text: qsTr("Página %1").arg(pages.currentPage + 1)
                color: window.night ? "#121316" : "white"
                font.pixelSize: 17
            }
        }
    }
    // The handle stays a moment after the pages stop, to be caught with a finger.
    Timer { id: bubbleTimer; interval: 1500 }
    Connections {
        target: pages
        function onMovingChanged() {
            if (pages.moving) return
            bubbleTimer.restart()
            if (fastScroll.visible) window.report("asa", thumb)
        }
    }

    // ---- Abrir: Android's own file chooser (it also reaches Drive and others). ----
    FileDialog {
        id: picker
        // No filter: PDF, Word, Excel, photos… (app/otros.py), and Android
        // hides what it does not know the kind of.
        title: qsTr("Abrir un documento")
        onAccepted: window.reader.openUrl(selectedFile.toString())
        onRejected: if (documents.panel && documents.panel.greeting) documents.open()
    }

    FileDialog {
        id: imagePicker
        title: qsTr("Elegir una imagen")
        nameFilters: [qsTr("Imágenes (*.jpg *.jpeg *.png *.webp *.heic *.heif *.gif *.bmp)")]
        onAccepted: window.putImage(selectedFile.toString())
    }

    // ---- Índice, Marcadores and what is marked, from the left. ----
    Later { id: outlinePanel; OutlinePanel { app: window; page: pages.currentPage } }
    Later { id: fieldEditor; FieldEditor { app: window } }
    Later { id: signaturePad; SignaturePad { app: window; onKept: window.startPlacing(kind) } }
    Later { id: documents; Documents { app: window; onChooseAnother: picker.open(); onScanPaper: window.scanPaper(-1); onManyAtOnce: manyPanel.made().ask(); onStartBlank: (kind) => window.startBlank(kind) } }
    Later {
        id: myData
        MyData {
            id: myDataPanel
            app: window
            onKept: (fill) => { if (fill && window.reader.forms.hasData) window.fillWithData() }
        }
    }
    function fillWithData() {
        if (!reader.forms.hasData) { myData.made().thenFill = true; myData.open(); return }
        var given = []
        reader.forms.profiles.forEach((p, i) => { if (!p.empty) given.push({ who: i, title: p.title || qsTr("Yo") }) })
        if (given.length === 1) { fillWithDataOf(given[0].who); return }
        whoseData.given = given
        whoseData.open()
    }
    function fillWithDataOf(who) {
        var done = reader.forms.fillWithData(who)
        if (done > 0) notice.show(done === 1 ? qsTr("1 hueco rellenado") : qsTr("%1 huecos rellenados").arg(done))
        else tell(qsTr("No hay campos vacíos que pidan estos datos."))
    }
    function offer(text, label, what) { notice.offer(text, label, what) }
    function askPage() { goTo.open() }
    function showDocuments() { documents.open() }
    // A new PDF with one empty sheet, to write on it at once.
    function startBlank(kind) {
        var path = reader.pageWork.createBlank(kind, qsTr("Apuntes"))
        if (path === "") tell(qsTr("No se ha podido crear"))
        else openKept(path)
    }
    function openKept(path) { reader.openKept(path) }
    // For who does not see the screen: all that a row says, and what a colour is called.
    function spoken(item) {
        if (!item) return ""
        var said = item.text ? [String(item.text).replace(/<[^>]*>/g, "").replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&")] : []
        for (var i = 0; i < item.children.length; i++) {
            var inside = spoken(item.children[i])
            if (inside !== "") said.push(inside)
        }
        return said.join(". ")
    }
    function colourName(code) {
        if (!code) return qsTr("Sin color")
        var c = Qt.color(code), hue = c.hslHue * 360
        if (c.hslLightness < 0.16) return qsTr("Negro")
        if (c.hslLightness > 0.95) return qsTr("Blanco")
        if (c.hslSaturation < 0.12) return qsTr("Gris")
        if (hue < 12 || hue >= 345) return qsTr("Rojo")
        if (hue < 42) return c.hslLightness < 0.35 ? qsTr("Marrón") : qsTr("Naranja")
        if (hue < 70) return qsTr("Amarillo")
        if (hue < 170) return qsTr("Verde")
        if (hue < 255) return qsTr("Azul")
        if (hue < 300) return qsTr("Morado")
        return qsTr("Rosa")
    }
    // Nothing is sent: it is pasted where the person wants.
    function copyReport() {
        reader.copyReport()
        notice.show(qsTr("Informe copiado. No se envía solo: pégalo donde quieras avisar. Puede nombrar tu documento."), false)
    }
    function tell(text, canUndo) { notice.show(text, canUndo === true) }
    // What is being read: its page and the height at the top of the screen.
    function placeNow() {
        holdPlace()
        var page = pages.currentPage
        var item = pages.itemAtIndex(page)
        return { page: page, top: item ? Math.max(0, (pages.contentY + topCover + 20 - item.y) / item.height) : 0 }
    }
    function bookmarkHere() {
        var at = placeNow(), page = at.page
        var title = marks.addBookmark(page, at.top, qsTr("Página %1").arg(page + 1))
        if (title !== "") notice.show(qsTr("Marcador puesto: %1").arg(title))
    }
    function removeBookmark(name) {
        if (marks.removeBookmark(name)) notice.show(qsTr("Marcador quitado"))
    }
    // ---- Forms (app/rellenar.py): a touch on a field fills it in. ----
    readonly property bool hasForm: reader.forms.any
    function touchField(scenePoint) {
        if (!hasForm) return false
        var place = placeOf(scenePoint)
        var item = place ? pages.itemAtIndex(place.page) : null
        if (!item) return false
        // The nearest one, a finger around it: check boxes are tiny.
        var fields = reader.forms.fields(place.page), best = null, away = 14
        for (var i = 0; i < fields.length; i++) {
            var r = fields[i].rect
            var dx = Math.max(r[0] - place.fx, place.fx - r[2], 0) * item.width
            var dy = Math.max(r[1] - place.fy, place.fy - r[3], 0) * item.height
            if (Math.max(dx, dy) < away) { best = fields[i]; away = Math.max(dx, dy) }
        }
        if (best === null) {
            // A place to sign («Firma del trabajador»): with a certificate, or drawn.
            var spots = reader.forms.signPlaces(place.page)
            for (var j = 0; j < spots.length; j++) {
                var s = spots[j].rect
                if (place.fx >= s[0] && place.fx <= s[2] && place.fy >= s[1] && place.fy <= s[3]) {
                    certificatePanel.made().ask(spots[j].name)
                    return true
                }
            }
            return false
        }
        if (best.kind === "check" || best.kind === "radio") reader.forms.toggle(best.page, best.index)
        else { showField(best); fieldEditor.made().ask(best) }
        return true
    }
    // The field above the keyboard and below its editor, to see it filled.
    property var fieldPlace: null  // where it is on the screen, for its editor
    function showField(field) {
        var item = pages.itemAtIndex(field.page)
        if (!item) { pages.positionViewAtIndex(field.page, ListView.Beginning); item = pages.itemAtIndex(field.page) }
        if (item) pages.contentY = clampY(item.y + field.rect[1] * item.height - pages.height * 0.42)
        var corner = item ? item.mapToItem(null, 0, field.rect[1] * item.height) : null
        fieldPlace = corner ? Qt.rect(0, corner.y, 1, (field.rect[3] - field.rect[1]) * item.height) : null
        settleTimer.restart()
    }

    // ---- Signing and stamps: the signature or the initials, drawn once,
    // ✓, ✗, ● and today's date; dragged (or touched) where they go. ----
    property string placing: ""      // "firma", "iniciales", "check", "cross", "dot", "today", "certificado"; "": nothing
    readonly property bool signing: placing !== ""
    readonly property bool certifying: placing === "certificado" && reader !== null && reader.certified.busy !== ""
    readonly property bool placingMark: placing === "check" || placing === "cross" || placing === "dot"
    function drawSignature(kind) { signaturePad.made().kind = kind; signaturePad.open() }
    function startPlacing(kind) {
        var drawn = kind === "firma" || kind === "iniciales"
        if (drawn && reader.forms.picture(kind) === "") { drawSignature(kind); return }
        clearSelection()
        picked = null
        reviewing = false
        barsShown = true
        var certified = kind === "certificado"
        var own = kind === "recibido" || kind.indexOf(":") > 0
        stamp.source = certified ? reader.certified.look() : drawn ? reader.forms.picture(kind)
                     : own ? reader.stamps.picture(kind, qsTr("RECIBIDO")) : ""
        stamp.ratio = certified ? reader.certified.ratio : reader.forms.ratio(kind)
        // As big as on the computer, but whole and big enough for the finger, whatever the zoom.
        var usual = (certified ? reader.certified.firstWidth(pages.currentPage) : reader.forms.firstWidth(pages.currentPage, kind)) * pages.width * zoom
        stamp.least = { firma: 60, iniciales: 36, today: 40, certificado: 80 }[kind] || (own ? 48 : 10)
        stamp.width = kind === "firma" ? Math.min(220, window.width * 0.5)
                    : certified ? Math.min(window.width * 0.8, Math.max(150, usual))
                    : Math.min(window.width * 0.6, Math.max({ iniciales: 72, today: 84 }[kind] || (own ? 110 : 20), usual))
        stamp.resting = false
        placing = kind
        stamp.goTo(Qt.point(window.width / 2, window.height / 2))
        reader.log(kind === "firma" ? "Firmar: colocar" : certified ? "Certificado: colocar" : "Sello: " + kind)
        reportBars.restart()
    }
    function putStamp(everywhere) {
        var corner = placeOf(Qt.point(stamp.x + stamp.width / 2, stamp.y + stamp.height / 2))
        var item = corner ? pages.itemAtIndex(corner.page) : null
        if (!item) { notice.show(qsTr("Colócalo sobre una página"), false); return }
        var local = item.mapFromItem(null, stamp.x, stamp.y), kind = placing
        var what = kind === "firma" ? qsTr("Firma") : kind === "iniciales" ? qsTr("Iniciales") : ""
        if (kind === "certificado") {
            // (Signing takes a moment: the box stays where it is till the copy opens.)
            reader.certified.signAt(corner.page, local.x / item.width, local.y / item.height, stamp.width / item.width)
            return
        }
        var mark = placingMark
        // One mark is seldom alone: the next touch says where another goes.
        if (mark) stamp.resting = true
        else placing = ""
        if (reader.forms.put(kind, corner.page, local.x / item.width, local.y / item.height, stamp.width / item.width,
                             everywhere, what))
            notice.show(everywhere ? qsTr("Iniciales en todas las páginas") : kind === "firma" ? qsTr("Firmado")
                        : mark ? qsTr("Puesto. Toca donde vaya el siguiente") : qsTr("Puesto"))
        else notice.show(qsTr("No se ha podido poner"), false)
        reportBars.restart()
    }

    // ---- Editar texto: a touch on a paragraph opens it to write in it; a
    // long press takes it, to move it (app/editar.py, app/qml/TextEditor.qml). ----
    property bool editing: false
    property QtObject edits: null    // made when it is first used
    property var frames: ({})        // page -> the boxes of its paragraphs, as fractions
    property var whyNone: ({})       // page -> why it has none
    property var wantedText: null    // a touch on a page still being read
    property var moving: null        // the paragraph being moved, as the editor has it
    readonly property bool changingText: edits !== null && edits.busy
    // Imágenes y líneas: the same bar, but what is taken is what the page
    // draws: its pictures, the rules and boxes of its tables (app/objetos.py).
    property bool arranging: false
    property var pictures: ({})      // page -> the boxes of its pictures, as fractions
    property var tooMany: ({})       // page -> a map, a plan: its lines are not taken one by one
    property var wantedThing: null   // a touch on a page still being read
    function startArranging() {
        clearSelection()
        picked = null
        reviewing = false
        barsShown = true
        arranging = true
        editing = true
        reader.log("Imágenes y líneas: sí")
        if (reader.signed)
            notice.show(qsTr("Este PDF está firmado: si cambias lo que lleva, la firma dejará de valer."), false)
    }
    function takeThing(scenePoint) {
        var place = placeOf(scenePoint)
        if (!place) { picked = null; return }
        if (!reader.things.known(place.page)) { wantedThing = place; reader.things.ask(place.page); return }
        var item = pages.itemAtIndex(place.page)
        var reach = item ? 14 * pointWidths[place.page] / item.width : 6  // as far as a finger reaches
        var had = picked !== null
        picked = reader.things.take(place.page, place.fx, place.fy, reach) || null
        if (picked === null && !had)
            notice.show(tooMany[place.page] ? qsTr("Esta página lleva demasiadas líneas para cogerlas una a una.")
                                            : qsTr("Aquí no hay ninguna imagen ni línea"), false)
    }
    Connections {
        target: window.arranging ? window.reader.things : null
        function onFound(page, boxes, many) {
            var some = Object.assign({}, window.pictures), crowded = Object.assign({}, window.tooMany)
            some[page] = boxes
            crowded[page] = many
            window.pictures = some
            window.tooMany = crowded
            var w = window.wantedThing
            if (w && w.page === page) {
                window.wantedThing = null
                var p = window.sceneOf(page, w.fx, w.fy)
                if (p) window.takeThing(p)
            }
        }
    }
    function startEditing() {
        clearSelection()
        picked = null
        reviewing = false
        barsShown = true
        edits = reader.edits
        editing = true
        reader.log("Editar texto: sí")
        if (reader.signed)
            notice.show(qsTr("Este PDF está firmado: si cambias su texto, la firma dejará de valer."), false)
    }
    function stopEditing() {
        if (!editing) return
        if (moving) stopMoving()
        editing = false
        wantedText = wantedThing = null
        if (arranging) picked = null
        reader.log(arranging ? "Imágenes y líneas: listo" : "Editar texto: listo")
        arranging = false
    }
    Connections {
        target: window.edits
        function onFound(page, boxes, why) {
            var some = Object.assign({}, window.frames), whys = Object.assign({}, window.whyNone)
            some[page] = boxes
            whys[page] = why
            window.frames = some
            window.whyNone = whys
            if (page === pages.currentPage) window.reportParagraph(page, boxes)
            var w = window.wantedText
            if (w && w.page === page) {
                window.wantedText = null
                if (window.editing) window.editPlace(w)
            }
        }
        function onDone(what, look) {
            textEditor.close()
            window.moving = null
            notice.show(look !== "" ? qsTr("Cambiado. Alguna letra no está en la fuente del documento y va en %1.").arg(look)
                        : what === "movido" ? qsTr("Movido") : what === "quitado" ? qsTr("Quitado")
                        : what === "puesto" ? qsTr("Texto puesto") : qsTr("Texto cambiado"))
        }
        function onReplaced(count, missed, look) {
            var text = count === 1 ? qsTr("1 sitio cambiado.") : qsTr("%1 sitios cambiados.").arg(count)
            missed.forEach(function (m) {
                text += " " + qsTr("Sin cambiar: %1 (página %2). %3").arg(m.count).arg(m.pages).arg(m.why)
            })
            notice.show(text)
            window.searchAgain()
        }
        function onFailed(why) {
            var text = window.whyNot(why)
            window.resumeAt = -1
            if (window.moving && textEditor.panel && textEditor.panel.aside) window.stopMoving()
            if (textEditor.opened) textEditor.panel.complaint = text
            else notice.show(text, false)
        }
    }
    // For the emulator test: where the first paragraph in sight is.
    function reportParagraph(page, boxes) {
        for (var i = 0; i < boxes.length; i++) {
            var p = sceneOf(page, (boxes[i][0] + boxes[i][2]) / 2, (boxes[i][1] + boxes[i][3]) / 2)
            if (!p || p.y < topCover + 10 || p.y > height - bottomBar.height - 10) continue
            reader.log("Sitio parrafo " + Math.round(p.x * dpr) + " " + Math.round(p.y * dpr))
            return
        }
    }
    function whyNot(why) {
        if (why.indexOf("two_pages") >= 0)
            return qsTr("Empieza en una página y acaba en la siguiente: cámbialo a mano con «Editar texto».")
        if (why.indexOf("too_long") >= 0) return qsTr("El texto nuevo no cabe ahí: no se ha cambiado nada.")
        if (why.indexOf("no_room") >= 0)
            return qsTr("No cabe en esta página: no se ha cambiado nada. Acórtalo o quita algo de debajo.")
        if (why.indexOf("not_there") >= 0) return qsTr("Ese texto ya no está ahí. Toca el párrafo otra vez.")
        if (why.indexOf("not_level") >= 0) return qsTr("Ese texto está inclinado: no se puede cambiar.")
        if (why.indexOf("no_letter") >= 0) return qsTr("Alguno de esos caracteres no está en ninguna letra del móvil.")
        if (why.indexOf("crowded") >= 0) return qsTr("Hay letras de otras líneas encima: no se ha cambiado nada para no estropearlas.")
        return qsTr("No se ha podido cambiar el texto")
    }
    function editAt(scenePoint) {
        var place = placeOf(scenePoint)
        if (place && !changingText) editPlace(place)
    }
    property var scansTried: ({})  // pages read to change their text
    function editPlace(place) {
        if (!edits.known(place.page)) { wantedText = place; edits.ask(place.page); return }
        var mark = marks.markAt(place.page, place.fx, place.fy)
        if (mark && mark.kind === "text_box") {  // a text put with Papiro
            var own = edits.openBox(place.page, mark.name)
            if (own) { textEditor.made().ask(own); return }
        }
        var index = edits.at(place.page, place.fx, place.fy)
        if (index >= 0) { textEditor.made().ask(edits.open(place.page, index)); return }
        var why = whyNone[place.page] || ""
        if (why.indexOf("unread") >= 0 && !scansTried[place.page] && reader.recognition.possible) {
            // A photo: its text is read first (seconds), and the finger's paragraph opens by itself.
            if (reader.recognition.total > 0) { notice.show(qsTr("Espera a que se reconozca el texto"), false); return }
            scansTried[place.page] = true
            wantedText = place
            recognitionMade = true
            reader.recognition.start([place.page], true)
        } else if (why.indexOf("lying") >= 0)
            notice.show(qsTr("Esta página está tumbada: gírala antes en «Página» → «Elegir» → «Girar»."), false)
        else if (why.indexOf("scan") >= 0)
            notice.show(qsTr("Esta página es una foto y no se ha podido leer su texto."), false)
        else if (why.indexOf("not_level") >= 0) notice.show(whyNot(why), false)
        else notice.offer(qsTr("Aquí no hay texto"), qsTr("Escribir aquí"), function () {
            if (window.editing) textEditor.made().ask(window.edits.openNew(place.page, place.fx, place.fy))
        })
    }
    // The paragraph being written, just under its editor, if there is room.
    property var wasAt: null  // where the page was, to leave it there afterwards
    function showUnder(what, bottom) {
        var item = what ? pages.itemAtIndex(what.page) : null
        if (!item) return
        if (wasAt === null) wasAt = pages.contentY  // (below 0 at the very top)
        pages.contentY = clampY(item.y + what.box[1] * item.height - bottom - 16)
        settleTimer.restart()
    }
    function showAsBefore() {
        if (wasAt !== null) pages.contentY = clampY(wasAt)
        wasAt = null
        settleTimer.restart()
    }
    function takeParagraph(scenePoint) {
        var place = placeOf(scenePoint)
        if (!place || changingText || !edits.known(place.page)) return
        var index = edits.at(place.page, place.fx, place.fy)
        if (index >= 0) startMoving(edits.open(place.page, index))
    }
    function startMoving(what) {
        var item = pages.itemAtIndex(what.page)
        if (!item) return
        var corner = item.mapToItem(null, what.box[0] * item.width, what.box[1] * item.height)
        mover.wide = what.box[2] - what.box[0]
        mover.x = corner.x
        mover.y = corner.y
        moving = what
        notice.show(qsTr("Arrástralo a su sitio. El borde derecho cambia el ancho."), false)
        reader.log("Mover párrafo")
        reportMover.restart()
    }
    function stopMoving() {
        moving = null
        if (textEditor.panel && textEditor.panel.aside) textEditor.panel.comeBack()
        else edits.forget()
    }
    function putParagraph() {
        var item = pages.itemAtIndex(moving.page), b = moving.box
        var at = item ? item.mapFromItem(null, mover.x, mover.y) : null
        if (!at || at.y > item.height || at.y + mover.height < 0) {
            notice.show(qsTr("Solo se puede mover dentro de su página"), false)
            return
        }
        var lines = textEditor.panel && textEditor.panel.aside ? Object.assign({}, textEditor.panel.lines) : {}
        lines.dx = Math.max(0, Math.min(at.x / item.width, 1 - mover.wide)) - b[0]
        lines.dy = Math.max(0, Math.min(at.y / item.height, 1 - (b[3] - b[1]))) - b[1]
        if (Math.abs(mover.wide - (b[2] - b[0])) > 0.01) lines.width = mover.wide
        if (!edits.keep(lines)) { moving = null; textEditor.close() }
    }

    // Modo repaso: what is highlighted is covered, to try to remember it; a
    // touch uncovers it (another covers it again).
    property bool reviewing: false
    property var uncovered: ({})  // names of the marks being seen
    function startReview() {
        stopEditing()
        reviewing = true
        uncovered = ({})
        barsShown = true
        reader.log("Modo repaso: sí")
    }
    function stopReview() {
        reviewing = false
        reader.log("Modo repaso: no")
    }
    function uncover(scenePoint) {
        var place = placeOf(scenePoint)
        if (!place) return false
        var covered = marks.highlights(place.page), near = 8 / pages.width
        for (var i = 0; i < covered.length; i++)
            for (var j = 0; j < covered[i].rects.length; j++) {
                var r = covered[i].rects[j]
                if (place.fx < r[0] - near || place.fx > r[2] + near || place.fy < r[1] - near || place.fy > r[3] + near) continue
                var copy = Object.assign({}, uncovered)
                if (copy[covered[i].name]) delete copy[covered[i].name]
                else copy[covered[i].name] = true
                uncovered = copy
                reader.log(copy[covered[i].name] ? "Repaso: destapado" : "Repaso: tapado")
                return true
            }
        return false
    }

    // ---- Leer: aloud, only the text, by itself (app/leer.py). ----
    // (Not made until it is used: the PDF opens sooner.)
    property bool readerMade: false
    readonly property bool voicing: readerMade && reader.reading.state !== ""
    property var saidRects: ({})  // page -> the sentence being said, as fractions
    property var wordRects: ({})
    property real movedAt: 0      // the last time a finger moved the pages
    // Another thing to do with the page: the voice and the scrolling leave.
    readonly property bool elsewhere: searching || drawing || reviewing || signing || editing
    onElsewhereChanged: if (elsewhere) {
        if (voicing) reader.reading.stop()
        if (scrolling) stopScrolling()
        if (textOnly.opened) textOnly.close()
    }
    onVoicingChanged: { barsShown = true; reportBars.restart() }
    onScrollingChanged: { barsShown = true; reportBars.restart() }
    // How far down the page the first line seen is.
    function seenFrom() {
        var item = pages.itemAtIndex(pages.currentPage)
        return item ? Math.max(0, (pages.contentY + topCover - item.y) / item.height) : 0
    }
    function startVoice() {
        readerMade = true
        clearSelection()
        picked = null
        stopScrolling()
        if (textOnly.opened) {
            var what = textOnly.panel.firstSeen()
            if (what) reader.reading.startParagraph(what.page, what.paragraph)
        }
        else {
            // The page on top, not the one a third of the way down.
            var page = Math.max(0, pages.indexAt(pages.contentX + pages.width / 2, pages.contentY + topCover + 1))
            var item = pages.itemAtIndex(page)
            reader.reading.start(page, item ? Math.max(0, (pages.contentY + topCover - item.y) / item.height) : 0)
        }
        reader.log("Leer en voz alta: sí")
    }
    function readFrom(scenePoint) {
        var place = placeOf(scenePoint)
        return place !== null && place !== undefined && reader.reading.startAt(place.page, place.fx, place.fy)
    }
    function startTextOnly() {
        readerMade = true
        stopScrolling()
        clearSelection()
        picked = null
        textOnly.made().open(pages.currentPage, seenFrom())
        reportBars.restart()
    }
    // The pages follow the voice, unless a finger has just moved them.
    function followVoice(page, rects) {
        if (textOnly.opened || !rects.length || Date.now() - movedAt < 5000 || pages.moving) return
        var item = pages.itemAtIndex(page)
        var top = item ? item.y + rects[0][1] * item.height : 0
        var bottom = item ? item.y + rects[rects.length - 1][3] * item.height : 0
        if (item && top >= pages.contentY + topCover && bottom <= pages.contentY + pages.height - bottomBar.height) return
        if (!item) { showPlace(page); item = pages.itemAtIndex(page) }
        if (!item) return
        followAnimation.to = clampY(item.y + rects[0][1] * item.height - topCover - pages.height * 0.12)
        followAnimation.restart()
    }
    NumberAnimation {
        id: followAnimation
        target: pages; property: "contentY"; duration: 350; easing.type: Easing.InOutQuad
        onFinished: window.settled++
    }
    Connections {
        target: window.readerMade ? window.reader.reading : null
        function onPlaceChanged(page, paragraph, from, to, rects) {
            window.saidRects = rects
            window.followVoice(page, rects[page] || [])
        }
        function onWordChanged(rects) { window.wordRects = rects }
        function onStateChanged() {
            if (window.reader.reading.state === "") { window.saidRects = ({}); window.wordRects = ({}) }
            window.reader.log("Voz: " + (window.reader.reading.state || "no"))
        }
        function onNoted(what, language) {
            if (what === "sin-texto" && window.reader.recognition.possible) {
                notice.offer(qsTr("Aquí no hay texto que leer: es una imagen"), qsTr("Reconocer texto"), window.recognize)
                return
            }
            notice.show(({ "sin-texto": qsTr("Aquí no hay texto que leer. Si es un PDF escaneado, solo tiene imágenes."),
                           "sin-voces": qsTr("Este móvil no tiene voces. Se añaden en los ajustes de Android, en «Salida de texto a voz»."),
                           "otro-idioma": qsTr("No hay voz en este idioma (%1). Lee la más parecida.").arg(language),
                           "fin": qsTr("Se ha terminado de leer"),
                           "fallo": qsTr("La voz del móvil ha fallado. Prueba otra vez.") })[what], false)
        }
    }
    Later { id: textOnly; parent: textHolder; TextOnly { app: window } }
    Later { id: voicePanel; VoicePanel { app: window } }
    Later { id: newsPanel; NewsPanel { app: window } }
    // A new version: looked for once the reading is under way, never at the start.
    Timer { interval: 8000; running: true; onTriggered: window.reader.lookForNews() }
    Connections {
        target: window.reader
        function onNewVersion(version) {
            notice.offer(qsTr("Hay una versión nueva de Papiro (%1)").arg(version), qsTr("Ver"), () => newsPanel.open())
        }
    }
    Later { id: countPanel; CountPanel { app: window } }
    Later { id: factsPanel; FactsPanel { app: window } }
    Later { id: cleanPanel; CleanPanel { app: window } }
    Later { id: capturing; CropDialog { app: window; capturing: true; objectName: "captureDialog"; onTold: (what) => { if (what !== "") notice.show(what, false) } } }
    Later { id: layersPanel; LayersPanel { app: window } }
    Later { id: recognizePanel; RecognizePanel { app: window } }
    function recognize() {
        if (reader.recognition.total > 0) return  // it is being done
        recognitionMade = true
        recognizePanel.made().ask(pages.currentPage)
    }
    property bool recognitionMade: false
    // A PDF that is a scan: offered once, when the first page has been seen.
    Timer {
        interval: 2500
        running: !window.reader.welcome
        onTriggered: { window.recognitionMade = true; window.reader.recognition.lookToOffer() }
    }
    Connections {
        target: window.recognitionMade ? window.reader.recognition : null
        function onOffered() { notice.offer(qsTr("Estas páginas son imágenes: no se puede buscar ni subrayar"), qsTr("Reconocer texto"), window.recognize) }
        function onFinished(how, count, failures) {
            var said = how === "done" ? (count === 1 ? qsTr("Texto reconocido en 1 página") : qsTr("Texto reconocido en %1 páginas").arg(count))
                     : how === "stopped" ? "" : how === "nothing" ? qsTr("No se han encontrado letras") : qsTr("No se ha podido reconocer el texto")
            if (how === "done" && failures > 0) said += ". " + qsTr("Sin poder leer: %1").arg(failures)
            if (said !== "") notice.show(said, how === "done")
        }
    }
    // How it goes: under the top bar, out of the way of reading.
    Rectangle {
        id: recognizing
        objectName: "reconociendo"
        readonly property var work: window.recognitionMade ? window.reader.recognition : null
        visible: work !== null && work.total > 0
        onVisibleChanged: if (visible) placeStop.restart()
        Timer { id: placeStop; interval: 400; onTriggered: window.report("reconocer-parar", stopRecognizing) }
        z: 3
        y: window.barsShown ? topBar.height : window.statusBar
        width: parent.width; height: 52
        color: window.barColor
        Label {
            anchors { left: parent.left; leftMargin: 16 + window.safeLeft; right: stopRecognizing.left; verticalCenter: parent.verticalCenter }
            text: recognizing.visible ? qsTr("Reconociendo texto: %1 de %2").arg(Math.min(recognizing.work.pagesDone + 1, recognizing.work.total)).arg(recognizing.work.total) : ""
            elide: Text.ElideRight
            font.pixelSize: 15
            color: window.inkColor
        }
        ToolButton {
            id: stopRecognizing
            objectName: "reconocer-parar"
            anchors { right: parent.right; rightMargin: 8 + window.safeRight; verticalCenter: parent.verticalCenter }
            height: 48
            text: qsTr("Parar"); font.pixelSize: 15; font.capitalization: Font.MixedCase
            Material.foreground: window.accentColor
            onClicked: recognizing.work.cancel()
        }
        ProgressBar {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            from: 0; to: recognizing.visible ? recognizing.work.total : 1
            value: recognizing.visible ? recognizing.work.pagesDone : 0
            indeterminate: recognizing.visible && recognizing.work.total === 1
        }
    }
    Later { id: scanScreen; ScanScreen { app: window } }
    function scanPaper(at) { scanScreen.made().begin(at) }  // at: -1, a new PDF
    // The sheets scanned are in the PDF that is open: their photos can go.
    function scanPlaced() { if (scanScreen.panel !== null && scanScreen.panel.into >= 0) { scanScreen.panel.into = -1; reader.scan.forget() } }
    // Every page again, as it is now (other layers).
    function drawAgain() {
        var copy = Object.assign({}, revisions)
        for (var p = 0; p < pageCount; p++) copy[p] = (copy[p] || 0) + 1
        revisions = copy
        settled++
    }

    // Desplazamiento automático: the pages (or the text) go up by themselves.
    property bool scrolling: false
    property bool scrollPaused: false
    property int scrollSpeed: 5
    function startScrolling() {
        readerMade = true
        if (voicing) reader.reading.stop()
        clearSelection()
        picked = null
        scrollSpeed = reader.reading.scrollSpeed
        scrollPaused = false
        scrolling = true
        reader.reading.keepAwake(true)
        reader.log("Desplazamiento: sí")
    }
    function stopScrolling() {
        if (!scrolling) return
        scrolling = false
        reader.reading.keepAwake(false)
        settleTimer.restart()
        reader.log("Desplazamiento: no")
    }
    function setScrollSpeed(speed) {
        scrollSpeed = Math.max(1, Math.min(20, speed))
        reader.reading.keep("auto_scroll_speed", scrollSpeed)
        notice.show(qsTr("Velocidad: %1").arg(scrollSpeed), false)
    }
    FrameAnimation {
        running: window.scrolling && !window.scrollPaused && window.openPanel === null && Qt.application.state === Qt.ApplicationActive
        property real quiet: 0
        onTriggered: {
            var what = textOnly.opened ? textOnly.panel.view : pages
            if (what.moving || what.dragging || pinch.active) return
            // Points of the page in a second, as on the computer (a quarter more each step).
            var pace = 1.7 * Math.pow(1.25, window.scrollSpeed - 1)
            var scale = textOnly.opened ? textOnly.panel.size / 11 : pages.width * window.zoom / (window.pointWidths[pages.currentPage] || 595)
            what.contentY += pace * scale * Math.min(frameTime, 0.1)
            quiet += frameTime
            if (quiet > 1) { quiet = 0; if (!textOnly.opened) window.settled++ }
            if (what.atYEnd && (!textOnly.opened || textOnly.panel.last === window.pageCount - 1)) {
                window.stopScrolling()
                notice.show(qsTr("Has llegado al final"), false)
            }
        }
    }

    // ---- Página: which page to go to. Near the top, clear of the keyboard. ----
    Later {
        id: goTo
        AskDialog {
            id: goToPanel
            objectName: "goTo"
            modal: true
            x: (window.width - width) / 2
            y: window.statusBar + 72
            width: Math.min(window.width - 48, 360)
            property int asked: 0      // number of the article being looked for
            property string complaint  // why it did not go
            title: qsTr("Ir a…")
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: {
                pageField.text = ""
                asked = 0
                complaint = ""
                pageField.forceActiveFocus()
                Qt.inputMethod.show()
            }
            // A number is a page; the rest, a place of the document ("art. 14").
            function look() {
                var text = pageField.text.trim()
                if (text === "" || asked > 0) return
                if (/^[0-9]+$/.test(text)) {
                    var number = parseInt(text)
                    if (number < 1 || number > window.pageCount) {
                        complaint = qsTr("Hay páginas de la 1 a la %1").arg(window.pageCount)
                        return
                    }
                    goToPanel.close()
                    window.goToPage(number - 1)
                    return
                }
                asked = window.reader.goTo(text)
                complaint = asked > 0 ? "" : qsTr("Escribe un número de página o un sitio, como «art. 14»")
            }
            Connections {
                target: window.reader
                function onPlaceFound(number, page, top) {
                    if (!goToPanel.opened || number !== goToPanel.asked) return
                    goToPanel.asked = 0
                    if (page < 0) {
                        goToPanel.complaint = qsTr("«%1» no está en el documento").arg(pageField.text.trim())
                        return
                    }
                    window.holdPlace()
                    var from = window.held
                    goToPanel.close()
                    window.jumpTo(page, top)
                    window.offerWayBack(from)
                }
            }
            onClosed: { asked = 0; Qt.inputMethod.hide() }
            Column {
                width: parent.width
                spacing: 8
                TextField {
                    id: pageField
                    objectName: "pageField"
                    width: parent.width
                    font.pixelSize: 20
                    placeholderText: qsTr("Página o artículo")
                    inputMethodHints: Qt.ImhPreferNumbers | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                    onTextEdited: { goToPanel.asked = 0; goToPanel.complaint = "" }
                    onAccepted: goToPanel.look()
                }
                Label {
                    objectName: "goToHelp"
                    width: parent.width
                    wrapMode: Text.WordWrap
                    font.pixelSize: 14
                    color: goToPanel.complaint !== "" ? (window.night ? "#f2a19a" : "#b3261e") : window.mutedColor
                    text: goToPanel.asked > 0 ? qsTr("Buscando…") : goToPanel.complaint !== "" ? goToPanel.complaint
                          : qsTr("Una página de la 1 a la %1, o un sitio: «art. 14», «capítulo II», «3.2».").arg(window.pageCount)
                }
            }
            footer: DialogButtonBox {
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    objectName: "ir"
                    text: qsTr("Ir"); flat: true; focusPolicy: Qt.NoFocus
                    enabled: pageField.text.trim() !== "" && goToPanel.asked === 0
                    onClicked: goToPanel.look()
                }
            }
        }
    }

    // ---- Aspecto: white, sepia or night paper. Only the screen changes. ----
    Later {
        id: tones
        Popup {
            id: tonesPanel
            objectName: "tones"
            // Touching outside only closes it (it must not hide the bars), and the
            // page stays undimmed, to judge the paper.
            modal: true
            dim: false
            x: (window.width - window.sheetWidth) / 2
            y: window.height - height
            width: window.sheetWidth
            padding: 20
            bottomPadding: 20 + window.gestureBar
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: reportTones.restart()
            Timer {
                id: reportTones
                interval: 300
                onTriggered: {
                    for (var i = 0; i < swatches.count; i++)
                        window.report("papel-" + swatches.itemAt(i).modelData.tone, swatches.itemAt(i).children[0])
                    window.report("idioma", languageRow)
                    window.report("version", versionRow)
                    Array.from(waysToRead.children).forEach((one) => window.report(one.objectName, one))
                }
            }
            Column {
                width: parent.width
                spacing: 16
                Label {
                    text: qsTr("Aspecto de la página")
                    visible: window.height > 420
                    font.pixelSize: 18; font.bold: true
                }
                Row {
                    anchors.horizontalCenter: parent.horizontalCenter
                    spacing: 28
                    Repeater {
                        id: swatches
                        model: [
                            { tone: "claro", name: qsTr("Claro"), paper: "white", ink: "#1f1f1f" },
                            { tone: "sepia", name: qsTr("Sepia"), paper: "#f6ecd4", ink: "#3b3022" },
                            { tone: "noche", name: qsTr("Noche"), paper: "#1e2025", ink: "#d9dbe0" }
                        ]
                        delegate: Column {
                            required property var modelData
                            spacing: 6
                            Rectangle {
                                objectName: "papel-" + modelData.tone
                                width: 64; height: 64; radius: 32
                                color: modelData.paper
                                border.width: window.tone === modelData.tone ? 3 : 1
                                border.color: window.tone === modelData.tone ? window.accentColor : "#9a9a9a"
                                Label {
                                    anchors.centerIn: parent
                                    text: "Aa"
                                    font.pixelSize: 22
                                    color: modelData.ink
                                }
                                TapHandler { onTapped: window.reader.setTone(modelData.tone) }
                            }
                            Label {
                                anchors.horizontalCenter: parent.horizontalCenter
                                text: modelData.name
                                font.bold: window.tone === modelData.tone
                            }
                        }
                    }
                }
                Grid {
                    id: waysToRead
                    width: parent.width
                    columns: window.height > 420 ? 1 : 2  // on its side, height is what lacks
                    component Way: ItemDelegate {
                        id: way
                        property string iconPath
                        width: parent.width / waysToRead.columns; height: 52
                        leftPadding: 56
                        Icon { x: 16; anchors.verticalCenter: parent.verticalCenter; path: way.iconPath }
                    }
                    Way {
                        objectName: "leer-voz"
                        iconPath: window.icons.voice; text: qsTr("Leer en voz alta")
                        onClicked: { tonesPanel.close(); window.startVoice() }
                    }
                    Way {
                        objectName: "solo-texto"
                        iconPath: window.icons.lines; text: qsTr("Ver solo el texto")
                        onClicked: { tonesPanel.close(); window.startTextOnly() }
                    }
                    Way {
                        objectName: "desplazar"
                        iconPath: "M12 4v15 M6.500 13.500l5.500 5.500l5.500-5.500"; text: qsTr("Desplazamiento automático")
                        onClicked: { tonesPanel.close(); window.startScrolling() }
                    }
                }
                Grid {
                    width: parent.width
                    columns: waysToRead.columns
                    rowSpacing: 16
                    ItemDelegate {
                        id: languageRow
                        objectName: "idioma"
                        width: parent.width / waysToRead.columns
                        height: 52
                        text: qsTr("Idioma")
                        onClicked: { tonesPanel.close(); languageMenu.open() }
                        Label {
                            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
                            text: languageMenu.nameOf(window.reader.language)
                            color: window.mutedColor
                        }
                    }
                    ItemDelegate {
                        id: versionRow
                        objectName: "version"
                        width: parent.width / waysToRead.columns
                        height: 52
                        text: qsTr("Versión de Papiro")
                        onClicked: { tonesPanel.close(); newsPanel.open() }
                        Label {
                            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
                            text: window.reader.appVersion
                            color: window.mutedColor
                        }
                    }
                }
            }
        }
    }

    // ---- The language of the app. ----
    Later {
        id: languageMenu
        function nameOf(code) {
            var all = window.reader.languages
            for (var i = 0; i < all.length; i++)
                if (all[i][0] === code) return all[i][1] !== "" ? all[i][1] : qsTr("El del móvil")
            return ""
        }
        Popup {
            id: languageMenuPanel
            objectName: "languageMenu"
            modal: true
            width: Math.min(window.width - 48, 360)
            x: (window.width - width) / 2
            y: Math.max(window.statusBar, (window.height - height) / 2)
            padding: 0; topPadding: 8; bottomPadding: 8
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: reportLanguages.restart()
            Timer {
                id: reportLanguages
                interval: 300
                onTriggered: {
                    for (var i = 0; i < languageList.count; i++)
                        if (languageList.itemAtIndex(i))
                            window.report(languageList.itemAtIndex(i).objectName, languageList.itemAtIndex(i))
                }
            }
            ListView {
                id: languageList
                width: parent.width
                implicitHeight: Math.min(contentHeight, window.height - window.statusBar - window.gestureBar - 32)
                clip: true
                model: window.reader.languages
                delegate: RadioDelegate {
                    required property var modelData
                    objectName: "idioma-" + modelData[0]
                    width: languageList.width
                    height: 52
                    text: modelData[1] !== "" ? modelData[1] : qsTr("El del móvil")
                    font.pixelSize: 16
                    checked: window.reader.language === modelData[0]
                    onClicked: { languageMenuPanel.close(); window.reader.setLanguage(modelData[0]) }
                }
            }
        }
    }

    // ---- Every search result with its sentence, from the bottom. ----
    Drawer {
        id: results
        objectName: "results"
        edge: Qt.BottomEdge
        width: window.width
        height: window.height * (window.width > window.height ? 0.8 : 0.6)
        dragMargin: 0
        background: Rectangle { color: window.barColor; radius: 16 }
        bottomPadding: window.gestureBar
        onOpened: {
            if (window.hitIndex >= 0) resultList.positionViewAtIndex(window.hitIndex, ListView.Center)
            reportResult.restart()
        }
        Timer {
            id: reportResult
            interval: 300
            // The result below the current one, for the emulator test.
            onTriggered: {
                var below = resultList.itemAtIndex(window.hitIndex + 1)
                if (below) window.report("resultado", below)
            }
        }
        function escaped(text) {
            return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
        }
        Label {
            id: resultsTitle
            x: 20; height: 56
            verticalAlignment: Text.AlignVCenter
            text: qsTr("%1 resultados").arg(window.hits.length)
            font.pixelSize: 18; font.bold: true
        }
        ListView {
            id: resultList
            anchors { top: resultsTitle.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
            clip: true
            model: results.visible ? window.hits : []  // not made again and again while it is not seen
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "resultado-" + index
                Accessible.name: window.spoken(contentItem)
                property int hit: index
                width: resultList.width
                highlighted: index === window.hitIndex
                leftPadding: 20; rightPadding: 20
                contentItem: Column {
                    spacing: 2
                    Label {
                        text: qsTr("Página %1").arg(modelData.page + 1)
                        font.pixelSize: 13
                        color: window.mutedColor
                    }
                    Label {
                        width: parent.width
                        textFormat: Text.StyledText
                        text: "…" + results.escaped(modelData.before) + "<b>" + results.escaped(modelData.match)
                            + "</b>" + results.escaped(modelData.after) + "…"
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        font.pixelSize: 15
                    }
                }
                onClicked: {
                    results.close()
                    window.showHit(index)
                }
            }
        }
    }

    // ---- Selected text: two handles and the menu. ----
    component SelectionHandle: Item {
        id: handle
        property bool atEnd: false
        // Where its tip goes: under the first or the last letter; it follows
        // the page when it moves or zooms.
        readonly property var tip: {
            pages.contentX; pages.contentY; window.zoom; pages.contentHeight
            var end = atEnd ? window.selLast : window.selFirst
            if (end === null) return null
            return window.sceneOf(end.page, atEnd ? end.r[2] : end.r[0], end.r[3])
        }
        visible: tip !== null && !window.drawing && !textOnly.opened
        width: window.touch; height: window.touch
        x: tip ? tip.x - width / 2 : 0
        y: tip ? tip.y : 0
        // A drop: round, with its corner pointing at the text.
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            y: 2
            width: 22; height: 22; radius: 11
            color: window.accentColor
            Rectangle { width: 11; height: 11; color: window.accentColor; x: handle.atEnd ? 0 : 11 }
        }
        // Taken at the press, so the page under it does not move instead.
        TapHandler { gesturePolicy: TapHandler.ReleaseWithinBounds }
        DragHandler {
            target: null
            dragThreshold: 2
            grabPermissions: PointerHandler.CanTakeOverFromAnything
            onActiveChanged: {
                window.handleHeld = active
                if (!active && window.sel !== null)
                    window.reader.log("Seleccionado: «" + window.selectedText() + "»")
            }
            onCentroidChanged: if (active && window.sel !== null) {
                // The finger is below the text: what counts is just above it.
                var s = centroid.scenePosition
                var place = window.placeOf(Qt.point(s.x, s.y - handle.height / 2 - 6))
                if (!place) return
                var caret = window.marks.caretAt(place.page, place.fx, place.fy)
                if (caret < 0) return
                // It may go on to another page; the two ends never cross.
                var sel = window.sel
                var next = { page: sel.page, start: sel.start, endPage: sel.endPage, stop: sel.stop }
                if (handle.atEnd) {
                    if (place.page < sel.page || (place.page === sel.page && caret <= sel.start)) return
                    next.endPage = place.page; next.stop = caret
                } else {
                    if (place.page > sel.endPage || (place.page === sel.endPage && caret >= sel.stop)) return
                    next.page = place.page; next.start = caret
                }
                window.setSelection(next)
            }
        }
    }
    SelectionHandle { id: startHandle; objectName: "asaInicio" }
    SelectionHandle { id: endHandle; objectName: "asaFin"; atEnd: true }

    // A card near what it is about: above it when there is room, else below.
    // The card of the selected text: two rows, of six and seven, on any phone held
    // upright; on its side, where height is what lacks, one row.
    readonly property bool selInOne: width > height && width >= 700
    readonly property real selSlot: Math.min(64, (width - 32) / (selInOne ? 12 : 6))
    component Card: Pane {
        id: card
        property var box: null   // {top, bottom} of what it is about, in the window
        property real below: 12  // room under it (the handles)
        visible: box !== null
        // No room above or below (a phone on its side): beside it, when it fits,
        // so that no corner of it is left under the card.
        readonly property bool above: box !== null && box.top - height - 12 > topBar.y + topBar.height
        readonly property int beside: {
            if (box === null || above || box.right === undefined || box.bottom + below + height + 8 <= window.height - bottomBar.height) return 0
            return box.right + 40 + width <= window.width ? 1 : box.left - 40 - width >= 0 ? -1 : 0
        }
        x: beside > 0 ? box.right + 32 : beside < 0 ? box.left - 32 - width : (window.width - width) / 2
        y: box === null ? 0
            : above ? box.top - height - 12
            : Math.min(box.bottom + below, window.height - bottomBar.height - height - 8)
        padding: 8
        background: Rectangle {
            color: window.barColor
            radius: 16
            border.width: 1
            border.color: window.night ? "#3a3d44" : "#d8d4cc"
        }
    }

    Card {
        id: selMenu
        objectName: "selMenu"
        below: window.touch + 8
        box: {
            pages.contentX; pages.contentY; window.zoom; pages.contentHeight
            if (textOnly.opened) return textOnly.panel.chosenBox
            if (window.selFirst === null || window.selLast === null || window.handleHeld
                    || pages.moving || pinch.active || window.drawing) return null
            var a = window.sceneOf(window.selFirst.page, window.selFirst.r[0], window.selFirst.r[1])
            var b = window.sceneOf(window.selLast.page, window.selLast.r[2], window.selLast.r[3])
            if (a && !b) b = Qt.point(a.x, window.height)  // the end is far below
            if (b && !a) a = Qt.point(b.x, 0)
            return a && b ? { top: a.y, bottom: b.y } : null
        }
        onVisibleChanged: if (visible) reportMenu.restart()
        Timer {
            id: reportMenu
            interval: 300
            onTriggered: {
                for (var i = 0; i < selColours.count; i++)
                    window.report("color-" + i, selColours.itemAt(i))
                for (var j = 0; j < selButtons.children.length; j++)
                    window.report(selButtons.children[j].objectName, selButtons.children[j])
            }
        }
        Grid {
            columns: window.selInOne ? 2 : 1
            verticalItemAlignment: Grid.AlignVCenter
            rowSpacing: 4
            // One touch highlights in that colour.
            Row {
                Repeater {
                    id: selColours
                    model: window.marks.colors
                    delegate: ToolButton {
                        required property string modelData
                        required property int index
                        objectName: "color-" + index
                        Accessible.name: window.colourName(modelData)
                        width: window.selSlot; height: window.touch + 8
                        contentItem: Item {
                            Rectangle {
                                anchors.centerIn: parent
                                width: 32; height: 32; radius: 16
                                color: modelData
                                border.width: 1; border.color: "#33000000"
                            }
                        }
                        onClicked: window.markSelection("highlight", modelData)
                    }
                }
                ToolButton {
                    objectName: "color-otro"
                    width: window.selSlot; height: window.touch + 8
                    Accessible.name: qsTr("Otro color")
                    contentItem: Item { Icon { anchors.centerIn: parent; path: "M12 5v14 M5 12h14" } }
                    onClicked: window.askColour(window.zoneColour, (c) => window.markSelection("highlight", c))
                }
            }
            // On a narrow phone, in two lines: seven names do not fit in one.
            Grid {
                id: selButtons
                readonly property int buttons: width / 7 < 53 ? 4 : 7
                columns: buttons
                width: window.selSlot * 6
                BarButton {
                    objectName: "subrayar"
                    iconPath: "M7 4v7a5 5 0 0 0 10 0V4 M5 20h14"; label: qsTr("Subrayar")
                    onClicked: window.markSelection("underline", window.penColour)
                }
                BarButton {
                    objectName: "ondulado"
                    iconPath: "M7 3v6a5 5 0 0 0 10 0V3 M3 19c1.500-3 3-3 4.500 0s3 3 4.500 0s3-3 4.500 0s3 3 4.500 0"; label: qsTr("Ondulado")
                    onClicked: window.markSelection("squiggly", window.penColour)
                }
                BarButton {
                    objectName: "tachar"
                    iconPath: "M4 12h16 M16.500 7.500c-.5-2-2.300-3-4.500-3s-4.500 1-4.500 3.500 M7.500 16c.5 2.300 2.300 3.500 4.500 3.500s4.500-1.200 4.500-3.500"; label: qsTr("Tachar")
                    onClicked: window.markSelection("strikeout", window.penColour)
                }
                BarButton {
                    objectName: "nota"
                    iconPath: window.icons.note; label: qsTr("Nota")
                    onClicked: window.noteForSelection()
                }
                BarButton {
                    objectName: "enlace"
                    iconPath: window.icons.link; label: qsTr("Enlace")
                    onClicked: window.linkSelection()
                }
                BarButton {
                    objectName: "traducir"
                    iconPath: window.icons.translate; label: qsTr("Traducir")
                    onClicked: translatePanel.made().ask()
                }
                BarButton {
                    objectName: "copiar"
                    iconPath: window.icons.copy; label: qsTr("Copiar")
                    onClicked: window.copySelection()
                }
            }
        }
    }

    // What is being placed: one finger moves it, a touch on the page brings it
    // there, its corner makes it bigger. The page under it can still be moved.
    Item {
        id: stamp
        objectName: "stamp"
        visible: window.signing && !resting
        height: width * ratio
        property real ratio: 0.4
        property real least: 60
        property string source: ""
        property bool resting: false  // a mark was just put: hidden till the next touch
        readonly property bool small: width < 56 || height < 40  // for a finger: more room around it
        function goTo(point) {
            x = point.x - width / 2
            y = point.y - height / 2
            within()
            if (resting) { resting = false; reportBars.restart() }
        }
        function within() {
            x = Math.max(-width / 3, Math.min(window.width - width * 2 / 3, x))
            y = Math.max(window.topCover, Math.min(window.height - bottomBar.height - height, y))
        }
        Rectangle {
            anchors { fill: parent; margins: stamp.small ? -5 : -8 }
            color: Qt.alpha(window.accentColor, 0.10)
            border.width: 2; border.color: window.accentColor
            radius: 6
        }
        // (Without mipmap: on Android the smaller copies came out empty, and it was seen grey or washed out.)
        Image { anchors.fill: parent; source: stamp.source; cache: false; smooth: true }
        MarkIcon { anchors.fill: parent; visible: window.placingMark; kind: window.placing }
        Label {
            anchors.fill: parent
            visible: window.placing === "today"
            text: window.reader.forms.today
            color: "#1a1a1a"
            font.pixelSize: 100; fontSizeMode: Text.Fit; minimumPixelSize: 4
            verticalAlignment: Text.AlignVCenter
        }
        MouseArea {
            anchors { fill: parent; margins: stamp.small ? -28 : -12 }
            preventStealing: true
            property point from
            onPressed: (mouse) => from = Qt.point(mouse.x, mouse.y)
            onPositionChanged: (mouse) => {
                stamp.x += mouse.x - from.x
                stamp.y += mouse.y - from.y
                stamp.within()
            }
        }
        Rectangle {
            id: stampCorner
            objectName: "firma-esquina"
            width: 28; height: 28; radius: 14
            readonly property real away: stamp.small ? 22 : 8  // clear of a small one
            x: parent.width + away - width / 2; y: parent.height + away - height / 2
            color: window.accentColor
            border.width: 2; border.color: "white"
            MouseArea {
                anchors { fill: parent; margins: -12 }
                preventStealing: true
                onPositionChanged: (mouse) => {
                    var p = mapToItem(stamp, mouse.x, mouse.y)
                    stamp.width = Math.max(stamp.least, Math.min(window.width * 0.95, p.x - stampCorner.away))
                    stamp.within()
                }
            }
        }
    }

    // The paragraph being moved: a finger takes it, its right edge makes it
    // wider or narrower.
    Item {
        id: mover
        objectName: "mover"
        visible: window.moving !== null
        property real wide: 0.5  // as a fraction of the page
        readonly property var box: window.moving ? window.moving.box : [0, 0, 1, 1]
        readonly property real sheet: pages.width * window.zoom
        width: wide * sheet
        height: Math.max(12, (box[3] - box[1]) * sheet * (window.moving ? window.ratios[window.moving.page] : 1))
        Timer {
            id: reportMover
            interval: 300
            onTriggered: { window.report("mover", mover); window.report("mover-borde", moverEdge) }
        }
        Rectangle {
            anchors { fill: parent; margins: -4 }
            color: window.night ? "#e62a2d33" : "#e6ffffff"
            border.width: 2; border.color: window.accentColor
            radius: 6
        }
        Item {
            anchors.fill: parent
            clip: true
            Image {
                width: (mover.box[2] - mover.box[0]) * mover.sheet; height: mover.height
                cache: false; asynchronous: true
                visible: window.moving !== null && !window.moving.new
                source: !visible ? "" : "image://pdf/tile/" + window.tone + "/" + window.moving.page + "/"
                    + Math.round(mover.sheet * window.dpr) + "/" + mover.box.map(function (v) { return v.toFixed(5) }).join("/")
                    + "/" + (window.revisions[window.moving.page] || 0) + "/" + window.reader.key
            }
        }
        MouseArea {
            anchors { fill: parent; margins: -14 }
            preventStealing: true
            property point from
            onPressed: (mouse) => from = Qt.point(mouse.x, mouse.y)
            onPositionChanged: (mouse) => {
                mover.x += mouse.x - from.x
                mover.y = Math.max(window.topCover, Math.min(window.height - bottomBar.height - 20, mover.y + mouse.y - from.y))
            }
        }
        Rectangle {
            id: moverEdge
            objectName: "mover-borde"
            width: 14; height: 34; radius: 7
            x: parent.width + 4 - width / 2; y: (parent.height - height) / 2
            color: window.accentColor
            border.width: 2; border.color: "white"
            MouseArea {
                anchors { fill: parent; margins: -14 }
                preventStealing: true
                onPositionChanged: (mouse) => {
                    var p = mapToItem(mover, mouse.x, mouse.y)
                    mover.wide = Math.max(0.06, Math.min(1, (p.x - 4) / mover.sheet))
                }
            }
        }
    }
    // A change that takes a while says so.
    BusyIndicator {
        anchors.centerIn: parent
        running: window.changingText && !textEditor.opened
        visible: running
    }

    // Something marked or drawn, touched: what it is, and Borrar.
    Card {
        id: markMenu
        objectName: "markMenu"
        box: {
            pages.contentX; pages.contentY; window.zoom; pages.contentHeight
            if (window.picked === null || pages.moving || pinch.active || pieceFrame.held || pieceLook.opened) return null
            var top = 1, bottom = 0, left = 1, right = 0
            for (var i = 0; i < window.picked.rects.length; i++) {
                left = Math.min(left, window.picked.rects[i][0])
                right = Math.max(right, window.picked.rects[i][2])
                top = Math.min(top, window.picked.rects[i][1])
                bottom = Math.max(bottom, window.picked.rects[i][3])
            }
            var a = window.sceneOf(window.picked.page, left, top)
            var b = window.sceneOf(window.picked.page, right, bottom)
            // Clear of the handles.
            var room = window.picked.movable ? pieceFrame.padY + 14 : 0
            return a && b ? { top: a.y - room, bottom: b.y + room, left: a.x, right: b.x } : null
        }
        onVisibleChanged: if (visible) reportPicked.restart()
        Timer {
            id: reportPicked
            interval: 300
            onTriggered: {
                for (var j = 0; j < pickedButtons.children.length; j++)
                    window.report(pickedButtons.children[j].objectName, pickedButtons.children[j])
                for (j = 0; j < pictureButtons.children.length; j++)
                    window.report(pictureButtons.children[j].objectName, pictureButtons.children[j])
                for (var i = 0; i < markColours.count; i++) window.report("cambiar-" + i, markColours.itemAt(i))
            }
        }
        Column {
        // What is said about it.
        Label {
            id: pickedComment
            objectName: "comentario-pieza"
            readonly property bool said: window.picked !== null && (window.picked.comment !== "" || window.picked.answers > 0)
            visible: said && window.picked.kind !== "text_box"
            width: Math.max(markColours.count * (window.touch + 8), pickedButtons.width)
            leftPadding: 12; rightPadding: 12; topPadding: 6
            text: window.picked === null ? "" : window.picked.comment !== "" ? window.picked.comment
                  : qsTr("Respuestas: %1").arg(window.picked.answers)
            wrapMode: Text.Wrap; maximumLineCount: 2; elide: Text.ElideRight
            color: window.inkColor
            font.pixelSize: 15
        }
        // Another colour with one touch; the one it has is marked.
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            Repeater {
                id: markColours
                model: window.picked && window.picked.colors ? window.picked.colors : []
                delegate: ToolButton {
                    required property string modelData
                    required property int index
                    readonly property bool now: window.picked !== null && window.picked.color === modelData
                    objectName: "cambiar-" + index
                    Accessible.name: window.colourName(modelData)
                    width: window.touch + 8; height: window.touch + 8
                    contentItem: Item {
                        Rectangle {
                            anchors.centerIn: parent
                            width: 32; height: 32; radius: 16
                            color: modelData
                            border.width: now ? 3 : 1
                            border.color: now ? window.accentColor : "#33000000"
                        }
                    }
                    onClicked: window.recolorPicked(modelData)
                }
            }
        }
        Row {
            id: pickedButtons
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property int buttons: 1 + (writeButton.visible ? 1 : 0) + (lookButton.visible ? 1 : 0) + (copyPicked.visible ? 1 : 0) + (measureButton.visible ? 1 : 0)
                                           + (sayButton.visible ? 1 : 0) + (turnButton.visible ? 1 : 0)
                                           + (wholeButton.visible ? 1 : 0) + (cropButton.visible ? 1 : 0)
            width: buttons * Math.min(buttons > 3 ? 80 : 88, (window.width - 32) / buttons)
            BarButton {
                id: writeButton
                objectName: "escribir-pieza"
                visible: window.picked !== null && window.picked.editable
                iconPath: window.icons.pen; label: qsTr("Escribir")
                onClicked: window.touchPicked()
            }
            BarButton {
                id: sayButton
                objectName: "comentar"
                visible: window.picked !== null && window.picked.sayable
                iconPath: window.icons.note; label: pickedComment.said ? qsTr("Comentario") : qsTr("Comentar")
                onClicked: conversation.made().ask(window.picked.page, window.picked.name)
            }
            BarButton {
                id: turnButton
                objectName: "girar-pieza"
                visible: window.picked !== null && window.picked.turns && window.picked.movable
                iconPath: window.icons.turn; label: qsTr("Girar")
                onClicked: window.turnPicked()
            }
            BarButton {
                id: wholeButton
                objectName: "pieza-entera"
                visible: window.picked !== null && window.picked.joins === true
                iconPath: window.icons.grid; label: qsTr("Todo junto")
                onClicked: window.picked = window.reader.things.joined() || null
            }
            BarButton {
                id: cropButton
                objectName: "recortar-pieza"
                visible: window.picked !== null && window.picked.thing === "image"
                on: visible && window.picked.cropping
                iconPath: window.icons.crop; label: on ? qsTr("Listo") : qsTr("Recortar")
                onClicked: window.picked = window.reader.things.crop() || null
            }
            BarButton {
                id: lookButton
                objectName: "aspecto-pieza"
                visible: window.picked !== null && Object.keys(window.picked.look).some(
                    function (name) { return ["width", "opacity", "dashed", "fill", "arrow"].indexOf(name) >= 0 })
                iconPath: window.icons.sliders; label: qsTr("Aspecto")
                onClicked: pieceLook.open()
            }
            BarButton {
                id: measureButton
                objectName: "medida-pieza"
                visible: window.picked !== null && window.picked.measure !== undefined
                iconPath: window.icons.ruler; label: qsTr("Medida")
                onClicked: { var name = window.picked.name; window.picked = null; measuresPanel.made().ask(name) }
            }
            BarButton {
                id: copyPicked
                objectName: "duplicar"
                visible: window.picked !== null && window.picked.movable && window.picked.thing === undefined
                iconPath: window.icons.copy; label: qsTr("Duplicar")
                onClicked: window.duplicatePicked()
            }
            BarButton {
                id: removeButton
                objectName: "borrar"
                iconPath: window.icons.trash; label: qsTr("Borrar")
                onClicked: window.removePicked()
            }
        }
        // A picture of the page: what else can be done with it.
        Row {
            id: pictureButtons
            anchors.horizontalCenter: parent.horizontalCenter
            readonly property int buttons: 4
            visible: window.picked !== null && window.picked.thing === "image" && !window.picked.cropping
            width: buttons * Math.min(80, (window.width - 32) / buttons)
            BarButton {
                objectName: "pieza-otra"
                iconPath: window.icons.swap; label: qsTr("Cambiar")
                onClicked: otherPicker.open()
            }
            BarButton {
                objectName: "pieza-espejo"
                iconPath: window.icons.mirror; label: qsTr("Espejo")
                onClicked: if (window.reader.things.turn("mirror")) window.holdAgain()
            }
            BarButton {
                objectName: "pieza-delante"
                iconPath: window.icons.front; label: qsTr("Delante")
                onClicked: if (window.reader.things.order(true)) window.holdAgain()
            }
            BarButton {
                objectName: "pieza-detras"
                iconPath: window.icons.behind; label: qsTr("Detrás")
                onClicked: if (window.reader.things.order(false)) window.holdAgain()
            }
        }
        }
    }

    FileDialog {
        id: otherPicker
        title: qsTr("Elegir una imagen")
        nameFilters: imagePicker.nameFilters
        onAccepted: { notice.show(qsTr("Poniendo la imagen…"), false); window.reader.swapImage(selectedFile.toString()) }
    }

    // How what is held is drawn.
    Later {
        id: pieceLook
        LookPanel {
            id: pieceLookPanel
            objectName: "pieceLook"
            app: window
            names: "aspecto"
            // What changes is seen while it changes: above the panel.
            onAboutToShow: {
                var it = window.picked, a = window.sceneOf(it.page, 0, it.box[1]), b = window.sceneOf(it.page, 0, it.box[3])
                atRight = (it.box[0] + it.box[2]) / 2 < 0.5
                var under = a && b ? Math.min(b.y + 24 - (y - 8), a.y - window.topCover - 24) : 0
                if (under > 0) pages.contentY = window.clampY(pages.contentY + under)
            }
            colours: window.picked ? window.picked.colors : []
            colour: window.picked ? window.picked.color : ""
            look: window.picked ? window.picked.look : ({})
            onColoured: (value) => window.recolorPicked(value)
            onChosen: (name, value) => window.restylePicked(name, value)
        }
    }
    Later { id: colourPanel; ColourPanel { app: window } }
    Later { id: toolTray; ToolTray { app: window } }

    // The colour and the thickness of what is in hand, over the bottom bar.
    Later {
        id: penColours
        LookPanel {
            id: penColoursPanel
            objectName: "penColours"
            app: window
            colours: window.tool === "zone" ? window.marks.colors : window.marks.penColors
            colour: window.tool === "zone" ? window.zoneColour : window.penColour
            look: {
                if (window.tool === "zone" || window.tool === "text") return ({})
                if (window.tool === "callout") return ({ width: window.penPoints[window.penWidth] })
                var it = { width: window.penPoints[window.penWidth], opacity: window.penOpacity }
                if (window.tool !== "pen") it.dashed = window.penDashed
                if (["box", "oval", "triangle", "rhombus", "polygon", "cloud"].indexOf(window.tool) >= 0) it.fill = window.penFilled
                return it
            }
            onColoured: (value) => {
                if (window.tool === "zone") window.zoneColour = value
                else window.penColour = value
                window.erasing = false
                window.reader.log("Color del lápiz: " + value)
            }
            onChosen: (name, value) => {
                if (name === "width") window.penWidth = window.penPoints.indexOf(value)
                else if (name === "opacity") window.penOpacity = value
                else if (name === "dashed") window.penDashed = value
                else window.penFilled = value
                window.erasing = false
                window.reader.log("Trazo: " + name + " " + value)
            }
        }
    }

    Later { id: conversation; Conversation { app: window; onDone: window.holdAgain() } }
    Later { id: linkEditor; LinkEditor { app: window } }
    Later { id: textEditor; TextEditor { app: window } }

    // ---- A note: write it, read it, change it or remove it. Near the top,
    // clear of the keyboard. ----
    Later {
        id: noteEditor
        AskDialog {
            id: noteEditorPanel
            objectName: "noteEditor"
            property var place: null  // a new note: {page, fx, fy}
            property var note: null   // a note that is there: {page, name, text}
            property bool thrownAway: false  // "Cancelar" or "Borrar", on purpose
            function openNew(at) {
                place = at
                note = null
                noteText.text = ""
                open()
                window.reader.log("Nota nueva en la página " + (at.page + 1))
            }
            function openNote(found) {
                place = null
                note = found
                noteText.text = found.text
                open()
                window.reader.log("Nota abierta: «" + found.text.slice(0, 40) + "»")
            }
            modal: true
            x: (window.width - width) / 2
            y: window.statusBar + 56
            width: Math.min(window.width - 32, 420)
            title: note ? qsTr("Nota") : qsTr("Nota nueva")
            background: Rectangle { color: window.barColor; radius: 16 }
            onAboutToShow: thrownAway = false
            onOpened: {
                // Later: the popup gives the focus back to the last button pressed in it.
                Qt.callLater(function () {
                    noteText.forceActiveFocus()
                    noteText.cursorPosition = noteText.length
                })
                Qt.inputMethod.show()
                reportNote.restart()
            }
            onClosed: {
                Qt.inputMethod.hide()
                draftTimer.stop()
                // Closed with Back or touching outside: what was written stays.
                if (!thrownAway && noteText.text.trim() !== "") keep()
                window.marks.noteDraft(-1, 0, 0, "", "")  // kept or thrown away: no draft any more
            }
            Timer {
                id: draftTimer
                interval: 2000
                onTriggered: {
                    var n = noteEditorPanel.note, p = noteEditorPanel.place
                    if (n) window.marks.noteDraft(n.page, 0, 0, n.name, noteText.text)
                    else if (p) window.marks.noteDraft(p.page, p.fx, p.fy, "", noteText.text)
                }
            }
            Timer {
                id: reportNote
                interval: 400
                onTriggered: {
                    window.report("guardarNota", saveNote)
                    window.report("borrarNota", removeNote)
                }
            }
            ScrollView {
                width: parent.width
                // Implicit: the dialog makes itself as tall as this says, not as its height.
                implicitHeight: Math.min(200, Math.max(96, noteText.implicitHeight))
                height: implicitHeight
                TextArea {
                    id: noteText
                    objectName: "noteText"
                    // What is written is kept apart every two seconds: if the app
                    // is closed by force, the note comes back.
                    onTextChanged: if (noteEditorPanel.opened) draftTimer.restart()
                    placeholderText: qsTr("Escribe la nota")
                    wrapMode: TextEdit.Wrap
                    font.pixelSize: 17
                }
            }
            footer: DialogButtonBox {
                Button {
                    id: removeNote
                    objectName: "borrarNota"
                    visible: noteEditorPanel.note !== null
                    text: qsTr("Borrar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
                    onClicked: {
                        var n = noteEditorPanel.note
                        noteEditorPanel.thrownAway = true
                        noteEditorPanel.close()
                        if (window.marks.remove(n.page, n.name)) notice.show(qsTr("Nota borrada"))
                    }
                }
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    onPressed: noteEditorPanel.thrownAway = true
                    onCanceled: noteEditorPanel.thrownAway = false
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    id: saveNote
                    objectName: "guardarNota"
                    text: qsTr("Guardar"); flat: true; focusPolicy: Qt.NoFocus
                    enabled: noteText.text.trim() !== "" || noteEditorPanel.note !== null
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                }
            }
            onAccepted: if (note && noteText.text.trim() === "") {
                thrownAway = true
                if (window.marks.remove(note.page, note.name)) notice.show(qsTr("Nota borrada"))
            }
            function keep() {
                if (note) {
                    if (noteText.text.trim() !== note.text.trim()
                               && window.marks.editNote(note.page, note.name, noteText.text)) {
                        notice.show(qsTr("Nota cambiada"))
                    }
                } else if (place && window.marks.addNote(place.page, place.fx, place.fy, noteText.text)) {
                    notice.show(qsTr("Nota puesta"))
                    var at = window.sceneOf(place.page, place.fx, place.fy)  // for the emulator test
                    if (at) window.reader.log("Sitio nota " + Math.round(at.x * window.dpr) + " "
                                              + Math.round(at.y * window.dpr))
                }
            }
        }
    }

    // ---- Página: every page small, to see where one is and jump with a touch.
    // and to put them in order.
    Later { id: thumbs; PagesPanel { app: window } }

    // ---- The document's menu, from the bottom (touching its name). ----
    function sizeText(bytes) {
        if (bytes >= 1048576) return qsTr("%1 MB").arg((bytes / 1048576).toLocaleString(Qt.locale(), "f", 1))
        return qsTr("%1 kB").arg(Math.max(1, Math.round(bytes / 1024)))
    }
    function whenText(ms) {
        return new Date(ms).toLocaleString(Qt.locale(), "d MMM yyyy, HH:mm")
    }
    property var versionList: []
    property var asideList: []
    // Rellenar con mis datos, when there are those of more than one.
    Popup {
        id: whoseData
        objectName: "whoseData"
        property var given: []
        modal: true
        x: (window.width - window.sheetWidth) / 2
        y: window.height - height
        width: window.sheetWidth
        height: Math.min(implicitHeight, window.height - window.statusBar - 24)
        padding: 8
        bottomPadding: 8 + window.gestureBar
        background: Rectangle { color: window.barColor; radius: 16 }
        contentItem: ListView {
            implicitHeight: contentHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            header: Label {
                width: ListView.view.width
                padding: 12
                text: qsTr("¿Con los datos de quién?")
                wrapMode: Text.WordWrap
                font.pixelSize: 18; font.bold: true
                color: window.inkColor
            }
            model: whoseData.given
            delegate: ItemDelegate {
                required property var modelData
                objectName: "datos-de-" + modelData.who
                width: ListView.view.width
                text: modelData.title
                onClicked: { whoseData.close(); window.fillWithDataOf(modelData.who) }
            }
        }
    }
    // Sellos e iniciales: what to put on the page.
    Later { id: stampMenu; StampMenu { app: window } }
    Later {
        id: docMenu
        Popup {
            id: docMenuPanel
            objectName: "docMenu"
            readonly property int columns: width > 560 ? 3 : 2
            // Two by two, in groups: nearly all of it is seen at once.
            component MenuEntry: ItemDelegate {
                id: entry
                width: (docMenuPanel.width - 2 * docMenuPanel.padding) / docMenuPanel.columns
                height: 48
                leftPadding: 12; rightPadding: 6; topPadding: 0; bottomPadding: 0
                contentItem: Label {
                    text: entry.text
                    font.pixelSize: 15; font.weight: Font.Medium
                    wrapMode: Text.WordWrap
                    lineHeight: 0.9
                    verticalAlignment: Text.AlignVCenter
                    color: window.inkColor
                }
            }
            component MenuTitle: Label {
                leftPadding: 12; topPadding: 8
                font.pixelSize: 13; font.bold: true
                color: window.mutedColor
            }
            modal: true
            x: (window.width - window.sheetWidth) / 2
            y: window.height - height
            width: window.sheetWidth
            padding: 8
            bottomPadding: 8 + window.gestureBar
            background: Rectangle { color: window.barColor; radius: 16 }
            onAboutToShow: { docRoll.contentY = 0; window.asideList = window.reader.setAside() }
            onClosed: window.reader.log("Menú del documento cerrado")
            onOpened: reportDocMenu.restart()
            Timer {
                id: reportDocMenu
                interval: 300
                onTriggered: {
                    Array.from(docItems.children).forEach((one) => {
                        if (one instanceof Grid) Array.from(one.children).forEach((entry) => window.report(entry.objectName, entry))
                        else window.report(one.objectName, one)
                    })
                }
            }
            // On a phone on its side the menu is taller than the screen: it scrolls.
            height: Math.min(implicitHeight, window.height - window.statusBar - 16)
            Flickable {
                id: docRoll
                anchors.fill: parent
                implicitHeight: docItems.height
                contentHeight: docItems.height
                onMovementEnded: reportDocMenu.restart()
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                Column {
                    id: docItems
                    width: parent.width
                    Label {
                        width: parent.width
                        padding: 12
                        text: window.reader.name
                        font.pixelSize: 18; font.bold: true
                        elide: Text.ElideRight
                        color: window.inkColor
                    }
                    ItemDelegate {
                        objectName: "menu-guardar"
                        width: parent.width
                        visible: window.marks.changed
                        text: qsTr("Guardar")
                        onClicked: { docMenuPanel.close(); window.reader.save() }
                    }
                    MenuTitle { text: qsTr("Firmar y rellenar") }
                    Grid {
                        width: parent.width
                        columns: docMenuPanel.columns
                        MenuEntry {
                            objectName: "menu-firmar"
                            text: qsTr("Firmar")
                            onClicked: { docMenuPanel.close(); window.startPlacing("firma") }
                        }
                        MenuEntry {
                            objectName: "menu-sellos"
                            text: qsTr("Sellos e iniciales")
                            onClicked: { docMenuPanel.close(); stampMenu.open() }
                        }
                        MenuEntry {
                            objectName: "menu-certificado"
                            text: qsTr("Firmar con certificado")
                            onClicked: { docMenuPanel.close(); certificatePanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-firmas"
                            visible: window.reader.signed
                            text: qsTr("Comprobar firmas")
                            onClicked: { docMenuPanel.close(); signaturesPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-datos"
                            text: qsTr("Mis datos")
                            onClicked: { docMenuPanel.close(); myData.open() }
                        }
                        MenuEntry {
                            objectName: "menu-formulario"
                            visible: window.hasForm
                            text: qsTr("Datos del formulario…")
                            onClicked: { docMenuPanel.close(); window.formData() }
                        }
                        MenuEntry {
                            objectName: "menu-crear"
                            text: qsTr("Crear formulario")
                            onClicked: { docMenuPanel.close(); window.startDesigning() }
                        }
                        MenuEntry {
                            objectName: "menu-serie"
                            text: qsTr("Rellenar en serie…")
                            onClicked: { docMenuPanel.close(); seriesPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-rellenar"
                            visible: window.hasForm
                            text: qsTr("Rellenar con mis datos")
                            onClicked: { docMenuPanel.close(); window.fillWithData() }
                        }
                    }
                    MenuTitle { text: qsTr("Cambiar") }
                    Grid {
                        width: parent.width
                        columns: docMenuPanel.columns
                        MenuEntry {
                            objectName: "menu-editar"
                            text: qsTr("Editar texto")
                            onClicked: { docMenuPanel.close(); window.startEditing() }
                        }
                        MenuEntry {
                            objectName: "menu-imagenes"
                            text: qsTr("Imágenes y líneas")
                            onClicked: { docMenuPanel.close(); window.startArranging() }
                        }
                        MenuEntry {
                            objectName: "menu-reemplazar"
                            text: qsTr("Buscar y reemplazar")
                            onClicked: { docMenuPanel.close(); window.startReplacing() }
                        }
                        MenuEntry {
                            objectName: "menu-tapar"
                            text: qsTr("Tapar datos")
                            onClicked: { docMenuPanel.close(); window.startCovering() }
                        }
                        MenuEntry {
                            objectName: "menu-reconocer"
                            text: qsTr("Reconocer texto")
                            onClicked: { docMenuPanel.close(); window.recognize() }
                        }
                    }
                    MenuTitle { text: qsTr("Copias") }
                    Grid {
                        width: parent.width
                        columns: docMenuPanel.columns
                        MenuEntry {
                            objectName: "menu-compartir"
                            text: qsTr("Compartir…")
                            onClicked: {
                                docMenuPanel.close()
                                if (!window.reader.share()) notice.show(qsTr("No se ha podido compartir"), false)
                            }
                        }
                        MenuEntry {
                            objectName: "menu-enviar"
                            text: qsTr("Preparar para enviar…")
                            onClicked: { docMenuPanel.close(); sendPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-imprimir"
                            text: qsTr("Imprimir…")
                            onClicked: { docMenuPanel.close(); printPanel.made().ask(pages.currentPage) }
                        }
                        MenuEntry {
                            objectName: "menu-convertir"
                            text: qsTr("Convertir a Word, foto…")
                            onClicked: { docMenuPanel.close(); convertPanel.made().ask(pages.currentPage) }
                        }
                        MenuEntry {
                            objectName: "menu-copia"
                            text: qsTr("Guardar una copia…")
                            onClicked: { docMenuPanel.close(); copyPicker.open() }
                        }
                        MenuEntry {
                            objectName: "menu-limpia"
                            text: qsTr("Copia sin anotaciones…")
                            onClicked: { docMenuPanel.close(); cleanPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-capturar"
                            text: qsTr("Capturar una zona")
                            onClicked: { docMenuPanel.close(); capturing.made().begin([pages.currentPage]) }
                        }
                        MenuEntry {
                            objectName: "menu-versiones"
                            text: qsTr("Versiones anteriores")
                            onClicked: {
                                docMenuPanel.close()
                                window.versionList = window.reader.versions()
                                versionsDialog.open()
                            }
                        }
                    }
                    MenuTitle { text: qsTr("Documento") }
                    Grid {
                        width: parent.width
                        columns: docMenuPanel.columns
                        MenuEntry {
                            objectName: "menu-traducir"
                            text: qsTr("Traducir")
                            onClicked: { docMenuPanel.close(); translatePanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-comparar"
                            text: qsTr("Comparar con otro…")
                            onClicked: { docMenuPanel.close(); comparePanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-adjuntos"
                            text: qsTr("Archivos adjuntos")
                            onClicked: { docMenuPanel.close(); filesPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-medir"
                            text: qsTr("Medir en un plano")
                            onClicked: { docMenuPanel.close(); window.startMeasuring() }
                        }
                        MenuEntry {
                            objectName: "menu-ocultar"
                            text: window.marksHidden ? qsTr("Mostrar anotaciones") : qsTr("Ocultar anotaciones")
                            onClicked: { docMenuPanel.close(); window.hideMarks(!window.marksHidden) }
                        }
                        MenuEntry {
                            objectName: "menu-propiedades"
                            text: qsTr("Propiedades")
                            onClicked: { docMenuPanel.close(); factsPanel.made().ask() }
                        }
                        MenuEntry {
                            objectName: "menu-palabras"
                            text: qsTr("Contar palabras")
                            onClicked: { docMenuPanel.close(); window.readerMade = true; countPanel.made().ask(window.sel) }
                        }
                        MenuEntry {
                            objectName: "menu-capas"
                            visible: window.reader.hasLayers
                            text: qsTr("Capas")
                            onClicked: { docMenuPanel.close(); window.readerMade = true; layersPanel.open() }
                        }
                    }
                    SwitchDelegate {
                        id: autoSaveSwitch
                        objectName: "menu-guardar-solo"
                        width: parent.width
                        leftPadding: 12
                        text: qsTr("Guardar solo mientras trabajo")
                        checked: window.reader.autoSave
                        contentItem: Label {  // two lines rather than cut
                            rightPadding: autoSaveSwitch.indicator.width + autoSaveSwitch.spacing
                            text: autoSaveSwitch.text
                            font: autoSaveSwitch.font
                            wrapMode: Text.WordWrap
                            verticalAlignment: Text.AlignVCenter
                            color: autoSaveSwitch.enabled ? window.inkColor : window.mutedColor
                        }
                        enabled: !window.reader.signed
                        onToggled: {
                            window.reader.autoSave = checked
                            if (checked) window.saveByItself()
                        }
                        Accessible.description: help.text
                    }
                    Label {
                        id: help
                        width: parent.width
                        leftPadding: 12; rightPadding: 16; bottomPadding: 8
                        wrapMode: Text.WordWrap
                        font.pixelSize: 13
                        opacity: 0.7
                        color: window.inkColor
                        text: window.reader.signed
                              ? qsTr("Este PDF está firmado: solo se guarda cuando tú lo pides.")
                              : qsTr("Guarda el PDF tras un rato sin cambios y al salir de la app. Siempre puedes volver a una versión anterior.")
                    }
                    ItemDelegate {
                        objectName: "menu-apartados"
                        width: parent.width
                        visible: window.asideList.length > 0
                        text: qsTr("Cambios que no guardaste (%1)").arg(window.asideList.length)
                        onClicked: { docMenuPanel.close(); asideDialog.open() }
                    }
                }
                // There is more below.
                Item {
                    objectName: "menu-sigue"
                    parent: docRoll  // over what scrolls
                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
                    height: 44
                    visible: !docRoll.atYEnd && docRoll.contentHeight > docRoll.height + 4
                    Rectangle {
                        anchors.fill: parent
                        gradient: Gradient {
                            GradientStop { position: 0; color: Qt.rgba(window.barColor.r, window.barColor.g, window.barColor.b, 0) }
                            GradientStop { position: 0.75; color: window.barColor }
                        }
                    }
                    Icon { anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom } path: window.icons.down }
                    Accessible.ignored: true
                }
            }
        }
    }
    function formData() { formPanel.made().ask() }
    Later { id: formPanel; FormPanel { app: window; onTold: (text) => notice.show(text, false) } }
    Later { id: seriesPanel; SeriesPanel { app: window; onTold: (text) => notice.show(text, false) } }
    Later {
        id: convertPanel
        ConvertPanel {
            app: window
            onKept: notice.show(qsTr("Guardado"), false)
            onRecognize: recognizePanel.made().ask(pages.currentPage)
        }
    }
    Later { id: sendPanel; SendPanel { app: window; onKept: notice.show(qsTr("Copia guardada"), false) } }
    FileDialog {
        id: copyPicker
        title: qsTr("Guardar una copia")
        fileMode: FileDialog.SaveFile
        defaultSuffix: "pdf"
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        selectedFile: window.reader.name + ".pdf"
        onAccepted: {
            if (window.reader.saveCopy(selectedFile.toString())) notice.show(qsTr("Copia guardada"), false)
            else notice.show(qsTr("No se ha podido guardar la copia"), false)
        }
    }
    // Earlier versions: how the PDF was before each first Guardar of a day of
    // work. Going back to one keeps how it is now as one more version.
    Later {
        id: versionsDialog
        AskDialog {
            id: versionsDialogPanel
            objectName: "versionsDialog"
            property int chosen: -1
            modal: true
            x: (window.width - width) / 2
            y: window.statusBar + 56
            width: Math.min(window.width - 32, 420)
            title: chosen < 0 ? qsTr("Versiones anteriores") : qsTr("¿Volver a esta versión?")
            background: Rectangle { color: window.barColor; radius: 16 }
            onAboutToShow: chosen = -1
            onOpened: reportVersions.restart()
            Timer {
                id: reportVersions
                interval: 300
                onTriggered: {
                    if (versionRows.count > 0) window.report("version-0", versionRows.itemAtIndex(0))
                    window.report("volver-version", backToVersion)
                }
            }
            Column {
                width: parent.width
                spacing: 8
                Label {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    color: window.inkColor
                    visible: versionsDialogPanel.chosen < 0
                    text: window.versionList.length === 0
                          ? qsTr("Todavía no hay ninguna. Cada vez que guardas por primera vez al abrir el documento, se guarda aparte cómo estaba.")
                          : qsTr("Cómo estaba el PDF antes de guardar. Toca una para volver a ella.")
                }
                ListView {
                    id: versionRows
                    width: parent.width
                    height: Math.min(contentHeight, window.height * 0.45)
                    clip: true
                    visible: versionsDialogPanel.chosen < 0
                    model: window.versionList
                    delegate: ItemDelegate {
                        required property var modelData
                        required property int index
                        objectName: "version-" + index
                        width: versionRows.width
                        text: window.whenText(modelData.when) + " · " + window.sizeText(modelData.size)
                        onClicked: versionsDialogPanel.chosen = modelData.index
                    }
                }
                Label {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    color: window.inkColor
                    visible: versionsDialogPanel.chosen >= 0
                    text: (versionsDialogPanel.chosen >= 0
                           ? qsTr("El PDF volverá a como estaba el %1.").arg(window.whenText(window.versionList[versionsDialogPanel.chosen].when))
                           : "")
                          + " " + qsTr("Cómo está ahora se guarda también como versión, así que puedes volver.")
                          + (window.marks.changed ? " " + qsTr("Lo que no has guardado se aparta y lo puedes recuperar.") : "")
                }
            }
            footer: DialogButtonBox {
                Button {
                    text: versionsDialogPanel.chosen < 0 ? qsTr("Cerrar") : qsTr("Cancelar")
                    flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    id: backToVersion
                    objectName: "volver-version"
                    visible: versionsDialogPanel.chosen >= 0
                    text: qsTr("Volver a esta"); flat: true; focusPolicy: Qt.NoFocus
                    onVisibleChanged: if (visible) reportVersions.restart()
                    onClicked: {
                        var which = versionsDialogPanel.chosen
                        versionsDialogPanel.close()
                        if (!window.reader.restoreVersion(which)) notice.show(qsTr("No se ha podido volver a esa versión"), false)
                    }
                }
            }
        }
    }
    // Changes set aside with "No guardar": kept some days, as on the computer.
    Later {
        id: asideDialog
        AskDialog {
            id: asideDialogPanel
            objectName: "asideDialog"
            modal: true
            x: (window.width - width) / 2
            y: window.statusBar + 56
            width: Math.min(window.width - 32, 420)
            title: qsTr("Cambios que no guardaste")
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: reportAside.restart()
            Timer {
                id: reportAside
                interval: 300
                onTriggered: if (asideRows.count > 0) window.report("apartado-0", asideRows.itemAtIndex(0))
            }
            Column {
                width: parent.width
                spacing: 8
                Label {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    color: window.inkColor
                    text: qsTr("Se guardan unos días por si pulsaste «No guardar» con prisa. Toca uno para ponerlo otra vez en el documento.")
                }
                ListView {
                    id: asideRows
                    width: parent.width
                    height: Math.min(contentHeight, window.height * 0.45)
                    clip: true
                    model: window.asideList
                    delegate: ItemDelegate {
                        required property var modelData
                        required property int index
                        objectName: "apartado-" + index
                        width: asideRows.width
                        text: window.whenText(modelData.when) + " · "
                              + (modelData.count === 1 ? qsTr("1 cambio") : qsTr("%1 cambios").arg(modelData.count))
                        onClicked: {
                            asideDialogPanel.close()
                            var brought = window.reader.bringBack(modelData.index)
                            if (brought > 0)
                                notice.show(brought === 1 ? qsTr("Se ha recuperado 1 cambio")
                                                          : qsTr("Se han recuperado %1 cambios").arg(brought), false)
                            else notice.show(qsTr("No se ha podido recuperar"), false)
                        }
                    }
                }
            }
            footer: DialogButtonBox {
                Button {
                    text: qsTr("Cerrar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
            }
        }
    }

    // ---- Back with changes not saved: save them in the PDF or not. ----
    Later {
        id: saveQuestion
        AskDialog {
            id: saveQuestionPanel
            objectName: "saveQuestion"
            property bool leaving: false  // saving to leave: out of the app once saved
            modal: true
            x: (window.width - width) / 2
            y: (window.height - height) / 2
            width: Math.min(window.width - 32, 420)
            title: qsTr("¿Guardar los cambios?")
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: reportQuestion.restart()
            Timer {
                id: reportQuestion
                interval: 400
                onTriggered: {
                    window.report("pregunta-guardar", askSave)
                    window.report("pregunta-no-guardar", askDiscard)
                }
            }
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                text: qsTr("Lo que has marcado en «%1» todavía no está en el PDF.").arg(window.reader.name)
                color: window.inkColor
                font.pixelSize: 16
            }
            footer: DialogButtonBox {
                Button {
                    id: askDiscard
                    objectName: "pregunta-no-guardar"
                    text: qsTr("No guardar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.DestructiveRole
                    onClicked: {
                        saveQuestionPanel.close()
                        window.reader.discard(true)
                    }
                }
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    id: askSave
                    objectName: "pregunta-guardar"
                    text: qsTr("Guardar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                }
            }
            onAccepted: {
                leaving = true
                window.reader.save()
            }
        }
    }

    // ---- A link to the web: where it goes, before leaving the app. ----
    Later {
        id: linkQuestion
        AskDialog {
            id: linkQuestionPanel
            objectName: "linkQuestion"
            property string url
            property var place: null
            modal: true
            x: (window.width - width) / 2
            y: (window.height - height) / 2
            width: Math.min(window.width - 32, 420)
            title: url.toLowerCase().startsWith("http") ? qsTr("¿Abrir en el navegador?") : qsTr("¿Abrir el enlace?")
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: window.reader.log("Enlace fuera: " + url)
            Label {
                width: parent.width
                text: linkQuestionPanel.url
                wrapMode: Text.WrapAnywhere
                maximumLineCount: 5
                elide: Text.ElideRight
                color: window.inkColor
                font.pixelSize: 15
            }
            footer: DialogButtonBox {
                Button {
                    objectName: "cambiar-enlace"
                    text: qsTr("Cambiar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.ResetRole
                    onClicked: {
                        var at = linkQuestionPanel.place
                        linkQuestionPanel.close()
                        if (at && window.reader.links.takeAt(at.page, at.fx, at.fy)) linkEditor.made().ask(window.reader.links.now())
                    }
                }
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    objectName: "abrir-enlace"
                    text: qsTr("Abrir"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                }
            }
            onAccepted: if (!window.reader.openLink(url)) notice.show(qsTr("No se ha podido abrir el enlace"), false)
        }
    }

    // ---- A PDF that asks for its password. ----
    // The one of another PDF, not to open it: then(password).
    function askPassword(tried, then) {
        passwordDialog.made().wrong = tried
        passwordDialog.made().then = then
        passwordDialog.open()
    }
    Connections {
        target: window.reader
        function onPasswordNeeded(name, tried) {
            passwordDialog.made().name = name
            passwordDialog.made().wrong = tried
            passwordDialog.made().then = null
            passwordDialog.open()
        }
        function onSeveralArrived(urls) { manyPanel.made().receive(urls) }
        function onFault() {
            notice.offer(qsTr("Algo ha fallado. Lo que has marcado no se pierde."), qsTr("Copiar informe"), window.copyReport)
        }
        function onBringing(name) { notice.show(qsTr("Trayendo «%1»…").arg(name), false) }
        function onTurning(name) { notice.show(qsTr("Pasando «%1» a PDF…").arg(name), false) }
        function onOpenFailed(name, why) {
            notice.show(why === "other" ? qsTr("Papiro no sabe abrir «%1»").arg(name)
                        : why === "convert" ? qsTr("No se ha podido pasar «%1» a PDF").arg(name)
                        : why === "missing" ? qsTr("No se encuentra «%1»").arg(name)
                        : why === "unreachable" ? qsTr("No ha llegado «%1». Prueba a descargarlo antes en el móvil.").arg(name)
                        : why === "space" ? qsTr("No queda sitio en el móvil para «%1»").arg(name)
                        : qsTr("«%1» está dañado y no se puede abrir").arg(name), false)
        }
    }
    Later {
        id: passwordDialog
        AskDialog {
            id: passwordDialogPanel
            objectName: "passwordDialog"
            property string name
            property bool wrong: false
            property var then: null
            modal: true
            x: (window.width - width) / 2
            y: window.statusBar + 56
            width: Math.min(window.width - 32, 420)
            title: qsTr("PDF con contraseña")
            background: Rectangle { color: window.barColor; radius: 16 }
            onOpened: {
                passwordField.text = ""
                passwordField.forceActiveFocus()
                Qt.inputMethod.show()
                reportPassword.restart()
            }
            onClosed: { passwordField.text = ""; Qt.inputMethod.hide() }
            Timer { id: reportPassword; interval: 400; onTriggered: window.report("abrir-contrasena", unlockButton) }
            onAccepted: then ? then(passwordField.text) : window.reader.unlock(passwordField.text)
            Column {
                width: parent.width
                spacing: 12
                Label {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    text: passwordDialogPanel.then ? (passwordDialogPanel.wrong ? qsTr("Esa contraseña no es. Prueba otra vez.") : qsTr("Escríbela para añadir sus páginas."))
                        : passwordDialogPanel.wrong ? qsTr("Esa contraseña no es. Prueba otra vez con «%1».").arg(passwordDialogPanel.name)
                                                    : qsTr("Escribe la contraseña de «%1».").arg(passwordDialogPanel.name)
                    color: passwordDialogPanel.wrong ? (window.night ? "#f2a19a" : "#b3261e") : window.inkColor
                    font.pixelSize: 16
                }
                TextField {
                    id: passwordField
                    objectName: "passwordField"
                    width: parent.width
                    placeholderText: qsTr("Contraseña")
                    echoMode: showPassword.checked ? TextInput.Normal : TextInput.Password
                    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                    font.pixelSize: 18
                    onAccepted: if (text !== "") passwordDialogPanel.accept()
                }
                CheckBox {
                    id: showPassword
                    objectName: "ver-contrasena"
                    text: qsTr("Ver la contraseña")
                    focusPolicy: Qt.NoFocus
                }
            }
            footer: DialogButtonBox {
                Button {
                    text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                    DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
                }
                Button {
                    id: unlockButton
                    objectName: "abrir-contrasena"
                    text: passwordDialogPanel.then ? qsTr("Aceptar") : qsTr("Abrir"); flat: true; focusPolicy: Qt.NoFocus
                    enabled: passwordField.text !== ""
                    DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
                }
            }
        }
    }

    // ---- A short notice at the bottom, with Deshacer after a change. ----
    Pane {
        id: notice
        objectName: "notice"
        // Over the pages too: that panel covers the whole window.
        parent: thumbs.opened ? thumbs.panel.contentItem : window.contentItem
        z: 10
        property string message
        property bool undoable: true
        property string actionText: ""
        property var action: null  // instead of Deshacer: what its button does
        function show(text, canUndo) {
            actionText = qsTr("Deshacer")
            action = null
            say(text, canUndo !== false)
        }
        function offer(text, label, what) {
            actionText = label
            action = what
            say(text, true)
        }
        function say(text, button) {
            message = text
            undoable = button
            noticeTimer.restart()
            window.reader.log("Aviso: " + text)
            notice.Accessible.announce(text)  // who does not see the screen hears it
            reportNotice.restart()
        }
        visible: noticeTimer.running
        enabled: undoable  // only words: touches go on to the page under it
        function hush() { if (!undoable) noticeTimer.stop() }
        x: (window.width - width) / 2
        width: Math.min(window.width - 24, 560)
        // At the bottom, near the thumb, unless the card of what is held is there.
        readonly property real low: window.height - (window.barsShown ? bottomBar.height : window.safeBottom) - height - 12
        y: markMenu.visible && markMenu.y + markMenu.height > low ? window.topCover + 8 : low
        padding: 4
        leftPadding: 16
        background: Rectangle { color: window.night ? "#e3e4e8" : "#323232"; radius: 8 }
        Timer { id: noticeTimer; interval: Math.max(6000, 75 * notice.message.length) }  // time to read it and reach Deshacer
        Timer { id: reportNotice; interval: 300; onTriggered: window.report("deshacer-aviso", noticeUndo) }
        Label {
            id: noticeText
            anchors { left: parent.left; right: notice.undoable ? noticeUndo.left : parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
            text: notice.message
            wrapMode: Text.WordWrap
            color: window.night ? "#1f1f1f" : "#f2f2f2"
            font.pixelSize: 15
        }
        Button {
            id: noticeUndo
            objectName: "deshacer-aviso"
            anchors { right: parent.right; verticalCenter: parent.verticalCenter }
            visible: notice.undoable
            flat: true
            text: notice.actionText
            font.capitalization: Font.MixedCase
            Material.foreground: window.night ? "#3b6ea8" : "#8db4e2"
            onClicked: {
                noticeTimer.stop()
                if (notice.action) notice.action()
                else window.marks.undo()
            }
        }
        implicitHeight: Math.max(window.touch, noticeUndo.implicitHeight, noticeText.implicitHeight + 12) + 8
    }
}
