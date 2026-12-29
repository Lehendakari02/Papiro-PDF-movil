import QtQuick

// A panel that is not made until it is opened for the first time: a PDF
// opens sooner, for most of them are never used in it.
//     Later { id: panel; Popup { … } }
// panel.open(), .close() and .opened work as the panel's own; for the rest,
// panel.made() is the panel itself (and makes it).
Item {
    id: later
    default property Component content
    property var panel: null
    readonly property bool opened: panel !== null && panel.opened
    anchors.fill: parent
    function made() {
        if (panel === null) panel = content.createObject(later)
        return panel
    }
    function open() { made().open() }
    function close() { if (panel !== null) panel.close() }
}
