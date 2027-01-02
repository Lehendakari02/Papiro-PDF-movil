import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// Firmar con certificado: with which one, its password, and how the
// signature is. Where it goes, on the page itself (app/certificado.py).
Popup {
    id: panel
    objectName: "certificatePanel"
    required property var app
    readonly property var work: app.reader.certified
    readonly property var one: work.certificate
    property bool another: false     // choosing another: the one there is stays till then
    readonly property bool any: one.kind !== undefined && !another
    readonly property bool file: one.kind === "archivo"
    property bool seen: true         // the signature is seen on the page
    property int inPlace: -1         // in which of the places the document has
    property string trouble: ""
    property bool going: false       // the password was given to go on
    signal place()                   // now where, on the page
    signal done(string path)
    property string wantedPlace: ""  // the one touched on the page, till they are known
    function ask(name) {
        trouble = ""; secret.text = ""; inPlace = -1; going = false; another = false
        wantedPlace = name || ""
        seen = work.option("visible")
        body.contentY = 0
        work.lookForPlaces()
        open()
    }
    // Back from the page, to change how the signature is.
    function again() { trouble = ""; body.contentY = 0; open() }
    function sign() {
        if (inPlace >= 0) work.signInPlace(inPlace)
        else if (seen) { close(); place() }
        else work.signUnseen()
    }
    Connections {
        target: panel.work
        enabled: !panel.app.manyOpened  // «Varios a la vez» asks for it by itself
        function onChanged() {
            if (panel.wantedPlace === "") return
            var at = panel.work.places.findIndex((one) => one.name === panel.wantedPlace)
            if (at >= 0) { panel.inPlace = at; panel.wantedPlace = "" }
        }
        function onChosen() { panel.trouble = ""; panel.another = false }
        function onUnlocked() { secret.text = ""; if (panel.going) { panel.going = false; panel.sign() } }
        function onSigned(path) { panel.close(); panel.done(path) }
        function onFailed(why) {
            panel.going = false
            panel.trouble = {
                password: panel.work.busy === "" && !panel.work.ready ? qsTr("Esa no es la contraseña del certificado.") : qsTr("No se ha podido firmar."),
                file: qsTr("No se ha podido leer ese archivo."),
                notCertificate: qsTr("Eso no es un certificado. El archivo acaba en .p12 o .pfx."),
                expired: qsTr("Ese certificado está caducado, o todavía no vale."),
                notForSigning: qsTr("Ese certificado no sirve para firmar."),
                notAllowed: qsTr("El autor de este PDF no deja firmarlo."),
                closed: qsTr("Una firma de este PDF no permite ningún cambio más, tampoco otra firma."),
                timestamp: qsTr("No se ha podido pedir el sello de tiempo. Mira si hay internet, o firma sin él."),
                gone: qsTr("Ese certificado ya no está en el móvil. Elige otro."),
                phone: qsTr("Android no ha firmado con ese certificado."),
            }[why] || qsTr("No se ha podido firmar.")
            if (!panel.opened) { panel.app.placing = ""; panel.open() }
        }
    }
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); secret.text = ""; secret.focus = false; work.stop() }
    Timer { id: places; interval: 400; onTriggered: [choose, secret, go].forEach((one) => { if (one.visible) panel.app.report(one.objectName, one) }) }
    onAnyChanged: places.restart()
    onYChanged: places.restart()
    modal: true
    x: (app.width - width) / 2
    // While the password is written, at the top: clear of the keyboard.
    y: secret.activeFocus ? app.statusBar + 8 : app.height - height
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
        leftPadding: 14; rightPadding: 14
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
        spacing: 8
    }

    component Go: Button {
        height: 52
        flat: true
        focusPolicy: Qt.NoFocus
        font.pixelSize: 16; font.capitalization: Font.MixedCase
        Material.foreground: panel.app.accentColor
    }

    FileDialog {
        id: picker
        title: qsTr("Elegir un certificado")
        onAccepted: if (panel.work.takeFile(selectedFile.toString())) panel.another = false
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
                enabled: panel.work.busy === ""
                opacity: enabled ? 1 : 0.5
                Label { leftPadding: 8; text: qsTr("Firmar con certificado"); font.pixelSize: 18; font.bold: true; color: panel.app.inkColor }

                // ---- Without one yet. ----
                Told {
                    visible: !panel.any
                    text: qsTr("Con un certificado digital, como el de la FNMT, la firma tiene validez legal. El certificado se queda en este móvil.")
                }
                Item { width: 1; height: 8; visible: !panel.any }
                Chip {
                    id: choose
                    objectName: "certificado-archivo"
                    visible: !panel.any
                    x: 8; width: parent.width - 16
                    chosen: true
                    text: qsTr("Elegir el archivo (.p12 o .pfx)")
                    onClicked: { panel.trouble = ""; picker.open() }
                }
                Item { width: 1; height: 8; visible: !panel.any }
                Chip {
                    objectName: "certificado-movil"
                    visible: !panel.any && panel.work.inPhone
                    x: 8; width: parent.width - 16
                    text: qsTr("Usar uno instalado en el móvil")
                    onClicked: { panel.trouble = ""; panel.work.takeFromPhone() }
                }

                Go {
                    objectName: "certificado-quitar"
                    visible: !panel.any && !!panel.one.name
                    text: qsTr("Quitar de la app el que hay")
                    onClicked: { panel.work.forget(); panel.another = false }
                }

                // ---- The one there is. ----
                Item { width: 1; height: 8; visible: panel.any }
                Rectangle {
                    visible: panel.any
                    x: 8; width: parent.width - 16
                    height: card.height + 20
                    radius: 12
                    color: "transparent"
                    border { width: 1; color: Qt.alpha(panel.app.mutedColor, 0.5) }
                    Column {
                        id: card
                        x: 14; y: 10
                        width: parent.width - 28
                        spacing: 2
                        Label {
                            objectName: "certificado-nombre"
                            width: parent.width
                            text: panel.one.name || panel.one.file || ""
                            wrapMode: Text.Wrap
                            font.pixelSize: 16; font.weight: Font.Medium
                            color: panel.app.inkColor
                        }
                        Label {
                            width: parent.width
                            visible: text !== ""
                            text: panel.one.issuer ? qsTr("De %1. Vale hasta el %2.").arg(panel.one.issuer).arg(panel.one.until) : ""
                            wrapMode: Text.Wrap
                            font.pixelSize: 14
                            color: panel.app.mutedColor
                        }
                    }
                }
                Go {
                    objectName: "certificado-otro"
                    visible: panel.any
                    text: qsTr("Usar otro certificado")
                    onClicked: {
                        panel.trouble = ""; secret.text = ""
                        if (!panel.one.name) panel.work.dropChosen()
                        panel.another = true
                    }
                }
                TextField {
                    id: secret
                    objectName: "certificado-contrasena"
                    visible: panel.file && !panel.work.ready
                    x: 8
                    width: parent.width - 16
                    font.pixelSize: 16
                    placeholderText: qsTr("Contraseña del certificado")
                    echoMode: TextInput.Password
                    inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhHiddenText
                    onAccepted: if (go.enabled) go.clicked()
                }
                Told { visible: secret.visible; text: qsTr("No se guarda: se pide cada vez que firmas.") }

                // ---- How. ----
                Heading { visible: spots.visible; text: qsTr("Dónde") }
                Chips {
                    id: spots
                    visible: panel.any && panel.work.places.length > 0
                    Repeater {
                        model: panel.work.places
                        Chip {
                            required property var modelData
                            required property int index
                            objectName: "certificado-hueco-" + index
                            width: Math.min(implicitWidth, spots.width - 16)
                            text: qsTr("%1 (pág. %2)").arg(modelData.name).arg(modelData.page + 1)
                            chosen: panel.inPlace === index
                            onClicked: panel.inPlace = index
                        }
                    }
                    Chip { objectName: "certificado-otro-sitio"; text: qsTr("En otro sitio"); chosen: panel.inPlace < 0; onClicked: panel.inPlace = -1 }
                }
                Choice {
                    objectName: "certificado-visible"
                    visible: panel.any && panel.inPlace < 0
                    text: qsTr("Que la firma se vea en la página")
                    checked: panel.seen
                    onToggled: { panel.seen = checked; panel.work.setOption("visible", checked) }
                }
                Choice {
                    objectName: "certificado-dibujada"
                    visible: panel.any && panel.work.hasDrawn && (panel.seen || panel.inPlace >= 0)
                    text: qsTr("Con mi firma dibujada al lado")
                    Component.onCompleted: checked = panel.work.option("drawn")
                    onToggled: panel.work.setOption("drawn", checked)
                }
                Choice {
                    objectName: "certificado-sello"
                    visible: panel.any
                    text: qsTr("Con sello de tiempo (usa internet; el PDF no sale del móvil)")
                    Component.onCompleted: checked = panel.work.option("timestamp")
                    onToggled: panel.work.setOption("timestamp", checked)
                }
                Choice {
                    objectName: "certificado-cerrar"
                    visible: panel.any
                    text: qsTr("No permitir cambios ni más firmas después")
                    Component.onCompleted: checked = panel.work.option("close")
                    onToggled: panel.work.setOption("close", checked)
                }
            }
        }
        Column {
            id: buttons
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            Told {
                objectName: "certificado-dice"
                visible: text !== ""
                color: panel.trouble !== "" ? panel.app.inkColor : panel.app.mutedColor
                text: panel.trouble !== "" ? panel.trouble : panel.any ? qsTr("Se firma una copia; este PDF queda como está.") : ""
            }
            ProgressBar { x: 8; width: parent.width - 16; visible: panel.work.busy !== ""; indeterminate: true }
            Go {
                id: go
                objectName: "certificado-seguir"
                anchors.right: parent.right
                visible: panel.any
                enabled: panel.work.busy === "" && (panel.work.ready || !panel.file || secret.text !== "")
                text: panel.seen && panel.inPlace < 0 ? qsTr("Elegir el sitio") : qsTr("Firmar")
                onClicked: {
                    Qt.inputMethod.hide()
                    panel.trouble = ""
                    if (panel.work.ready) { panel.sign(); return }
                    panel.going = true
                    panel.work.unlock(secret.text)
                }
            }
        }
    }
}
