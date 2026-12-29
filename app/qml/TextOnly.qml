import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// «Solo el texto»: the PDF as running text, as big as one likes and always as
// wide as the screen. It lies over the pages; leaving it, the page read is
// there. Only the pages around are written, and more as one goes on.
Rectangle {
    id: panel
    objectName: "soloTexto"
    required property var app
    readonly property var reading: app.reader.reading
    property bool opened: false
    readonly property alias view: list
    property int first: -1     // the pages written
    property int last: -1
    property int waiting: -1   // the one asked for
    property var goal: null    // {page, paragraph} to show once written
    property int size: reading.textSize
    property bool serif: reading.textSerif
    property var said: null    // what the voice is in: {page, paragraph, from, to}
    readonly property int currentPage: {
        list.contentY; list.count
        var at = list.indexAt(list.width / 2, list.contentY + app.topCover + 40)
        return at >= 0 && at < words.count ? words.get(at).page : Math.max(0, first)
    }
    visible: opened
    anchors.fill: parent
    color: app.paperColor
    function open(page, top) {
        words.clear()
        first = last = waiting = -1
        said = null
        opened = true
        reading.wantPlace(page, top)
        app.reader.log("Solo el texto: sí")
    }
    // Back to the pages, at what was being read.
    function close() {
        var at = list.indexAt(list.width / 2, list.contentY + app.topCover + 40)
        var page = at >= 0 ? words.get(at).page : -1, top = at >= 0 ? words.get(at).top : 0  // (gone with the words)
        opened = false
        words.clear()
        if (page >= 0) app.jumpTo(page, top)
        app.reader.log("Solo el texto: no")
    }
    function firstSeen() {
        var at = list.indexAt(list.width / 2, list.contentY + app.topCover + 40)
        return at < 0 ? null : { page: words.get(at).page, paragraph: words.get(at).paragraph }
    }
    // The paragraph the finger is on.
    function at(point) {
        var p = list.contentItem.mapFromItem(null, point)
        return list.indexAt(list.width / 2, p.y)
    }
    function bigger(step) {
        var middle = list.indexAt(list.width / 2, list.contentY + app.topCover + 40)
        size = Math.max(14, Math.min(48, size + step))
        reading.keep("solo-texto/letra", size)
        list.forceLayout()
        if (middle >= 0) list.positionViewAtIndex(middle, ListView.Beginning), list.contentY -= app.topCover
        app.reader.log("Tamaño de la letra: " + size)
    }
    function show(page, paragraph) {
        if (page < first || page > last) { goal = { page: page, paragraph: paragraph }; words.clear(); first = last = waiting = -1; ask(page); return }
        for (var i = 0; i < words.count; i++)
            if (words.get(i).page === page && words.get(i).paragraph >= paragraph) break
        i = Math.min(i, words.count - 1)
        list.forceLayout()
        list.positionViewAtIndex(i, ListView.Beginning)
        list.contentY = Math.max(list.originY, list.contentY - app.topCover - 8)
    }
    function ask(page) {
        if (waiting >= 0 || page < 0 || page >= app.pageCount) return
        waiting = page
        reading.wantText(page)
    }
    // More pages, when what is written is about to end.
    function more() {
        if (!visible || first < 0 || waiting >= 0) return
        if (last < app.pageCount - 1 && list.contentY + list.height * 3 > list.originY + list.contentHeight) ask(last + 1)
        else if (first > 0 && list.contentY - list.originY < list.height) ask(first - 1)
    }
    Connections {
        target: panel.reading
        enabled: panel.visible
        function onPlaceFound(page, paragraph) { panel.goal = { page: page, paragraph: paragraph }; panel.ask(page) }
        function onTextReady(page, found) {
            if (page !== panel.waiting) return
            panel.waiting = -1
            var lines = found.map((each, i) => ({ page: page, paragraph: i, words: each.text, heading: each.heading, top: each.top }))
            // (A page of pictures: said, so nobody looks for its text.)
            if (!lines.length) lines = [{ page: page, paragraph: 0, words: "", heading: 0, top: 0 }]
            if (panel.first < 0) {
                words.append(lines)
                panel.first = panel.last = page
            } else if (page > panel.last) {
                words.append(lines)
                panel.last = page
            } else {
                // Before what is read: it stays where it is on the screen.
                var top = list.indexAt(list.width / 2, list.contentY + 1)
                if (top < 0) top = 0
                var item = list.itemAtIndex(top), off = item ? list.contentY - item.y : 0
                for (var i = lines.length - 1; i >= 0; i--) words.insert(0, lines[i])
                panel.first = page
                list.forceLayout()
                list.positionViewAtIndex(top + lines.length, ListView.Beginning)
                list.contentY += off
            }
            if (panel.goal) {
                var goal = panel.goal
                panel.goal = null
                panel.show(goal.page, goal.paragraph)
                panel.app.reader.log("Solo el texto: página " + (goal.page + 1))
            }
            Qt.callLater(panel.more)
        }
        function onPlaceChanged(page, paragraph, from, to) {
            var changed = panel.said === null || panel.said.page !== page || panel.said.paragraph !== paragraph
            panel.said = { page: page, paragraph: paragraph, from: from, to: to }
            if (!changed || list.moving) return
            for (var i = 0; i < words.count; i++) {
                if (words.get(i).page !== page || words.get(i).paragraph !== paragraph) continue
                var item = list.itemAtIndex(i)
                if (item && item.y >= list.contentY + panel.app.topCover
                    && item.y + item.height <= list.contentY + list.height - panel.app.barHeight) return
                break
            }
            panel.show(page, paragraph)
        }
        function onStateChanged() { if (panel.reading.state === "") panel.said = null }
    }
    function safeText(text) { return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;") }
    ListModel { id: words }
    ListView {
        id: list
        objectName: "soloTextoLista"
        anchors { top: parent.top; bottom: parent.bottom; horizontalCenter: parent.horizontalCenter }
        // A line no longer than some 64 letters: the eye does not get lost.
        width: Math.min(parent.width - 2 * Math.max(16, panel.app.safeLeft, panel.app.safeRight), panel.size * 34)
        model: words
        cacheBuffer: height
        boundsBehavior: Flickable.StopAtBounds
        header: Item { height: panel.app.barHeight + 24 }
        footer: Item { height: panel.app.barHeight + 40 }
        onContentYChanged: Qt.callLater(panel.more)
        delegate: Item {  // (not a Column: it places things a moment later, and the list would jump)
            id: line
            required property int page
            required property int paragraph
            required property string words
            required property int heading
            readonly property bool now: panel.said !== null && panel.said.page === page && panel.said.paragraph === paragraph
            width: list.width
            height: written.y + written.height
            Label {
                id: pageName
                visible: line.paragraph === 0
                width: parent.width
                topPadding: 20; bottomPadding: 8
                text: qsTr("Página %1").arg(line.page + 1)
                font.pixelSize: 13
                color: panel.app.mutedColor
            }
            Text {
                id: written
                y: pageName.visible ? pageName.height : 0
                width: parent.width
                bottomPadding: panel.size * 0.7
                textFormat: line.now ? Text.StyledText : Text.PlainText
                text: {
                    if (line.words === "") return qsTr("Esta página no tiene texto, solo imagen.")
                    if (!line.now) return line.words
                    var w = line.words, s = panel.said
                    return panel.safeText(w.slice(0, s.from)) + "<font color=\"" + panel.app.accentColor + "\"><b>"
                        + panel.safeText(w.slice(s.from, s.to)) + "</b></font>" + panel.safeText(w.slice(s.to))
                }
                wrapMode: Text.Wrap
                lineHeight: 1.35
                font.pixelSize: line.heading === 1 ? panel.size * 1.35 : line.heading === 2 ? panel.size * 1.18 : panel.size
                font.bold: line.heading > 0
                font.italic: line.words === ""
                font.family: panel.serif ? "serif" : Qt.application.font.family
                color: line.words === "" ? panel.app.mutedColor : panel.app.inkColor
            }
        }
        ScrollIndicator.vertical: ScrollIndicator { }
        TapHandler {
            onTapped: (eventPoint) => {
                if (panel.reading.state !== "") {
                    var i = panel.at(eventPoint.scenePosition)
                    if (i >= 0) { panel.reading.startParagraph(words.get(i).page, words.get(i).paragraph); return }
                }
                panel.app.barsShown = !panel.app.barsShown
            }
            onLongPressed: {
                var i = panel.at(point.scenePosition)
                if (i < 0 || words.get(i).words === "") return
                panel.reading.copyText(words.get(i).words)
                panel.app.tell(qsTr("Párrafo copiado"))
            }
        }
    }
}
