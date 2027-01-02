import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// Índice: where to go in the document. Three lists: its own sections, the
// person's bookmarks, and everything marked or written, which can be seen by
// colour and from which "Modo repaso" starts.
// Opened with its button only: the edges belong to Android's back gesture.
Drawer {
    id: panel
    required property var app
    required property int page          // the page being read
    objectName: "outlinePanel"
    edge: Qt.LeftEdge
    width: Math.min(app.width * 0.9, 420)
    height: app.height
    dragMargin: 0
    background: Rectangle { color: panel.app.barColor }
    topPadding: app.safeTop
    bottomPadding: app.safeBottom
    leftPadding: app.safeLeft

    property var sections: null
    property int current: -1            // the section being read: the last one that starts before
    property var marks: []              // the bookmarks
    property var written: ({ items: [], colors: [] })
    property string colour: ""          // only what has this colour ("" = all)
    readonly property var shown: written.items.filter(function (e) { return colour === "" || e.color === colour })
    readonly property int highlighted: written.items.filter(function (e) { return e.kind === "highlight" }).length

    // «Cambiar el índice»: each section with what can be done with it.
    property bool changing: false
    property string chosen: ""          // the place of the one being changed
    onAboutToShow: {
        readSections()
        if (current >= 0) outlineList.positionViewAtIndex(current, ListView.Center)
        refresh()
    }
    onClosed: { changing = false; chosen = "" }
    function readSections() {
        if (sections === null) sections = changing ? app.reader.contents.sections() : app.reader.outline()
        var here = -1
        for (var i = 0; i < sections.length; i++) if (sections[i].page <= page) here = i
        current = here
    }
    function readAgain() {
        var at = outlineList.contentY
        sections = null
        if (!opened) return
        readSections()
        outlineList.forceLayout()
        outlineList.contentY = Math.max(outlineList.originY, Math.min(at, outlineList.originY + outlineList.contentHeight - outlineList.height))
    }
    function change(on) {
        changing = on
        chosen = ""
        app.reader.log("Cambiar el índice: " + (on ? "sí" : "listo"))
        readAgain()
        places.restart()
    }
    // What a button of a section does. Here and not in the button, which goes
    // with the change: the list is made again.
    function act(what, s) {
        var contents = app.reader.contents
        if (what === "nombre") rename.askSection(s)
        else if (what === "quitar") { if (contents.remove(s.place, s.title)) chosen = "" }
        else if (what === "aqui") {
            var at = app.placeNow()
            if (contents.lead(s.place, s.title, at.page, at.top)) app.tell(qsTr("Lleva a la página %1").arg(at.page + 1))
        } else step(s, what)
    }
    function step(section, way) {
        var there = app.reader.contents.move(section.place, section.title, way)
        if (there.length) chosen = there.join(".")
    }
    function refresh() {
        if (tabs.currentIndex === 1) marks = app.marks.bookmarks()
        if (tabs.currentIndex === 2) {
            written = app.marks.entries()
            if (written.colors.indexOf(colour) < 0) colour = ""
            Qt.callLater(writtenList.positionViewAtBeginning)
        }
        places.restart()
    }
    Connections {
        target: panel.app.marks
        function onBookmarksChanged() {
            panel.readAgain()  // the sections too: they go with their pages
            if (panel.opened && tabs.currentIndex === 1) panel.marks = panel.app.marks.bookmarks()
        }
    }
    onOpened: places.restart()
    Timer {
        id: places
        interval: 400
        // Where things are, for the emulator test.
        onTriggered: {
            if (!panel.opened) return
            panel.app.report("tab-indice", tab0)
            panel.app.report("tab-marcadores", tab1)
            panel.app.report("tab-anotaciones", tab2)
            panel.app.report("poner-marcador", addButton)
            panel.app.report("cambiar-indice", changeButton)
            panel.app.report("poner-apartado", addSection)
            panel.app.report("repasar", writtenList.headerItem.review)
            panel.app.report("compartir-resumen", writtenList.headerItem.summary)
            if (tabs.currentIndex === 1 && markList.count) panel.app.report("marcador-0", markList.itemAtIndex(0))
            if (tabs.currentIndex === 2 && writtenList.count) panel.app.report("anotacion-0", writtenList.itemAtIndex(0))
            var middle = tabs.currentIndex === 0 ? outlineList.itemAt(10, outlineList.contentY + outlineList.height / 2) : null
            if (!middle) return
            panel.app.report("apartado", middle)
            panel.app.reader.log("Apartado en la página " + (middle.page + 1))
        }
    }

    component Tinted: Rectangle {
        property var button
        radius: 24
        color: Qt.tint(panel.app.barColor, Qt.alpha(panel.app.accentColor, button && button.down ? 0.30 : 0.18))
    }
    // Its name whole in any language and letter: smaller before cut.
    component PanelTab: TabButton {
        id: tab
        height: 52; leftPadding: 4; rightPadding: 4
        contentItem: Label {
            text: tab.text
            font.pixelSize: 14; font.weight: Font.Medium
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 10
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: tab.checked ? panel.app.accentColor : panel.app.inkColor
        }
    }
    component Empty: Label {
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 20 }
        wrapMode: Text.WordWrap
        font.pixelSize: 15
        color: panel.app.mutedColor
    }

    TabBar {
        id: tabs
        width: parent.width
        background: Item {}
        currentIndex: 0
        onCurrentIndexChanged: if (panel.opened) panel.refresh()
        PanelTab { id: tab0; objectName: "tab-indice"; text: qsTr("Índice") }
        PanelTab { id: tab1; objectName: "tab-marcadores"; text: qsTr("Marcadores") }
        PanelTab { id: tab2; objectName: "tab-anotaciones"; text: qsTr("Anotado") }
    }

    // ---- The document's own sections. ----
    Item {
        anchors { top: tabs.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
        visible: tabs.currentIndex === 0
        Empty {
            visible: panel.sections !== null && panel.sections.length === 0 && !panel.changing
            text: qsTr("Este documento no tiene índice. Puedes ir a una página con «Página» o poner tus marcadores.")
        }
        ListView {
            id: outlineList
            objectName: "outlineList"
            anchors { fill: parent; bottomMargin: outlineBar.height }
            clip: true
            model: panel.sections || []
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "apartado-" + index
                Accessible.name: panel.app.spoken(contentItem)
                property int page: modelData.page
                id: sectionRow
                readonly property bool picked: panel.changing && panel.chosen === modelData.place.join(".")
                width: outlineList.width
                height: Math.max(panel.app.touch, implicitHeight)
                leftPadding: 20 + Math.min(6, modelData.level - 1) * 18
                highlighted: panel.changing ? picked : index === panel.current
                contentItem: Column {
                    Label {
                        width: parent.width
                        topPadding: sectionRow.picked ? 6 : 0
                        text: sectionRow.modelData.title
                        font.pixelSize: sectionRow.modelData.level === 1 ? 17 : 16
                        font.bold: sectionRow.modelData.level === 1
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                    }
                    Label {
                        visible: sectionRow.picked
                        text: sectionRow.modelData.page < 0 ? qsTr("No lleva a ninguna página")
                                                            : qsTr("Página %1").arg(sectionRow.modelData.page + 1)
                        font.pixelSize: 13; color: panel.app.mutedColor
                    }
                    // What can be done with it, as big as the finger.
                    Flow {
                        visible: sectionRow.picked
                        width: parent.width
                        Repeater {
                            model: !sectionRow.picked ? [] : [
                                ["nombre", qsTr("Cambiar el nombre"), panel.app.icons.pen, true],
                                ["aqui", qsTr("Que lleve a donde estoy"), panel.app.icons.aim, true],
                                ["up", qsTr("Subir"), panel.app.icons.up, sectionRow.modelData.can.indexOf("up") >= 0],
                                ["down", qsTr("Bajar"), panel.app.icons.down, sectionRow.modelData.can.indexOf("down") >= 0],
                                ["out", qsTr("Sacarlo un nivel"), panel.app.icons.outward, sectionRow.modelData.can.indexOf("out") >= 0],
                                ["in", qsTr("Meterlo en el de encima"), panel.app.icons.inward, sectionRow.modelData.can.indexOf("in") >= 0],
                                ["quitar", qsTr("Quitar"), panel.app.icons.trash, true]]
                            delegate: ToolButton {
                                required property var modelData
                                objectName: "apartado-" + modelData[0]
                                width: Math.min(44, parent.width / 7); height: 48
                                padding: 0
                                enabled: modelData[3]
                                opacity: enabled ? 1 : 0.3
                                contentItem: Item {
                                    LineIcon { anchors.centerIn: parent; scale: 0.9; path: modelData[2]; colour: panel.app.inkColor }
                                }
                                Accessible.name: modelData[1]
                                onClicked: {
                                    panel.act(modelData[0], sectionRow.modelData)
                                }
                            }
                        }
                    }
                }
                onClicked: {
                    if (panel.changing) { panel.chosen = picked ? "" : modelData.place.join("."); return }
                    panel.close()
                    panel.app.goToPage(modelData.page)
                }
            }
        }
        Row {
            id: outlineBar
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom; leftMargin: 8; rightMargin: 8 }
            height: 56
            component BarWord: Button {
                flat: true; focusPolicy: Qt.NoFocus
                height: 56
                font.pixelSize: 15; font.capitalization: Font.MixedCase
                Material.foreground: panel.app.accentColor
                contentItem: Label {
                    text: parent.text; font: parent.font; color: parent.enabled ? panel.app.accentColor : panel.app.mutedColor
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
                }
            }
            BarWord {
                id: undoSection
                objectName: "indice-deshacer"
                visible: panel.changing
                width: visible ? parent.width / 3 : 0
                text: qsTr("Deshacer")
                enabled: panel.app.marks.canUndo
                onClicked: panel.app.marks.undo()
            }
            BarWord {
                id: addSection
                objectName: "poner-apartado"
                visible: panel.changing || (panel.sections !== null && panel.sections.length === 0)
                width: visible ? (panel.changing ? parent.width / 3 : parent.width) : 0
                text: panel.changing ? qsTr("Añadir") : qsTr("Hacer un índice")
                onClicked: { if (!panel.changing) panel.change(true); rename.askNew() }
            }
            BarWord {
                id: changeButton
                objectName: "cambiar-indice"
                visible: !addSection.visible || panel.changing
                width: visible ? (panel.changing ? parent.width / 3 : parent.width) : 0
                text: panel.changing ? qsTr("Listo") : qsTr("Cambiar el índice")
                onClicked: panel.change(!panel.changing)
            }
        }
    }

    // ---- The person's bookmarks. ----
    Item {
        anchors { top: tabs.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
        visible: tabs.currentIndex === 1
        Button {
            id: addButton
            objectName: "poner-marcador"
            background: Tinted { button: parent }
            anchors { left: parent.left; right: parent.right; margins: 16 }
            height: 56
            text: qsTr("Marcar donde estoy")
            font.pixelSize: 16; font.capitalization: Font.MixedCase
            onClicked: panel.app.bookmarkHere()
        }
        Empty {
            anchors.topMargin: 76
            visible: panel.marks.length === 0
            text: qsTr("Pon un marcador para volver a un sitio de un toque. Se guardan en el PDF y también salen en otros lectores.")
        }
        ListView {
            id: markList
            objectName: "markList"
            anchors { fill: parent; topMargin: 68 }
            clip: true
            model: panel.marks
            delegate: ItemDelegate {
                id: markRow
                required property var modelData
                required property int index
                objectName: "marcador-" + index
                Accessible.name: panel.app.spoken(contentItem)
                width: markList.width
                height: Math.max(60, implicitHeight)
                leftPadding: 20; rightPadding: 104
                contentItem: Column {
                    spacing: 2
                    Label {
                        width: parent.width
                        text: markRow.modelData.title
                        font.pixelSize: 16
                        wrapMode: Text.WordWrap; maximumLineCount: 2; elide: Text.ElideRight
                    }
                    Label {
                        text: qsTr("Página %1").arg(markRow.modelData.page + 1)
                        font.pixelSize: 13; color: panel.app.mutedColor
                    }
                }
                onClicked: { panel.close(); panel.app.jumpTo(modelData.page, modelData.top) }
                Row {
                    anchors { right: parent.right; rightMargin: 4; verticalCenter: parent.verticalCenter }
                    ToolButton {
                        objectName: "cambiar-marcador-" + markRow.index
                        width: 48; height: 48
                        contentItem: Item {
                            LineIcon { anchors.centerIn: parent; scale: 0.85; path: panel.app.icons.pen; colour: panel.app.mutedColor }
                        }
                        onClicked: rename.ask(markRow.modelData)
                        Accessible.name: qsTr("Cambiar el nombre")
                    }
                    ToolButton {
                        objectName: "quitar-marcador-" + markRow.index
                        width: 48; height: 48
                        contentItem: Item {
                            LineIcon { anchors.centerIn: parent; scale: 0.85; path: panel.app.icons.trash; colour: panel.app.mutedColor }
                        }
                        onClicked: panel.app.removeBookmark(markRow.modelData.name)
                        Accessible.name: qsTr("Quitar el marcador")
                    }
                }
            }
        }
    }

    // ---- Everything marked, drawn or written. ----
    Item {
        anchors { top: tabs.bottom; left: parent.left; right: parent.right; bottom: parent.bottom }
        visible: tabs.currentIndex === 2
        Empty {
            visible: panel.written.items.length === 0
            text: qsTr("Aquí sale todo lo que marques, dibujes o escribas. Para empezar, deja el dedo sobre una palabra.")
        }
        ListView {
            id: writtenList
            objectName: "writtenList"
            anchors.fill: parent
            // It moves with the list: on its side, a phone has no height to spare.
            header: Column {
                id: writtenTop
                property alias review: reviewButton
                property alias summary: summaryButton
                width: ListView.view.width
                visible: panel.written.items.length > 0
                height: visible ? implicitHeight : 0
                Button {
                    id: reviewButton
                    objectName: "repasar"
                    background: Tinted { button: parent }
                    visible: panel.highlighted > 0
                    anchors { left: parent.left; right: parent.right; leftMargin: 16; rightMargin: 16 }
                    height: 56
                    text: qsTr("Repasar: tapar lo resaltado")
                    font.pixelSize: 16; font.capitalization: Font.MixedCase
                    onClicked: { panel.close(); panel.app.startReview() }
                }
                Button {
                    id: summaryButton
                    objectName: "compartir-resumen"
                    flat: true
                    // Drawings have no words: with nothing else there is no summary.
                    visible: panel.written.items.some(function (e) { return e.text !== "" })
                    anchors { left: parent.left; right: parent.right; leftMargin: 16; rightMargin: 16 }
                    height: 52
                    text: qsTr("Compartir el resumen")
                    font.pixelSize: 16; font.capitalization: Font.MixedCase
                    onClicked: {
                        var words = {
                            title: qsTr("Resumen de {0}"), made: qsTr("Lo subrayado y anotado, página a página."),
                            page: qsTr("Página {0}"), highlight: qsTr("Resaltado"), underline: qsTr("Subrayado"),
                            strikeout: qsTr("Tachado"), note: qsTr("Nota"), text_box: qsTr("Texto")
                        }
                        var name = qsTr("Resumen de {0}").replace("{0}", panel.app.reader.name)
                        panel.close()
                        if (!panel.app.reader.shareSummary(name, words))
                            panel.app.tell(qsTr("No se ha podido compartir"))
                    }
                }
                // By colour: one touch, only that one; another, all again.
                Row {
                    visible: panel.written.colors.length > 1
                    x: 12
                    Repeater {
                        model: panel.written.colors
                        delegate: ToolButton {
                            required property string modelData
                            required property int index
                            objectName: "filtro-" + index
                            width: 44; height: 52
                            contentItem: Item {
                                Rectangle {
                                    anchors.centerIn: parent
                                    width: 28; height: 28; radius: 14
                                    color: modelData
                                    border.width: panel.colour === modelData ? 3 : 1
                                    border.color: panel.colour === modelData ? panel.app.accentColor : "#33000000"
                                    opacity: panel.colour === "" || panel.colour === modelData ? 1 : 0.35
                                }
                            }
                            onClicked: panel.colour = panel.colour === modelData ? "" : modelData
                            Accessible.name: qsTr("Ver solo este color")
                        }
                    }
                }
            }
            clip: true
            model: panel.shown
            delegate: ItemDelegate {
                id: writtenRow
                required property var modelData
                required property int index
                objectName: "anotacion-" + index
                Accessible.name: panel.app.spoken(contentItem)
                width: writtenList.width
                height: Math.max(60, implicitHeight)
                leftPadding: 32; rightPadding: 16
                Rectangle {
                    x: 16; y: 10; width: 6; height: parent.height - 20; radius: 3
                    color: writtenRow.modelData.color || panel.app.mutedColor
                }
                contentItem: Column {
                    spacing: 2
                    Label {
                        width: parent.width
                        text: writtenRow.modelData.text || panel.app.kindNames[writtenRow.modelData.kind] || qsTr("Anotación")
                        font.pixelSize: 15
                        wrapMode: Text.WordWrap; maximumLineCount: 3; elide: Text.ElideRight
                    }
                    Label {
                        text: qsTr("Página %1").arg(writtenRow.modelData.page + 1)
                              + " · " + (panel.app.kindNames[writtenRow.modelData.kind] || qsTr("Anotación"))
                        font.pixelSize: 13; color: panel.app.mutedColor
                    }
                }
                onClicked: { panel.close(); panel.app.jumpTo(modelData.page, modelData.top) }
            }
        }
    }

    readonly property alias rename: rename
    AskDialog {
        id: rename
        objectName: "renameBookmark"
        property string name
        property var section: null  // or a section of the outline: {} for a new one
        function ask(bookmark) { section = null; name = bookmark.name; field.text = bookmark.title; open() }
        function askSection(one) { section = one; field.text = one.title; open() }
        function askNew() { section = {}; field.text = ""; open() }
        parent: Overlay.overlay
        modal: true
        x: (panel.app.width - width) / 2
        y: panel.app.statusBar + 56
        width: Math.min(panel.app.width - 32, 420)
        title: section === null ? qsTr("Nombre del marcador") : section.title === undefined
               ? qsTr("Apartado nuevo, en la página %1").arg(panel.page + 1) : qsTr("Nombre del apartado")
        background: Rectangle { color: panel.app.barColor; radius: 16 }
        onOpened: { field.forceActiveFocus(); field.selectAll(); Qt.inputMethod.show() }
        onClosed: Qt.inputMethod.hide()
        onAccepted: {
            if (section === null) panel.app.marks.renameBookmark(name, field.text)
            else if (section.title !== undefined) panel.app.reader.contents.rename(section.place, section.title, field.text)
            else {
                var at = panel.app.placeNow()
                panel.app.reader.contents.add(at.page, at.top, field.text)
            }
        }
        TextField {
            id: field
            objectName: "bookmarkName"
            width: parent.width
            font.pixelSize: 17
            onAccepted: rename.accept()
        }
        footer: DialogButtonBox {
            Button {
                text: qsTr("Cancelar"); flat: true; focusPolicy: Qt.NoFocus
                DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
            }
            Button {
                objectName: "guardar-nombre"
                text: qsTr("Guardar"); flat: true; focusPolicy: Qt.NoFocus
                enabled: field.text.trim() !== ""
                DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole
            }
        }
    }
}
