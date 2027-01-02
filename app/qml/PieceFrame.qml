import QtQuick
import QtQuick.Shapes

// What is held of the page: its frame and its handles. A finger inside moves
// it, a handle makes it bigger or takes that corner somewhere else, and the
// PDF changes when the finger lets go. It is laid exactly over its page, so
// it follows it when it moves or zooms.
Item {
    id: frame
    required property var app
    required property var pages
    readonly property var piece: app.picked && app.picked.movable ? app.picked : null
    property var live: null       // how it would be, while a finger takes it
    property int gripped: -1     // the handle the finger has (-1: all of it)
    readonly property bool held: live !== null
    readonly property var now: live || piece
    // Room between the thing and its frame: more round a small one, for the
    // finger to find its middle between the handles.
    readonly property real padX: now && now.framed ? Math.max(10, (64 - (now.box[2] - now.box[0]) * width) / 2) : 10
    readonly property real padY: now && now.framed ? Math.max(10, (64 - (now.box[3] - now.box[1]) * height) / 2) : 10
    readonly property var where: {
        pages.contentX; pages.contentY; app.zoom; pages.contentHeight; pages.width
        if (!piece) return null
        var a = app.sceneOf(piece.page, 0, 0), b = app.sceneOf(piece.page, 1, 1)
        return a && b ? { x: a.x, y: a.y, w: b.x - a.x, h: b.y - a.y } : null
    }
    objectName: "marco"
    visible: where !== null
    x: where ? where.x : 0; y: where ? where.y : 0
    width: where ? where.w : 1; height: where ? where.h : 1
    onPieceChanged: { live = null; if (piece) reportFrame.restart() }
    Timer {
        id: reportFrame
        interval: 400
        onTriggered: {
            app.report("pieza", body)
            for (var i = 0; i < grips.count; i++) app.report("asa-" + i, grips.itemAt(i))
        }
    }
    function take(handle, from, to) {
        gripped = handle
        var shape = app.pieces.drag(handle, from.x / width, from.y / height, to.x / width, to.y / height)
        if (shape) live = shape
    }
    function letGo() {
        if (live === null) return
        var changed = app.pieces.drop()
        app.holdAgain()
        if (!changed) live = null
    }

    // As it was, taken along: what has no lines of its own (a picture, a text).
    Image {
        visible: frame.held && frame.now.lines.length === 0 && !frame.piece.cropping
        x: frame.now ? frame.now.box[0] * frame.width : 0; y: frame.now ? frame.now.box[1] * frame.height : 0
        width: frame.now ? (frame.now.box[2] - frame.now.box[0]) * frame.width : 1
        height: frame.now ? (frame.now.box[3] - frame.now.box[1]) * frame.height : 1
        cache: false; asynchronous: true
        opacity: 0.85
        source: !frame.piece || frame.piece.lines.length ? "" : "image://pdf/tile/" + frame.app.tone + "/" + frame.piece.page
            + "/" + Math.round(frame.width * frame.app.dpr) + "/"
            + frame.piece.box.map(function (v) { return Math.max(0, Math.min(1, v)).toFixed(5) }).join("/")
            + "/" + (frame.app.revisions[frame.piece.page] || 0) + "/" + frame.app.reader.key
    }
    Shape {
        anchors.fill: parent
        visible: frame.held && frame.now.lines.length > 0
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: frame.piece && frame.piece.color ? frame.piece.color : frame.app.accentColor
            strokeWidth: Math.max(1.5, (frame.piece && frame.piece.look.width || 1) * frame.width
                                       / (frame.piece ? frame.app.pointWidths[frame.piece.page] : 595))
            fillColor: "transparent"
            capStyle: ShapePath.RoundCap; joinStyle: ShapePath.RoundJoin
            PathMultiline {
                paths: !frame.held ? [] : frame.now.lines.map(function (line) {
                    return line.map(function (p) { return Qt.point(p[0] * frame.width, p[1] * frame.height) })
                })
            }
        }
    }
    Rectangle {
        id: body
        x: frame.now ? frame.now.box[0] * frame.width - frame.padX : 0
        y: frame.now ? frame.now.box[1] * frame.height - frame.padY : 0
        width: frame.now ? (frame.now.box[2] - frame.now.box[0]) * frame.width + 2 * frame.padX : 1
        height: frame.now ? (frame.now.box[3] - frame.now.box[1]) * frame.height + 2 * frame.padY : 1
        radius: 4
        color: Qt.alpha(frame.app.accentColor, 0.06)
        border.width: 1.5
        border.color: Qt.alpha(frame.app.accentColor, frame.now && frame.now.framed ? 0.9 : 0.35)
        MouseArea {
            // A thin thing (a line) is also taken a little around it.
            anchors { fill: parent; leftMargin: -room(body.width); rightMargin: -room(body.width)
                      topMargin: -room(body.height); bottomMargin: -room(body.height) }
            function room(size) { return Math.max(0, (frame.app.touch - size) / 2) }
            preventStealing: true
            property point from
            property bool going: false
            onPressed: (mouse) => { from = mapToItem(frame, mouse.x, mouse.y); going = false }
            onPositionChanged: (mouse) => {
                var to = mapToItem(frame, mouse.x, mouse.y)
                if (!going && Math.hypot(to.x - from.x, to.y - from.y) < 8) return
                going = true
                frame.take(-1, from, to)
            }
            onReleased: if (going) frame.letGo(); else frame.app.touchPicked()
            onCanceled: frame.live = null
        }
    }
    component Grip: Item {
        id: grip
        property int handle
        property var spot
        property bool young: false  // the middle of a side: a corner not born yet
        width: frame.app.touch; height: frame.app.touch
        x: spot ? spot[0] * frame.width + away(spot[0], 0) - width / 2 : 0
        y: spot ? spot[1] * frame.height + away(spot[1], 1) - height / 2 : 0
        // On the frame, that is a little outside of the thing.
        function away(v, axis) {
            if (!frame.now || !frame.now.framed || handle > 5) return 0
            var low = frame.now.box[axis], high = frame.now.box[axis + 2]
            var room = axis === 0 ? frame.padX : frame.padY
            return Math.abs(v - low) < 1e-6 ? -room : Math.abs(v - high) < 1e-6 ? room : 0
        }
        Rectangle {
            anchors.centerIn: parent
            width: grip.young ? 14 : 20; height: width; radius: width / 2
            color: grip.young ? "white" : frame.app.accentColor
            border.width: 2; border.color: grip.young ? frame.app.accentColor : "white"
        }
        MouseArea {
            anchors.fill: parent
            preventStealing: true
            property point from
            onPressed: (mouse) => {
                from = mapToItem(frame, mouse.x, mouse.y)
                // A corner of a measure sticks to the plan: its lines are read.
                if (frame.piece.measure !== undefined)
                    frame.app.reader.measuring.seenAt(frame.piece.page, frame.width / frame.app.pointWidths[frame.piece.page])
            }
            onPositionChanged: (mouse) => frame.take(grip.handle, from, mapToItem(frame, mouse.x, mouse.y))
            onReleased: frame.letGo()
            onCanceled: frame.live = null
        }
    }
    Repeater {
        model: frame.piece ? frame.piece.middles.length : 0
        delegate: Grip {
            required property int index
            objectName: "medio-" + index
            handle: 1000 + index
            young: true
            opacity: frame.held ? 0 : 1  // (not taken away: a finger may have it)
            spot: frame.piece ? frame.piece.middles[index] : null
        }
    }
    Repeater {
        id: grips
        model: frame.piece ? frame.piece.handles.length : 0
        delegate: Grip {
            required property int index
            objectName: "asa-" + index
            handle: index
            spot: frame.now && index < frame.now.handles.length ? frame.now.handles[index] : null
        }
    }
}
