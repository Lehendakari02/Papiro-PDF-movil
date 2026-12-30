import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material

// A dialog whose title takes the lines it needs: Android's own cuts it, and in
// a small phone, or with a wide letter, a whole question does not fit in one.
Dialog {
    id: dialog
    header: Label {
        visible: text !== ""
        text: dialog.title
        padding: 24
        bottomPadding: 0
        wrapMode: Text.WordWrap
        font.pixelSize: 22
    }
}
