import QtQuick
import QtQuick.Controls
import QtQuick.Window

// Reading screen, made for fingers (see PLAN.md, M.2):
// - one finger scrolls (with inertia), two fingers zoom around the fingers;
// - a double tap zooms in where it was tapped, another one goes back;
// - a single tap hides or shows the bars, to read with the whole screen;
// - the handle on the right edge jumps through long documents, with a
//   bubble that says the page.
ApplicationWindow {
    id: window
    required property QtObject reader
    width: 412; height: 915          // a common phone, in dp
    visible: true
    title: reader.name
    color: "#E9E6E1"

    // Zoom 1 = page as wide as the screen.
    property real zoom: 1
    readonly property real minZoom: 1
    readonly property real maxZoom: 6
    readonly property real gap: 8
    property bool barsShown: true
    readonly property int touch: 48   // smallest thing a finger must hit, in dp

    // Zooms around a point of the view (pinch centre or double tap).
    function zoomTo(newZoom, cx, cy) {
        newZoom = Math.max(minZoom, Math.min(maxZoom, newZoom))
        var factor = newZoom / zoom
        var contentX = (pages.contentX + cx) * factor - cx
        var contentY = (pages.contentY + cy) * factor - cy
        zoom = newZoom
        pages.forceLayout()
        pages.contentX = Math.max(0, Math.min(contentX, pages.contentWidth - pages.width))
        pages.contentY = Math.max(0, Math.min(contentY, pages.contentHeight - pages.height))
    }

    ListView {
        id: pages
        anchors.fill: parent
        clip: true
        model: window.reader.pageCount
        spacing: window.gap
        cacheBuffer: height
        boundsBehavior: Flickable.StopAtBounds
        flickableDirection: Flickable.HorizontalAndVerticalFlick
        contentWidth: width * window.zoom
        interactive: !pinch.active
        // The first page starts below the bar, but scrolls under it.
        header: Item { height: topBar.height }
        footer: Item { height: window.gap * 4 }
        property int currentPage: Math.max(0, indexAt(contentX + width / 2, contentY + height / 3))

        delegate: Rectangle {
            required property int index
            width: pages.width * window.zoom
            height: width * window.reader.ratio(index)
            color: "white"
            Image {
                anchors.fill: parent
                asynchronous: true
                // Drawn for the real screen pixels, in steps so a pinch
                // does not redraw on every frame.
                sourceSize.width: Math.ceil(pages.width * Screen.devicePixelRatio
                                            * Math.pow(2, Math.ceil(Math.log(window.zoom) / Math.LN2)))
                source: "image://pdf/" + index + "/" + sourceSize.width
                onStatusChanged: if (status === Image.Ready && index === 0) window.reader.firstPageShown()
            }
        }

        PinchHandler {
            id: pinch
            target: null
            property real startZoom: 1
            onActiveChanged: if (active) startZoom = window.zoom
            onActiveScaleChanged: window.zoomTo(startZoom * activeScale, centroid.position.x, centroid.position.y)
        }

        TapHandler {
            // A single tap waits a moment, in case it is the first of a double tap.
            onSingleTapped: window.barsShown = !window.barsShown
            onDoubleTapped: (eventPoint) => window.zoomTo(window.zoom > 1.01 ? 1 : 2.5,
                                                         eventPoint.position.x, eventPoint.position.y)
        }

        onMovingChanged: if (moving) bubbleTimer.restart()
    }

    // Top bar: name and page. Slides away with a single tap.
    Rectangle {
        id: topBar
        width: parent.width
        height: 56
        y: window.barsShown ? 0 : -height
        Behavior on y { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
        color: "#F7F5F2"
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
            text: (pages.currentPage + 1) + " / " + window.reader.pageCount
            font.pixelSize: 16
            color: "#555"
        }
    }

    // Handle on the right edge to jump through the document. Big enough for
    // a thumb, only visible while scrolling or holding it.
    Item {
        id: fastScroll
        width: window.touch
        anchors { right: parent.right; top: topBar.bottom; bottom: parent.bottom; bottomMargin: 8 }
        readonly property bool shown: pages.moving || drag.active || bubbleTimer.running
        opacity: shown ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 200 } }
        visible: window.reader.pageCount > 3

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
                pages.positionViewAtIndex(Math.round(f * (window.reader.pageCount - 1)), ListView.Beginning)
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
