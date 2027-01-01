import QtQuick

// A row of the bottom bar, made the first time it is needed (``on``): there
// are a dozen, one for each thing that can be going on, and at the start none
// but the usual one is seen.
//
//     LaterRow { id: rowNeeded; on: …; Row { width: parent.width; … } }
Item {
    id: later
    default property Component content
    property bool on: false
    property var row: null
    width: parent.width
    height: 64
    function made() {
        if (row === null) row = content.createObject(later)
        return row
    }
    onOnChanged: if (on) made()
    Component.onCompleted: if (on) made()
}
