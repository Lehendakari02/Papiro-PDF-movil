import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// The scale of a plan: the one written on it, from something whose length is
// known, or none, to measure the paper (app/medir.py).
Popup {
    id: panel
    objectName: "scalePanel"
    required property var app
    readonly property var work: app.reader.measuring
    property var about: ({})       // the page, and what it starts from
    property string way: "written" // or "known", "none"
    property string unit: "m"
    property string realUnit: "m"
    property int decimals: 2
    property bool everyPage: false
    property bool remeasure: true
    property bool given: false
    readonly property var wanted: ({ page: about.page || 0, way: way, ratio: ratio.text, real: real.text, realUnit: realUnit,
                                     unit: way === "known" ? realUnit : unit, decimals: decimals, everyPage: everyPage, remeasure: remeasure })
    readonly property var sees: visible ? work.preview(wanted) : ({})
    readonly property bool good: sees.title !== undefined
    readonly property var units: ["m", "cm", "mm", "km", "ft", "in", "yd", "mi"]
    signal done(var put)
    signal measureKnown()
    function ask(page) {
        about = work.asking(page)
        way = about.way
        unit = about.unit; realUnit = about.unit; decimals = about.decimals
        everyPage = about.everyPage && app.pageCount > 1; remeasure = true
        ratio.text = about.ratio; real.text = ""
        given = false
        body.contentY = 0
        open()
    }
    function finish() {
        if (!good) return
        var used = work.use(wanted)
        if (!used.ok) return
        given = true
        close()
        done(used.put || null)
    }
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); if (!given) work.drop() }
    Timer { id: places; interval: 400; onTriggered: [put, ratio].forEach((one) => { if (one.visible) panel.app.report(one.objectName, one) }) }
    modal: true
    x: (app.width - width) / 2
    // While something is written, at the top: clear of the keyboard.
    y: ratio.activeFocus || real.activeFocus ? app.statusBar + 8 : app.height - height
    width: app.sheetWidth
    height: Math.min(implicitHeight, app.height - app.statusBar - 24)
    padding: 12
    bottomPadding: 8 + app.gestureBar
    background: Rectangle { color: panel.app.barColor; radius: 16 }

    component Heading: Label {
        leftPadding: 8; topPadding: 12; bottomPadding: 4
        font.pixelSize: 14; font.bold: true
        color: panel.app.mutedColor
    }
    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8; topPadding: 4; bottomPadding: 4
        wrapMode: Text.WordWrap
        font.pixelSize: 14
        color: panel.app.mutedColor
    }
    component Choice: SwitchDelegate {
        width: parent ? parent.width : 0
        height: Math.max(52, implicitContentHeight + 16)
        leftPadding: 8; rightPadding: 8
        font.pixelSize: 16
        contentItem: Label {
            rightPadding: parent.indicator.width + 8
            text: parent.text
            font: parent.font
            wrapMode: Text.WordWrap
            verticalAlignment: Text.AlignVCenter
            color: panel.app.inkColor
        }
    }
    component Chip: Button {
        id: chip
        property bool chosen: false
        width: Math.max(48, implicitWidth); height: 48
        leftPadding: 12; rightPadding: 12
        font.pixelSize: 15; font.capitalization: Font.MixedCase
        focusPolicy: Qt.NoFocus
        Material.foreground: !chosen ? panel.app.inkColor : panel.app.night ? "#121316" : "white"
        background: Rectangle {
            radius: height / 2
            color: chip.chosen ? panel.app.accentColor : "transparent"
            border { width: chip.chosen ? 0 : 1; color: panel.app.mutedColor }
        }
    }
    component Chips: Flow {
        width: parent ? parent.width : 0
        leftPadding: 8; rightPadding: 8
        spacing: 6
    }
    component Go: Button {
        height: 52
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }
    component Box: TextField {
        x: 8
        width: parent ? Math.min(parent.width - 16, 220) : 0
        font.pixelSize: 18
        onAccepted: { focus = false; Qt.inputMethod.hide() }
    }

    contentItem: Item {
        implicitHeight: sheet.height + buttons.height
        Flickable {
            id: body
            anchors { top: parent.top; left: parent.left; right: parent.right; bottom: buttons.top }
            contentHeight: sheet.height
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator { }
            Column {
                id: sheet
                width: body.width
                Label { leftPadding: 8; bottomPadding: 8; text: qsTr("Escala del plano"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }
                Chips {
                    Chip { objectName: "escala-escrita"; text: qsTr("La que pone"); chosen: panel.way === "written"; onClicked: panel.way = "written" }
                    Chip { objectName: "escala-conocida"; text: qsTr("Por algo que sé"); chosen: panel.way === "known"; onClicked: panel.way = "known" }
                    Chip { objectName: "escala-papel"; text: qsTr("Sin escala"); chosen: panel.way === "none"; onClicked: panel.way = "none" }
                }
                Column {
                    width: parent.width
                    visible: panel.way === "written"
                    topPadding: 8
                    Box {
                        id: ratio
                        objectName: "escala-valor"
                        placeholderText: "1:50"
                        inputMethodHints: Qt.ImhPreferNumbers | Qt.ImhNoPredictiveText
                    }
                    Item { width: 1; height: 8 }
                    Chips {
                        Repeater {
                            model: ["1:20", "1:50", "1:100", "1:200", "1:500", "1:1000"]
                            Chip {
                                required property string modelData
                                objectName: "escala-" + modelData
                                text: modelData
                                chosen: ratio.text === modelData
                                onClicked: { ratio.text = modelData; ratio.focus = false; Qt.inputMethod.hide() }
                            }
                        }
                    }
                    Told {
                        text: qsTr("Suele estar en una esquina. Vale si esta página (%1) tiene el tamaño del plano original; si no, usa «Por algo que sé».")
                            .arg((panel.about.paperName ? panel.about.paperName + ", " : "") + (panel.about.paper || ""))
                    }
                }
                Column {
                    width: parent.width
                    visible: panel.way === "known"
                    topPadding: 8
                    Told {
                        visible: !panel.about.long
                        color: panel.app.inkColor
                        font.pixelSize: 16
                        text: qsTr("Mide en el plano algo que sepas cuánto mide, como una puerta o una pared con su cota.")
                    }
                    Go { objectName: "escala-medir"; visible: !panel.about.long; text: qsTr("Medirlo ahora"); onClicked: { panel.close(); panel.measureKnown() } }
                    Told { visible: panel.about.long === true; color: panel.app.inkColor; font.pixelSize: 16; text: qsTr("Lo que acabas de medir, ¿cuánto mide en realidad?") }
                    Item { width: 1; height: 8 }
                    Box {
                        id: real
                        objectName: "escala-real"
                        visible: panel.about.long === true
                        placeholderText: "3,50"
                        inputMethodHints: Qt.ImhFormattedNumbersOnly
                    }
                    Item { width: 1; height: 8 }
                    Chips {
                        visible: panel.about.long === true
                        Repeater {
                            model: panel.units
                            Chip {
                                required property string modelData
                                objectName: "escala-real-" + modelData
                                text: modelData
                                chosen: panel.realUnit === modelData
                                onClicked: { panel.realUnit = modelData; panel.decimals = panel.work.usualDecimals(modelData) }
                            }
                        }
                    }
                }
                Told {
                    visible: panel.way === "none"
                    topPadding: 12
                    color: panel.app.inkColor; font.pixelSize: 16
                    text: qsTr("Se mide el papel, en centímetros.")
                }
                Column {
                    width: parent.width
                    visible: panel.way === "written" || panel.way === "known" && panel.about.long === true
                    Heading { visible: panel.way === "written"; text: qsTr("Dar las medidas en") }
                    Chips {
                        visible: panel.way === "written"
                        Repeater {
                            model: panel.units
                            Chip {
                                required property string modelData
                                objectName: "escala-unidad-" + modelData
                                text: modelData
                                chosen: panel.unit === modelData
                                onClicked: { panel.unit = modelData; panel.decimals = panel.work.usualDecimals(modelData) }
                            }
                        }
                    }
                    Heading { text: qsTr("Decimales") }
                    Chips {
                        Repeater {
                            model: 5
                            Chip {
                                required property int index
                                objectName: "escala-decimales-" + index
                                text: String(index)
                                chosen: panel.decimals === index
                                onClicked: panel.decimals = index
                            }
                        }
                    }
                }
                Choice {
                    objectName: "escala-todas"
                    visible: panel.app.pageCount > 1
                    text: qsTr("La misma en todas las páginas")
                    checked: panel.everyPage
                    onToggled: panel.everyPage = checked
                }
                Choice {
                    objectName: "escala-cambiar"
                    visible: panel.about.measures === true
                    text: qsTr("Cambiar también las medidas ya puestas")
                    checked: panel.remeasure
                    onToggled: panel.remeasure = checked
                }
            }
        }
        Column {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Told {
                objectName: "escala-dice"
                color: panel.app.inkColor
                text: !panel.good ? (panel.way === "written" ? qsTr("Escribe la escala como en el plano: 1:50, 1:100…") : panel.about.long ? qsTr("Escribe cuánto mide en realidad.") : "")
                    : panel.way === "known" ? qsTr("La escala sale %1.").arg(panel.sees.title)
                    : qsTr("1 cm del papel son %1.").arg(panel.sees.one) + (panel.sees.measured ? " " + qsTr("Lo que has medido: %1.").arg(panel.sees.measured) : "")
            }
            Go {
                id: put
                objectName: "escala-ya"
                anchors.right: parent.right
                enabled: panel.good
                text: qsTr("Usar esta escala")
                onClicked: panel.finish()
            }
        }
    }
}
