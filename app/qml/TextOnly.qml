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
    // Letters chosen with the finger, of one paragraph: {row, from, to}. What
    // can be done with them is the card of the pages (Main's selMenu).
    property var chosen: null
    property int touched: -1       // the row last held
    property var begun: [0, 0]     // the word it began with
    property bool choosing: false  // the finger is still down
    readonly property var chosenBox: {
        list.contentY; size
        if (!opened || chosen === null || choosing || list.moving) return null
        var item = list.itemAtIndex(chosen.row)
        if (!item) return null
        var top = item.mapToItem(null, 0, 0).y
        return { top: Math.max(app.topCover, top + item.lineAt(chosen.from) - 4), bottom: Math.min(height - 80, top + item.lineAt(chosen.to) + size * 1.6) }
    }
    function choose(row, from, to) {
        var one = words.get(row)
        chosen = { row: row, from: from, to: to }
        app.setSelection(reading.chosen(one.page, one.paragraph, from, to))
    }
    // The word there, without the signs round it.
    function wordAt(text, at) {
        var cut = /[\s.,;:()«»"“”¿?¡!…]/, from = Math.min(at, text.length - 1), to = from
        while (from > 0 && !cut.test(text[from - 1])) from--
        while (to < text.length && !cut.test(text[to])) to++
        return to > from ? [from, to] : [from, from + 1]
    }
    Connections {
        target: panel.app
        function onSelChanged() { if (panel.app.sel === null) panel.chosen = null }
    }
    Connections {
        target: panel.app.marks
        enabled: panel.opened
        function onPageChanged(page) { if (page >= panel.first && page <= panel.last) panel.reading.wantMarks(page) }
    }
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
        app.clearSelection()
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
            var lines = found.map((each, i) => ({ page: page, paragraph: i, words: each.text, heading: each.heading, top: each.top, marks: each.marks }))
            // (A page of pictures: said, so nobody looks for its text.)
            if (!lines.length) lines = [{ page: page, paragraph: 0, words: "", heading: 0, top: 0, marks: "" }]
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
        function onMarksReady(page, found) {
            for (var i = 0; i < words.count; i++)
                if (words.get(i).page === page && words.get(i).paragraph < found.length)
                    words.setProperty(i, "marks", found[words.get(i).paragraph])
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
    // The words with what is marked in them, and what is chosen.
    function dressed(text, marks, picked) {
        var cuts = [0, text.length], runs = marks === "" ? [] : marks.split(";").map((one) => one.split(","))
        runs.forEach((run) => cuts.push(+run[0], +run[1]))
        if (picked) cuts.push(picked.from, picked.to)
        cuts.sort((a, b) => a - b)
        var out = ""
        for (var i = 1; i < cuts.length; i++) {
            var from = cuts[i - 1], to = cuts[i], look = ""
            if (from === to) continue
            runs.forEach((run) => {
                if (+run[0] > from || +run[1] < to) return
                look += run[2] === "highlight" ? "background-color:" + Qt.tint(app.paperColor, Qt.alpha(run[3], 0.5)) + ";"
                      : run[2] === "strikeout" ? "text-decoration:line-through;" : "text-decoration:underline;"
            })
            if (picked && picked.from <= from && picked.to >= to)
                look += "background-color:" + Qt.tint(app.paperColor, Qt.alpha(app.accentColor, 0.4)) + ";"
            var piece = safeText(text.slice(from, to))
            out += look === "" ? piece : "<span style=\"" + look + "\">" + piece + "</span>"
        }
        return out
    }
    ListModel { id: words }
    ListView {
        id: list
        interactive: !panel.choosing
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
            required property string marks
            required property int index
            readonly property var picked: panel.chosen !== null && panel.chosen.row === index ? panel.chosen : null
            // Which letter is at a point of it, and how far down a letter is.
            // (A Text does not know; a TextEdit does, with lines not so apart.)
            function letterAt(x, y) { return measure.item ? measure.item.positionAt(x, (y - written.y) / written.lineHeight) : 0 }
            function lineAt(letter) { return written.y + (measure.item ? measure.item.positionToRectangle(letter).y * written.lineHeight : 0) }
            Loader {
                id: measure
                active: line.picked !== null || panel.touched === line.index
                sourceComponent: TextEdit {
                    opacity: 0; enabled: false; readOnly: true
                    width: written.width
                    text: line.words; textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.Wrap; font: written.font
                }
            }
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
                textFormat: line.now ? Text.StyledText : line.marks !== "" || line.picked ? Text.RichText : Text.PlainText
                text: {
                    if (line.words === "") return qsTr("Esta página no tiene texto, solo imagen.")
                    if (!line.now) return line.marks !== "" || line.picked ? panel.dressed(line.words, line.marks, line.picked) : line.words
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
        // Without lifting the finger, more words.
        PointHandler {
            id: finger
            enabled: panel.opened
            onActiveChanged: {
                if (active || !panel.choosing) return
                panel.choosing = false
                panel.app.reader.log("Seleccionado: «" + panel.app.selectedText() + "»")
            }
            onPointChanged: {
                if (!panel.choosing || panel.chosen === null) return
                var row = panel.chosen.row, item = list.itemAtIndex(row)
                if (!item) return
                var at = item.mapFromItem(null, point.scenePosition)
                var word = panel.wordAt(words.get(row).words, item.letterAt(at.x, Math.max(0, Math.min(item.height - 1, at.y))))
                var from = Math.min(word[0], panel.begun[0]), to = Math.max(word[1], panel.begun[1])
                if (from !== panel.chosen.from || to !== panel.chosen.to) panel.choose(row, from, to)
            }
        }
        TapHandler {
            onTapped: (eventPoint) => {
                if (panel.chosen !== null) { panel.app.clearSelection(); return }
                if (panel.reading.state !== "") {
                    var i = panel.at(eventPoint.scenePosition)
                    if (i >= 0) { panel.reading.startParagraph(words.get(i).page, words.get(i).paragraph); return }
                }
                panel.app.barsShown = !panel.app.barsShown
            }
            onLongPressed: {
                var i = panel.at(point.scenePosition)
                if (i < 0 || words.get(i).words === "") return
                panel.touched = i
                var item = list.itemAtIndex(i), at = item.mapFromItem(null, point.scenePosition)
                var word = panel.wordAt(words.get(i).words, item.letterAt(at.x, at.y))
                panel.begun = word
                panel.choosing = true
                panel.choose(i, word[0], word[1])
            }
        }
    }
}
