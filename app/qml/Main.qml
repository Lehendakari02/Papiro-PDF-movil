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
    readonly property int pageCount: reader.pageCount
    readonly property var ratios: reader.ratios()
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
    // Space taken by the system bars (status bar, gesture bar, notch).
    readonly property real safeTop: safe.SafeArea.margins.top
    readonly property real safeBottom: safe.SafeArea.margins.bottom
    // The status bar's height, remembered while it is hidden (reading with
    // the whole screen), so the page does not jump when it hides.
    property real statusBar: 0
    property real gestureBar: 0
    onSafeTopChanged: if (safeTop > statusBar) {
        var atStart = pages.contentY <= pages.originY + 1
        statusBar = safeTop
        // Known only once the window is on the screen: the first page must
        // not start under the bar.
        if (atStart && !restore.running && reader.startPage === 0) Qt.callLater(pages.positionViewAtBeginning)
    }
    onSafeBottomChanged: if (safeBottom > gestureBar) gestureBar = safeBottom
    // Hiding the bars also hides Android's (swiping from the edge brings them
    // back for a moment), like reading apps do. Only on the phone.
    onBarsShownChanged: if (Qt.platform.os === "android")
        visibility = barsShown ? Window.Windowed : Window.FullScreen
    // Grows each time the view stops moving: pages then draw their sharp piece.
    property int settled: 0
    onToneChanged: settled++

    // Android's back button (or gesture): first closes the search. It comes
    // as the Back key to the search box (see topBar); if it ever reaches the
    // window, Qt would close it, so that is covered too.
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
        if (!item || !item.visible) return
        var p = item.mapToItem(null, item.width / 2, item.height / 2)
        reader.log("Sitio " + name + " " + Math.round(p.x * dpr) + " " + Math.round(p.y * dpr))
    }
    Timer {
        id: reportBars
        interval: 1500
        onTriggered: {
            for (var i = 0; i < tools.children.length; i++)
                window.report(tools.children[i].objectName, tools.children[i])
            window.report("siguiente", next)
            window.report("anterior", previous)
            window.report("listaResultados", resultsButton)
            window.report("volver", backButton)
            window.report("abrir", openButton)
        }
    }
    onStatusBarChanged: reportBars.restart()
    onGestureBarChanged: reportBars.restart()
    onSearchingChanged: reportBars.restart()
    Component.onCompleted: {
        reportBars.restart()
        if (reader.startPage > 0) restore.start()
    }
    // Back where this document was left (once the pages are laid out).
    Timer {
        id: restore
        interval: 100
        onTriggered: {
            window.showPlace(window.reader.startPage)
            window.reader.log("Vuelve a la página " + (window.reader.startPage + 1))
        }
    }
    Timer {
        id: savePage
        interval: 1000
        onTriggered: window.reader.savePage(pages.currentPage)
    }

    // Zooms around a point of the view (pinch centre or double tap).
    function zoomTo(newZoom, cx, cy) {
        newZoom = Math.max(minZoom, Math.min(maxZoom, newZoom))
        var factor = newZoom / zoom
        var contentX = (pages.contentX + cx) * factor - cx
        var contentY = (pages.contentY + cy) * factor - cy
        zoom = newZoom
        pages.forceLayout()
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
        var covered = barsShown ? topBar.height : safeTop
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

    // ---- Search: as in the desktop program, "articulo" finds "Artículo". ----
    property bool searching: false
    property var hits: []          // [{page, rects, nextRects, before, match, after}]
    property int hitIndex: -1
    property int searchNumber: 0
    property bool searchDone: true
    property string lastQuery: ""
    property int searchFrom: 0     // the page where the search started

    function openSearch() {
        searching = true
        barsShown = true
        searchField.forceActiveFocus()
        Qt.inputMethod.show()
    }
    function closeSearch() {
        Qt.inputMethod.hide()
        searchField.text = ""
        runSearch("")
        searching = false
        pages.forceActiveFocus()
        reader.log("Búsqueda cerrada")
    }
    function runSearch(query) {
        if (query === lastQuery) return
        lastQuery = query
        hits = []
        hitIndex = -1
        searchFrom = pages.currentPage
        searchDone = query.trim() === ""
        searchNumber = reader.search(query)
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
        for (var i = 0; i < hits.length; i++) {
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
        function onSearchFound(number, page, found) {
            if (number !== window.searchNumber) return
            var first = window.hits.length
            window.hits = window.hits.concat(found)
            // Go to the first result from where the reader was.
            if (window.hitIndex < 0 && page >= window.searchFrom) window.showHit(first)
        }
        function onSearchFinished(number, total) {
            if (number !== window.searchNumber) return
            window.searchDone = true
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
        interactive: !pinch.active
        // The first page starts below the bar, but scrolls under it; the
        // last one can be scrolled above the bottom bar.
        header: Item { height: topBar.height }
        footer: Item { height: bottomBar.height + window.gap * 2 }
        property int currentPage: Math.max(0, indexAt(contentX + width / 2, contentY + height / 3))
        onCurrentPageChanged: savePage.restart()
        onContentXChanged: settleTimer.restart()
        onContentYChanged: settleTimer.restart()
        onWidthChanged: settleTimer.restart()

        delegate: Rectangle {
            id: pageItem
            required property int index
            // Not asked to Python here: while Python draws a page, a call from
            // the screen would wait for it, and the fingers would feel stuck.
            readonly property real ratio: window.ratios[index]
            width: pages.width * window.zoom
            height: width * ratio
            color: window.paperColor

            // The whole page, as wide as the screen: always there, drawn once.
            // Zoomed in it looks blurry until the sharp piece arrives.
            Image {
                // Its own property: sourceSize changes when the image arrives,
                // and the address must not follow it (a loop).
                readonly property int pixels: Math.ceil(pages.width * window.dpr)
                anchors.fill: parent
                asynchronous: true
                sourceSize.width: pixels
                source: "image://pdf/page/" + window.tone + "/" + pageItem.index + "/" + pixels
                onStatusChanged: if (status === Image.Ready && pageItem.index === 0) window.reader.firstPageShown()
            }

            // The sharp piece: only what is on the screen (and a bit around,
            // for small movements), at the real zoom. Two images take turns
            // so the old piece stays until the new one is ready.
            property int front: 0
            function refreshDetail() {
                var tl = pageItem.mapFromItem(pages, 0, 0)
                var w = pageItem.width, h = pageItem.height
                var shown = window.zoom > 1.05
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
                if (current.status === Image.Ready && current.pixels === pixels && current.tone === window.tone
                        && current.x0 <= vx0 && current.y0 <= vy0 && current.x1 >= vx1 && current.y1 >= vy1)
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
                next.wanted = "image://pdf/tile/" + window.tone + "/" + pageItem.index + "/" + pixels + "/"
                    + [next.x0, next.y0, next.x1, next.y1].map(function (v) { return v.toFixed(5) }).join("/")
            }
            Connections {
                target: window
                function onSettledChanged() { pageItem.refreshDetail() }
            }
            Component.onCompleted: if (window.zoom > 1.05) settleTimer.restart()

            component Detail: Image {
                property int turn
                property real x0; property real y0; property real x1; property real y1
                property int pixels
                property string tone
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
        }

        PinchHandler {
            id: pinch
            target: null
            property real startZoom: 1
            property real endedAt: 0
            onActiveChanged: {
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
        }

        TapHandler {
            // Qt reports the first tap of a double tap as a single tap too, so a
            // single tap waits a moment (singleTap) in case a second one comes.
            // The last finger of a pinch leaving the screen is not a tap.
            onSingleTapped: if (Date.now() - pinch.endedAt > 600) singleTap.restart()
            onDoubleTapped: (eventPoint) => {
                singleTap.stop()
                var c = pages.mapFromItem(null, eventPoint.scenePosition)
                window.animateZoomTo(window.zoom > 1.01 ? 1 : 2.5, c.x, c.y)
            }
        }
        Timer {
            id: singleTap
            interval: Qt.styleHints.mouseDoubleClickInterval
            onTriggered: {
                // While searching the bars stay: a tap only puts the keyboard away.
                if (window.searching) {
                    Qt.inputMethod.hide()
                    return
                }
                window.barsShown = !window.barsShown
                window.reader.log(window.barsShown ? "Barras: se ven" : "Barras: ocultas")
            }
        }

        onMovingChanged: if (moving) bubbleTimer.restart()
    }

    // A line icon drawn on a 24 x 24 grid (paths in SVG notation), so it is
    // sharp at any size and takes the bars' colour.
    component Icon: Shape {
        id: icon
        property string path
        property string filled: ""
        property color colour: window.inkColor
        width: 24; height: 24
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: icon.colour; strokeWidth: 2; fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathSvg { path: icon.path }
        }
        ShapePath {
            strokeColor: "transparent"; fillColor: icon.filled ? icon.colour : "transparent"
            PathSvg { path: icon.filled || "M0 0" }
        }
    }
    readonly property var icons: ({
        search: "M10.5 4a6.5 6.5 0 1 1 0 13a6.5 6.5 0 1 1 0-13z M15.3 15.3L20 20",
        outline: "M4 6.5h1.5 M8.5 6.5H20 M4 12h1.5 M8.5 12H20 M4 17.5h1.5 M8.5 17.5H20",
        page: "M6.5 3.5h7l4 4v13h-11z M13.5 3.5v4h4 M9.5 12.5h5 M9.5 16h5",
        tone: "M12 4a8 8 0 1 1 0 16a8 8 0 1 1 0-16z",
        toneFill: "M12 4a8 8 0 0 1 0 16z",
        back: "M19 12H5 M11 6l-6 6l6 6",
        open: "M3.5 6.5h6l2 2h9v10.5h-17z",
        close: "M6 6l12 12 M18 6L6 18",
        up: "M6 15l6-6l6 6",
        down: "M6 9l6 6l6-6"
    })

    // A button of the bottom bar: icon and word, the whole height for the thumb.
    component BarButton: ToolButton {
        id: barButton
        property string iconPath
        property string iconFill: ""
        property string label
        width: parent.width / 4
        height: 64
        contentItem: Item {
            Icon {
                anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 8 }
                path: barButton.iconPath; filled: barButton.iconFill
            }
            Label {
                anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 8 }
                text: barButton.label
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

    // Top bar: name and page (or the search box). Slides away with a single
    // tap. Its colour goes up under the status bar; the text stays below it.
    Rectangle {
        id: topBar
        width: parent.width
        // Back, while searching, closes the search. Both the press and the
        // release are taken: a release left over goes to Android, which then
        // sends the whole app to the background.
        Keys.onPressed: (event) => { if (event.key === Qt.Key_Back && window.searching) event.accepted = true }
        Keys.onReleased: (event) => {
            if (event.key === Qt.Key_Back && window.searching) {
                event.accepted = true
                window.closeSearch()
            }
        }
        height: 56 + window.statusBar
        y: window.barsShown ? 0 : -height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        color: window.barColor
        Item {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 56
            visible: !window.searching
            IconButton {
                id: openButton
                objectName: "abrir"
                anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.open
                onClicked: picker.open()
            }
            Label {
                anchors { left: openButton.right; right: pageButton.left; rightMargin: 4
                          verticalCenter: parent.verticalCenter }
                text: window.reader.name
                font.pixelSize: 18
                elide: Text.ElideRight
                color: window.inkColor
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
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 56
            visible: window.searching
            IconButton {
                id: backButton
                objectName: "volver"
                anchors { left: parent.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.back
                onClicked: window.closeSearch()
            }
            TextField {
                id: searchField
                objectName: "searchField"
                anchors { left: backButton.right; right: clearButton.left; verticalCenter: parent.verticalCenter }
                // Only while empty: Material would float it above the text.
                placeholderText: text === "" ? qsTr("Buscar en el documento") : ""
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
            width: parent.width
            height: 64
            visible: !window.searching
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
                onClicked: goTo.open()
            }
            BarButton {
                objectName: "aspecto"
                iconPath: window.icons.tone; iconFill: window.icons.toneFill; label: qsTr("Aspecto")
                onClicked: tones.open()
            }
        }
        Item {
            width: parent.width
            height: 64
            visible: window.searching
            // The count; touching it lists every result with its sentence.
            ToolButton {
                id: resultsButton
                objectName: "listaResultados"
                anchors { left: parent.left; leftMargin: 8; right: previous.left; verticalCenter: parent.verticalCenter }
                height: window.touch + 8
                enabled: window.hits.length > 0
                font.pixelSize: 16
                font.capitalization: Font.MixedCase
                text: window.lastQuery.trim() === "" ? qsTr("Escribe lo que buscas")
                    : !window.searchDone && window.hits.length === 0 ? qsTr("Buscando…")
                    : window.hits.length === 0 ? qsTr("No está en el documento")
                    : qsTr("%1 de %2").arg(window.hitIndex + 1).arg(window.hits.length)
                      + (window.searchDone ? "" : "…") + "   ·   " + qsTr("Lista")
                onClicked: results.open()
            }
            IconButton {
                id: previous
                objectName: "anterior"
                anchors { right: next.left; verticalCenter: parent.verticalCenter }
                iconPath: window.icons.up
                enabled: window.hits.length > 1
                onClicked: window.stepHit(-1)
            }
            IconButton {
                id: next
                objectName: "siguiente"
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
            width: 8; height: 56; radius: 4
            anchors.right: parent.right
            anchors.rightMargin: 4
            y: (drag.active ? fastScroll.dragFraction : fastScroll.fraction) * fastScroll.travel
            color: drag.active ? window.accentColor : window.night ? "#99ffffff" : "#88000000"
        }
        DragHandler {
            id: drag
            target: null
            xAxis.enabled: false
            onCentroidChanged: if (active) {
                var f = Math.max(0, Math.min(1, (centroid.position.y - thumb.height / 2) / fastScroll.travel))
                fastScroll.dragFraction = f
                pages.positionViewAtIndex(Math.round(f * (window.pageCount - 1)), ListView.Beginning)
            }
            onActiveChanged: bubbleTimer.restart()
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
    Timer { id: bubbleTimer; interval: 1200 }

    // ---- Abrir: Android's own file chooser (it also reaches Drive and others). ----
    FileDialog {
        id: picker
        title: qsTr("Abrir un PDF")
        nameFilters: [qsTr("Documentos PDF (*.pdf)")]
        onAccepted: window.reader.openUrl(selectedFile.toString())
    }

    // ---- Índice: the document's sections, from the left. ----
    // Opened with its button only: the edges belong to Android's back gesture.
    property var outlineEntries: null
    Drawer {
        id: outlinePanel
        objectName: "outlinePanel"
        edge: Qt.LeftEdge
        width: Math.min(window.width * 0.86, 380)
        height: window.height
        dragMargin: 0
        background: Rectangle { color: window.barColor }
        topPadding: window.safeTop
        bottomPadding: window.safeBottom
        // The section where the reader is: the last one that starts before.
        property int current: -1
        onAboutToShow: {
            if (window.outlineEntries === null) window.outlineEntries = window.reader.outline()
            var here = -1
            for (var i = 0; i < window.outlineEntries.length; i++)
                if (window.outlineEntries[i].page <= pages.currentPage) here = i
            current = here
            if (here >= 0) outlineList.positionViewAtIndex(here, ListView.Center)
        }
        onOpened: reportOutline.restart()
        Timer {
            id: reportOutline
            interval: 300
            // The entry in the middle of the list, for the emulator test.
            onTriggered: {
                var middle = outlineList.itemAt(10, outlineList.contentY + outlineList.height / 2)
                if (!middle) return
                window.report("apartado", middle)
                window.reader.log("Apartado en la página " + (middle.page + 1))
            }
        }
        Label {
            id: outlineTitle
            x: 20; height: 56
            verticalAlignment: Text.AlignVCenter
            text: qsTr("Índice")
            font.pixelSize: 20; font.bold: true
        }
        Label {
            anchors { top: outlineTitle.bottom; left: parent.left; right: parent.right; margins: 20 }
            visible: window.outlineEntries !== null && window.outlineEntries.length === 0
            text: qsTr("Este documento no tiene índice. Puedes ir a una página con «Página».")
            wrapMode: Text.WordWrap
            color: window.mutedColor
        }
        ListView {
            id: outlineList
            objectName: "outlineList"
            anchors { top: outlineTitle.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
            clip: true
            model: window.outlineEntries || []
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "apartado-" + index
                property int page: modelData.page
                width: outlineList.width
                height: Math.max(window.touch, implicitHeight)
                leftPadding: 20 + (modelData.level - 1) * 18
                highlighted: index === outlinePanel.current
                contentItem: Label {
                    text: modelData.title
                    font.pixelSize: modelData.level === 1 ? 17 : 16
                    font.bold: modelData.level === 1
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
                onClicked: {
                    outlinePanel.close()
                    window.goToPage(modelData.page)
                }
            }
        }
    }

    // ---- Página: which page to go to. Near the top, clear of the keyboard. ----
    Dialog {
        id: goTo
        objectName: "goTo"
        modal: true
        x: (window.width - width) / 2
        y: window.statusBar + 72
        width: Math.min(window.width - 48, 360)
        title: qsTr("Ir a la página")
        background: Rectangle { color: window.barColor; radius: 16 }
        onOpened: {
            pageField.text = ""
            pageField.forceActiveFocus()
            Qt.inputMethod.show()
        }
        onAccepted: {
            var number = parseInt(pageField.text)
            if (number >= 1) window.goToPage(number - 1)
            Qt.inputMethod.hide()
        }
        onRejected: Qt.inputMethod.hide()
        TextField {
            id: pageField
            objectName: "pageField"
            width: parent.width
            font.pixelSize: 20
            placeholderText: qsTr("De 1 a %1").arg(window.pageCount)
            inputMethodHints: Qt.ImhDigitsOnly
            validator: IntValidator { bottom: 1; top: window.pageCount }
            onAccepted: goTo.accept()
        }
        footer: DialogButtonBox {
            Button { text: qsTr("Cancelar"); flat: true; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            Button {
                text: qsTr("Ir"); flat: true
                enabled: pageField.acceptableInput
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
    }

    // ---- Aspecto: white, sepia or night paper. Only the screen changes. ----
    Popup {
        id: tones
        objectName: "tones"
        // Touching outside only closes it (it must not hide the bars), and the
        // page stays undimmed, to judge the paper.
        modal: true
        dim: false
        x: 0
        y: window.height - height
        width: window.width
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
            }
        }
        Column {
            width: parent.width
            spacing: 16
            Label {
                text: qsTr("Aspecto de la página")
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
        }
    }

    // ---- Every search result with its sentence, from the bottom. ----
    Drawer {
        id: results
        objectName: "results"
        edge: Qt.BottomEdge
        width: window.width
        height: window.height * 0.6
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
            model: window.hits
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "resultado-" + index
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
}
