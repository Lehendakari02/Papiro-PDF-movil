import QtQuick
import QtQuick.Controls
import QtQuick.Window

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

    header: ToolBar {
        height: 56
        Label {
            anchors.verticalCenter: parent.verticalCenter
            x: 16
            text: window.reader.name
            font.pixelSize: 18
            elide: Text.ElideRight
            width: parent.width - 32 - pageLabel.width
        }
        Label {
            id: pageLabel
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            text: (pages.currentPage + 1) + " / " + window.reader.pageCount
            font.pixelSize: 16
        }
    }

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
            onDoubleTapped: (eventPoint) => window.zoomTo(window.zoom > 1.01 ? 1 : 2.5,
                                                         eventPoint.position.x, eventPoint.position.y)
        }

        ScrollIndicator.vertical: ScrollIndicator { }
    }
}
