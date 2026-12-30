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

    onAboutToShow: {
        if (sections === null) sections = app.reader.outline()
        var here = -1
        for (var i = 0; i < sections.length; i++) if (sections[i].page <= page) here = i
        current = here
        if (here >= 0) outlineList.positionViewAtIndex(here, ListView.Center)
        refresh()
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
        function onBookmarksChanged() { if (panel.opened && tabs.currentIndex === 1) panel.marks = panel.app.marks.bookmarks() }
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
            visible: panel.sections !== null && panel.sections.length === 0
            text: qsTr("Este documento no tiene índice. Puedes ir a una página con «Página» o poner tus marcadores.")
        }
        ListView {
            id: outlineList
            objectName: "outlineList"
            anchors.fill: parent
            clip: true
            model: panel.sections || []
            delegate: ItemDelegate {
                required property var modelData
                required property int index
                objectName: "apartado-" + index
                property int page: modelData.page
                width: outlineList.width
                height: Math.max(panel.app.touch, implicitHeight)
                leftPadding: 20 + (modelData.level - 1) * 18
                highlighted: index === panel.current
                contentItem: Label {
                    text: modelData.title
                    font.pixelSize: modelData.level === 1 ? 17 : 16
                    font.bold: modelData.level === 1
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    verticalAlignment: Text.AlignVCenter
                }
                onClicked: { panel.close(); panel.app.goToPage(modelData.page) }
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
        function ask(bookmark) { name = bookmark.name; field.text = bookmark.title; open() }
        parent: Overlay.overlay
        modal: true
        x: (panel.app.width - width) / 2
        y: panel.app.statusBar + 56
        width: Math.min(panel.app.width - 32, 420)
        title: qsTr("Nombre del marcador")
        background: Rectangle { color: panel.app.barColor; radius: 16 }
        onOpened: { field.forceActiveFocus(); field.selectAll(); Qt.inputMethod.show() }
        onClosed: Qt.inputMethod.hide()
        onAccepted: panel.app.marks.renameBookmark(name, field.text)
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
