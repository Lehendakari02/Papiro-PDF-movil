import QtQuick
import QtQuick.Controls
import QtQuick.Window

// Reading screen, made for fingers (see PLAN.md, M.2):
// - one finger scrolls (with inertia), two fingers zoom around the fingers;
// - a double tap zooms in where it was tapped, another one goes back;
// - a single tap hides or shows the bars, to read with the whole screen;
// - the handle on the right edge jumps through long documents, with a
//   bubble that says the page.
// The app uses the whole screen, under Android's status bar and gesture
// bar: the top bar grows by the status bar's height (so its colour goes up
// to the edge) and nothing that must be touched sits under the system bars.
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
    color: "#E9E6E1"
    flags: Qt.Window | Qt.ExpandedClientAreaHint | Qt.NoTitleBarBackgroundHint
    // Our own items keep clear of the system bars (see `safe`).
    topPadding: 0; bottomPadding: 0; leftPadding: 0; rightPadding: 0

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
    onSafeTopChanged: if (safeTop > statusBar) {
        var atStart = pages.contentY <= pages.originY + 1
        statusBar = safeTop
        // Known only once the window is on the screen: the first page must
        // not start under the bar.
        if (atStart) Qt.callLater(pages.positionViewAtBeginning)
    }
    // Hiding the bars also hides Android's (swiping from the edge brings them
    // back for a moment), like reading apps do. Only on the phone.
    onBarsShownChanged: if (Qt.platform.os === "android")
        visibility = barsShown ? Window.Windowed : Window.FullScreen
    // Grows each time the view stops moving: pages then draw their sharp piece.
    property int settled: 0

    Item { id: safe; anchors.fill: parent }

    // Zooms around a point of the view (pinch centre or double tap).
    function zoomTo(newZoom, cx, cy) {
        newZoom = Math.max(minZoom, Math.min(maxZoom, newZoom))
        var factor = newZoom / zoom
        var contentX = (pages.contentX + cx) * factor - cx
        var contentY = (pages.contentY + cy) * factor - cy
        zoom = newZoom
        pages.forceLayout()
        pages.contentX = Math.max(pages.originX,
                                  Math.min(contentX, pages.originX + pages.contentWidth - pages.width))
        pages.contentY = Math.max(pages.originY,
                                  Math.min(contentY, pages.originY + pages.contentHeight - pages.height))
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
        // last one can be scrolled above the gesture bar.
        header: Item { height: topBar.height }
        footer: Item { height: window.gap * 4 + window.safeBottom }
        property int currentPage: Math.max(0, indexAt(contentX + width / 2, contentY + height / 3))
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
            color: "white"

            // The whole page, as wide as the screen: always there, drawn once.
            // Zoomed in it looks blurry until the sharp piece arrives.
            Image {
                anchors.fill: parent
                asynchronous: true
                sourceSize.width: Math.ceil(pages.width * window.dpr)
                source: "image://pdf/page/" + pageItem.index + "/" + sourceSize.width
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
                if (current.status === Image.Ready && current.pixels === pixels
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
                next.wanted = "image://pdf/tile/" + pageItem.index + "/" + pixels + "/"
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
                property string wanted
                // The piece keeps its place on the page while a pinch scales it.
                x: x0 * parent.width; y: y0 * parent.height
                width: (x1 - x0) * parent.width; height: (y1 - y0) * parent.height
                asynchronous: true
                cache: false
                source: wanted
                visible: wanted !== "" && parent.front === turn && status === Image.Ready
                onStatusChanged: if (status === Image.Ready && wanted !== "") parent.front = turn
            }
            Detail { id: detailA; turn: 0 }
            Detail { id: detailB; turn: 1 }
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
                window.barsShown = !window.barsShown
                window.reader.log(window.barsShown ? "Barras: se ven" : "Barras: ocultas")
            }
        }

        onMovingChanged: if (moving) bubbleTimer.restart()
    }

    // Top bar: name and page. Slides away with a single tap. Its colour goes
    // up under the status bar; the text stays below it.
    Rectangle {
        id: topBar
        width: parent.width
        height: 56 + window.statusBar
        y: window.barsShown ? 0 : -height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        color: "#F7F5F2"
        Item {
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: 56
            Label {
                anchors { left: parent.left; leftMargin: 16; right: pageLabel.left; rightMargin: 12
                          verticalCenter: parent.verticalCenter }
                text: window.reader.name
                font.pixelSize: 18
                elide: Text.ElideRight
            }
            Label {
                id: pageLabel
                anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
                text: (pages.currentPage + 1) + " / " + window.pageCount
                font.pixelSize: 16
                color: "#555"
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
                  bottomMargin: 8 + window.safeBottom }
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
            color: drag.active ? "#3B6EA8" : "#88000000"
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
            color: "#3B6EA8"
            Label {
                id: bubbleText
                anchors.centerIn: parent
                text: qsTr("Página %1").arg(pages.currentPage + 1)
                color: "white"
                font.pixelSize: 17
            }
        }
    }
    Timer { id: bubbleTimer; interval: 1200 }
}
