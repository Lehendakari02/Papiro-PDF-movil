import QtQuick
import QtQuick.Controls
import QtQuick.Controls.Material
import QtQuick.Dialogs

// «Varios archivos a la vez» (app/varios.py), step by step: which ones (the
// number in the circle is their order), what to do with them, and how it went.
Popup {
    id: panel
    objectName: "manyPanel"
    required property var app
    readonly property var work: app.reader.many
    readonly property bool busy: work.count > 0
    property int step: 0              // 0: which ones; 1: what; 2: how it went
    property var kept: []             // the PDF of the app
    property var chosen: []           // paths, in the order they were touched
    property var works: []            // what to do: the names of app/varios.py
    property bool going: true         // the numbers go on from one to the next
    readonly property var certified: signing ? app.reader.certified : null
    readonly property bool signing: works.indexOf("firmar") >= 0
    readonly property bool haveCertificate: certified !== null && certified.certificate.kind !== undefined
    property bool signatureSeen: true
    property bool opening: false      // the certificate: its password was given to go on
    property string trouble: ""
    property bool sent: false         // what other app sent is being copied
    property bool came: false         // something came out
    readonly property var all: work.added.concat(kept)
    readonly property var asked: chosen.length > 1 ? works : works.filter((w) => w !== "unir")
    readonly property bool toTurn: all.some((d) => chosen.indexOf(d.path) >= 0 && !d.path.toLowerCase().endsWith(".pdf"))  // a Word, a picture: into a PDF
    readonly property bool passwordShort: works.indexOf("contrasena") >= 0 && word.text.length < 4
    readonly property bool signatureReady: !signing || (haveCertificate && (certified.ready || certified.certificate.kind !== "archivo" || secret.text !== ""))
    readonly property var changes: [["reconocer", qsTr("Reconocer el texto de los escaneados")], ["quitar-en-blanco", qsTr("Quitar las hojas en blanco")],
                                    ["numerar", qsTr("Numerar las páginas")], ["fijar", qsTr("Dejar fijo lo rellenado y las notas")],
                                    ["datos-ocultos", qsTr("Quitar los datos ocultos (autor, fechas…)")], ["comprimir", qsTr("Que pesen menos")],
                                    ["pdf-a", qsTr("PDF/A, para archivar")], ["contrasena", qsTr("Ponerles contraseña")]]
    readonly property var others: [["a-word", "Word"], ["a-powerpoint", "PowerPoint"], ["a-excel", "Excel"], ["a-texto", qsTr("Texto")], ["a-imagenes", qsTr("Imágenes")]]
    function ask() {
        step = 0; sent = false; trouble = ""; chosen = []; came = false; word.text = ""
        var last = work.remembered()
        works = last.works || []
        going = last.continuous !== false
        signatureSeen = last.visible !== false
        opening = false; secret.text = ""
        kept = app.reader.documents().map((d) => ({ path: d.path, name: d.name, size: d.size }))
        open()
    }
    // Sent from another app: all of them, in their order; only what to do is asked.
    function receive(urls) {
        if (!opened) { ask(); sent = true }
        work.add(urls)
    }
    Connections {
        target: panel.work
        function onAddedChanged() {
            if (!panel.sent || panel.work.added.length === 0) return
            panel.sent = false
            panel.chosen = panel.work.added.map((d) => d.path)
            if (panel.work.added.every((d) => /\.(jpe?g|png|webp|gif|bmp|tiff?)$/i.test(d.path))) panel.works = ["unir"]  // photos: one PDF
            panel.step = 1
        }
    }
    function touch(path) { chosen = chosen.indexOf(path) >= 0 ? chosen.filter((p) => p !== path) : chosen.concat([path]) }
    function toggle(name) {
        var next = works.indexOf(name) >= 0 ? works.filter((w) => w !== name) : works.concat([name])
        // A PDF/A cannot have a password.
        if (name === "pdf-a") next = next.filter((w) => w !== "contrasena")
        if (name === "contrasena") next = next.filter((w) => w !== "pdf-a")
        works = next
    }
    function nameOf(path) { var one = all.find((d) => d.path === path); return one ? one.name.replace(/\.[a-z]{2,4}$/i, "") : "" }
    function start() {
        Qt.inputMethod.hide()
        trouble = ""
        if (signing && !certified.ready) { opening = true; certified.unlock(secret.text); return }
        secret.text = ""
        work.start(chosen, asked.length ? asked : ["a-pdf"], { password: word.text, continuous: going, visible: signatureSeen }, chosen.length > 1 ? qsTr("%1 y %2 más").arg(nameOf(chosen[0])).arg(chosen.length - 1) : nameOf(chosen[0]))
    }
    // Back: a step, not everything.
    function back() {
        if (busy) work.stop()
        else if (step === 1) step = 0
        else if (step === 2) step = 1
        else close()
    }
    function said(one) {
        var known = {
            "contraseña": qsTr("Tiene contraseña: no se ha podido abrir."), "fallo": qsTr("No se ha podido hacer: está dañado o no es un documento."),
            "sin permiso": qsTr("No queda sitio en el móvil."), "sin letras": qsTr("Una de sus letras no deja hacer un PDF/A."),
            "protegido": qsTr("Su autor no deja cambiarlo."), "solo adobe": qsTr("Es un formulario que solo abre Adobe Reader."),
            "sin tablas": qsTr("No tiene ninguna tabla."), "sin imágenes": qsTr("No lleva ninguna imagen."),
            "sin texto": qsTr("Es un escaneado sin texto: marca también «Reconocer el texto»."), "nada que hacer": qsTr("No había nada que cambiar.") }
        var notes = {
            "firmar": qsTr("Firmado"),
            "firma": qsTr("Estaba firmado: en la copia, la firma ya no vale."), "a medias": qsTr("Alguna página escaneada se ha quedado sin texto."),
            "sin letras que leer": qsTr("No se han encontrado letras."), "sin tablas": known["sin tablas"], "sin texto": known["sin texto"], "sin imágenes": known["sin imágenes"] }
        if (one.result === "sin firmar") return qsTr("No se ha podido firmar.")
        if (one.result !== "hecho") return known[one.result] || known["fallo"]
        return [qsTr("Hecho")].concat(one.notes.map((n) => notes[n]).filter((n) => n)).join(". ")
    }
    Connections {
        target: panel.work
        function onFinished(some) { panel.came = some; panel.step = 2; places.restart() }
        function onAddedChanged() {
            // Just brought: they are what was wanted.
            var fresh = panel.work.added.map((d) => d.path).filter((p) => panel.chosen.indexOf(p) < 0)
            if (panel.opened && fresh.length) panel.chosen = panel.chosen.concat(fresh)
            rows.positionViewAtBeginning()
        }
        function onNotTaken(many) { panel.trouble = many === 1 ? qsTr("Uno de los archivos no se puede leer.") : qsTr("%1 de los archivos no se pueden leer.").arg(many) }
    }
    Connections {
        target: panel.certified
        enabled: panel.opened
        function onUnlocked() { if (panel.opening) { panel.opening = false; panel.start() } }
        function onChosen() { panel.trouble = "" }
        function onFailed(why) {
            panel.opening = false
            panel.trouble = why === "password" ? qsTr("Esa no es la contraseña del certificado.")
                          : why === "notCertificate" ? qsTr("Eso no es un certificado. El archivo acaba en .p12 o .pfx.")
                          : why === "expired" ? qsTr("Ese certificado está caducado, o todavía no vale.")
                          : why === "notForSigning" ? qsTr("Ese certificado no sirve para firmar.")
                          : why === "gone" ? qsTr("Ese certificado ya no está en el móvil. Elige otro.")
                          : qsTr("No se ha podido leer ese archivo.")
        }
    }
    onStepChanged: places.restart()
    onOpened: places.restart()
    onClosed: { Qt.inputMethod.hide(); secret.text = ""; if (signing) certified.lock(); work.forget() }
    Timer {
        id: places
        interval: 400
        onTriggered: {
            for (const each of [go, bring, share, keepThem]) if (each.visible) panel.app.report(each.objectName, each)
            for (var i = 0; i < Math.min(3, rows.count); i++) if (rows.visible && rows.itemAtIndex(i)) panel.app.report("varios-archivo-" + i, rows.itemAtIndex(i))
            if (panel.step === 1) { panel.app.report("varios-unir", join); panel.app.report("varios-numerar", tasks.itemAt(2)) }
        }
    }
    modal: true
    x: 0; y: 0
    width: app.width; height: app.height
    padding: 0
    background: Rectangle { color: panel.app.night ? "#121316" : "#ecebe6" }

    component Told: Label {
        width: parent ? parent.width : 0
        leftPadding: 20; rightPadding: 20; topPadding: 6; bottomPadding: 6
        wrapMode: Text.WordWrap
        font.pixelSize: 14
        color: panel.app.mutedColor
    }
    component Heading: Label {
        leftPadding: 20; topPadding: 16; bottomPadding: 4
        font.pixelSize: 14; font.bold: true
        color: panel.app.mutedColor
    }
    // A thing to do: ticked or not.
    component Task: AbstractButton {
        id: task
        property bool on: false
        width: parent ? parent.width : 0
        implicitHeight: Math.max(52, words.implicitHeight + 16)
        focusPolicy: Qt.NoFocus
        background: Rectangle { color: task.down ? "#18000000" : "transparent" }
        contentItem: Item {
            Rectangle {
                id: box
                anchors { left: parent.left; leftMargin: 20; verticalCenter: parent.verticalCenter }
                width: 24; height: 24; radius: 6
                color: task.on ? panel.app.accentColor : "transparent"
                border { width: task.on ? 0 : 2; color: panel.app.mutedColor }
                LineIcon { visible: task.on; anchors.centerIn: parent; scale: 0.8; path: panel.app.icons.done; colour: panel.app.night ? "#121316" : "white" }
            }
            Label {
                id: words
                anchors { left: box.right; leftMargin: 16; right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                text: task.text
                wrapMode: Text.WordWrap
                font.pixelSize: 16
                color: panel.app.inkColor
            }
        }
        Accessible.role: Accessible.CheckBox
        Accessible.checked: on
    }
    component Way: Button {
        id: way
        property bool strong: true
        height: 56
        leftPadding: 10; rightPadding: 10
        focusPolicy: Qt.NoFocus
        opacity: enabled ? 1 : 0.4
        contentItem: Label {
            text: way.text
            font.pixelSize: 17
            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 11
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: !way.strong ? panel.app.accentColor : panel.app.night ? "#121316" : "white"
        }
        background: Rectangle {
            radius: height / 2
            color: !way.strong ? "transparent" : way.down ? Qt.darker(panel.app.accentColor, 1.15) : panel.app.accentColor
            border { width: way.strong ? 0 : 1.5; color: panel.app.accentColor }
        }
    }

    contentItem: Item {
        Rectangle {
            id: bar
            width: parent.width
            height: 56 + panel.app.statusBar
            color: panel.app.barColor
            ToolButton {
                id: backButton
                objectName: "varios-atras"
                anchors { left: parent.left; leftMargin: 4 + panel.app.safeLeft; bottom: parent.bottom }
                width: 56; height: 56
                contentItem: Item { LineIcon { anchors.centerIn: parent; path: panel.step === 0 && !panel.busy ? panel.app.icons.close : panel.app.icons.back; colour: panel.app.inkColor } }
                Accessible.name: qsTr("Atrás")
                onClicked: panel.back()
            }
            Label {
                anchors { left: backButton.right; right: parent.right; rightMargin: 16; verticalCenter: backButton.verticalCenter }
                elide: Text.ElideRight
                text: panel.step === 0 ? qsTr("Varios archivos a la vez")
                      : panel.step === 1 ? (panel.chosen.length === 1 ? qsTr("1 archivo") : qsTr("%1 archivos").arg(panel.chosen.length))
                      : panel.came ? qsTr("Hecho") : qsTr("No ha salido nada")
                font.pixelSize: 18
                color: panel.app.inkColor
            }
        }
        Item {
            id: middle
            anchors { top: bar.bottom; bottom: foot.top; horizontalCenter: parent.horizontalCenter }
            width: Math.min(parent.width - panel.app.safeLeft - panel.app.safeRight, 720)

            // Which ones.
            ListView {
                id: rows
                objectName: "varios-lista"
                visible: panel.step === 0
                anchors.fill: parent
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                topMargin: 4; bottomMargin: 8
                model: panel.all
                header: Told { width: rows.width; text: qsTr("Tócalos en el orden en que los quieras.") }
                delegate: ItemDelegate {
                    id: row
                    required property var modelData
                    required property int index
                    readonly property int place: panel.chosen.indexOf(modelData.path)
                    objectName: "varios-archivo-" + index
                    width: rows.width; height: 64
                    focusPolicy: Qt.NoFocus
                    Accessible.name: modelData.name
                    Accessible.checked: place >= 0
                    contentItem: Item {
                        Rectangle {
                            id: number
                            anchors { left: parent.left; leftMargin: 4; verticalCenter: parent.verticalCenter }
                            width: 30; height: 30; radius: 15
                            color: row.place >= 0 ? panel.app.accentColor : "transparent"
                            border { width: row.place >= 0 ? 0 : 2; color: panel.app.mutedColor }
                            Label {
                                anchors.centerIn: parent
                                visible: row.place >= 0
                                text: row.place + 1
                                font.pixelSize: 15; font.bold: true
                                color: panel.app.night ? "#121316" : "white"
                            }
                        }
                        Column {
                            anchors { left: number.right; leftMargin: 16; right: parent.right; verticalCenter: parent.verticalCenter }
                            spacing: 2
                            Label { width: parent.width; text: row.modelData.name; font.pixelSize: 16; elide: Text.ElideMiddle; color: panel.app.inkColor }
                            Label { text: panel.app.sizeText(row.modelData.size); font.pixelSize: 13; color: panel.app.mutedColor }
                        }
                    }
                    onClicked: panel.touch(modelData.path)
                }
            }

            // What to do.
            Flickable {
                id: what
                objectName: "varios-tareas"
                visible: panel.step === 1
                enabled: !panel.busy
                opacity: enabled ? 1 : 0.4
                anchors.fill: parent
                contentHeight: list.height
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                Column {
                    id: list
                    width: what.width
                    bottomPadding: 12
                    Told { text: qsTr("Marca lo que quieras: se hace todo seguido. Los tuyos no cambian, salen copias.")
                                 + (panel.toTurn ? " " + qsTr("Los que no son PDF se pasan a PDF.") : "") }
                    Task {
                        id: join
                        objectName: "varios-unir"
                        visible: panel.chosen.length > 1
                        text: qsTr("Unirlos en un solo PDF")
                        on: panel.works.indexOf("unir") >= 0
                        onClicked: panel.toggle("unir")
                    }
                    Repeater {
                        id: tasks
                        model: panel.changes
                        Column {
                            id: one
                            required property var modelData
                            width: list.width
                            Task {
                                objectName: "varios-" + one.modelData[0]
                                text: one.modelData[1]
                                on: panel.works.indexOf(one.modelData[0]) >= 0
                                onClicked: { panel.toggle(one.modelData[0]); if (one.modelData[0] === "contrasena" && on) word.forceActiveFocus() }
                            }
                            Task {
                                objectName: "varios-seguidos"
                                visible: one.modelData[0] === "numerar" && panel.works.indexOf("numerar") >= 0 && panel.works.indexOf("unir") < 0 && panel.chosen.length > 1
                                leftPadding: 40
                                text: qsTr("Los números siguen de uno a otro")
                                on: panel.going
                                onClicked: panel.going = !panel.going
                            }
                        }
                    }
                    TextField {
                        id: word
                        objectName: "varios-clave"
                        visible: panel.works.indexOf("contrasena") >= 0
                        x: 60
                        width: parent.width - 80
                        font.pixelSize: 16
                        placeholderText: qsTr("Contraseña (4 letras o más)")
                        inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                        onAccepted: { focus = false; Qt.inputMethod.hide() }
                        onActiveFocusChanged: if (activeFocus) what.contentY = Math.max(0, Math.min(y - 80, what.contentHeight - what.height))
                    }
                    Task {
                        objectName: "varios-firmar"
                        text: qsTr("Firmarlos con mi certificado")
                        on: panel.signing
                        onClicked: panel.toggle("firmar")
                    }
                    Column {
                        visible: panel.signing
                        x: 60
                        width: parent.width - 80
                        spacing: 10
                        Label {
                            visible: panel.haveCertificate
                            width: parent.width
                            wrapMode: Text.WordWrap
                            text: panel.haveCertificate ? panel.certified.certificate.name || panel.certified.certificate.file : ""
                            font.pixelSize: 15; font.bold: true
                            color: panel.app.inkColor
                        }
                        Way {
                            objectName: "varios-certificado"
                            visible: !panel.haveCertificate
                            strong: false
                            width: parent.width
                            text: qsTr("Elegir el archivo (.p12 o .pfx)")
                            onClicked: { panel.trouble = ""; certificateFile.open() }
                        }
                        Way {
                            visible: !panel.haveCertificate && panel.certified !== null && panel.certified.inPhone
                            strong: false
                            width: parent.width
                            text: qsTr("Usar uno instalado en el móvil")
                            onClicked: { panel.trouble = ""; panel.certified.takeFromPhone() }
                        }
                        TextField {
                            id: secret
                            objectName: "varios-secreto"
                            visible: panel.haveCertificate && !panel.certified.ready && panel.certified.certificate.kind === "archivo"
                            width: parent.width
                            font.pixelSize: 16
                            placeholderText: qsTr("Contraseña del certificado")
                            onTextEdited: panel.trouble = ""
                            echoMode: TextInput.Password
                            inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase
                            onAccepted: { focus = false; Qt.inputMethod.hide() }
                            onActiveFocusChanged: if (activeFocus) what.contentY = Math.max(0, Math.min(parent.y - 60, what.contentHeight - what.height))
                        }
                    }
                    Task {
                        objectName: "varios-firma-vista"
                        visible: panel.signing
                        leftPadding: 40
                        text: qsTr("Que se vea la firma, al final de la última página")
                        on: panel.signatureSeen
                        onClicked: panel.signatureSeen = !panel.signatureSeen
                    }
                    Heading { text: qsTr("Pasarlos también a") }
                    Repeater {
                        model: panel.others
                        Task {
                            required property var modelData
                            objectName: "varios-" + modelData[0]
                            text: modelData[1]
                            on: panel.works.indexOf(modelData[0]) >= 0
                            onClicked: panel.toggle(modelData[0])
                        }
                    }
                }
            }

            // How it went.
            ListView {
                id: went
                objectName: "varios-resultado"
                visible: panel.step === 2
                anchors.fill: parent
                clip: true
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { }
                topMargin: 8; bottomMargin: 8
                model: visible ? panel.work.outcomes : []
                delegate: Column {
                    id: outcome
                    required property var modelData
                    width: went.width
                    topPadding: 8; bottomPadding: 8
                    Label {
                        width: parent.width
                        leftPadding: 20; rightPadding: 20
                        text: outcome.modelData.name
                        font.pixelSize: 16; font.bold: true
                        elide: Text.ElideMiddle
                        color: panel.app.inkColor
                    }
                    Told { topPadding: 2; bottomPadding: 0; text: panel.said(outcome.modelData); color: outcome.modelData.result === "hecho" ? panel.app.mutedColor : panel.app.inkColor }
                }
            }
        }

        Rectangle {
            id: foot
            anchors.bottom: parent.bottom
            width: parent.width
            height: inside.height + 16 + panel.app.gestureBar
            color: panel.app.barColor
            Column {
                id: inside
                y: 8
                anchors.horizontalCenter: parent.horizontalCenter
                width: Math.min(parent.width - 32, 460)
                spacing: 8
                Told { visible: panel.trouble !== ""; leftPadding: 4; color: panel.app.inkColor; text: panel.trouble }
                Column {
                    width: parent.width
                    visible: panel.busy
                    Told {
                        leftPadding: 4
                        elide: Text.ElideMiddle; wrapMode: Text.NoWrap
                        text: qsTr("%1 de %2").arg(panel.work.index + 1).arg(panel.work.count) + " · " + panel.work.name
                    }
                    ProgressBar {
                        width: parent.width
                        value: (panel.work.index + (panel.work.pages ? Math.min(1, panel.work.page / panel.work.pages) : 0)) / Math.max(1, panel.work.count)
                    }
                }
                Row {
                    spacing: 12
                    readonly property real half: (inside.width - spacing) / 2
                    Way {
                        id: bring
                        objectName: "varios-traer"
                        visible: panel.step === 0
                        strong: false
                        width: parent.half
                        text: qsTr("Del móvil…")
                        onClicked: { panel.trouble = ""; phone.open() }
                    }
                    Way {
                        id: keepThem
                        objectName: "varios-dejar"
                        visible: panel.step === 2 && panel.came && panel.work.madePdfs > 0
                        strong: false
                        width: parent.half
                        text: qsTr("Dejar en Papiro")
                        onClicked: {
                            var many = panel.work.keep()
                            if (many < 0) { panel.trouble = qsTr("No se ha podido guardar"); return }
                            panel.close()
                            panel.app.tell(many === 1 ? qsTr("Está en «Tus documentos»") : qsTr("Los %1 están en «Tus documentos»").arg(many))
                        }
                    }
                    Way {
                        objectName: "varios-guardar"
                        visible: panel.step === 2 && panel.came && panel.work.madePdfs === 0
                        strong: false
                        width: parent.half
                        text: qsTr("Guardar")
                        onClicked: { where.selectedFile = panel.work.resultName; where.open() }
                    }
                    Way {
                        id: share
                        objectName: "varios-compartir"
                        visible: panel.step === 2 && panel.came
                        width: parent.half
                        text: qsTr("Compartir")
                        onClicked: panel.trouble = panel.work.share() ? "" : qsTr("No se ha podido compartir")
                    }
                    Way {
                        id: go
                        objectName: "varios-seguir"
                        visible: panel.step < 2
                        width: panel.step === 0 ? parent.half : inside.width
                        strong: !panel.busy
                        enabled: panel.busy || (panel.chosen.length > 0 && (panel.step === 0 || ((panel.asked.length > 0 || panel.toTurn) && !panel.passwordShort && panel.signatureReady && !panel.opening)))
                        text: panel.busy ? qsTr("Parar") : panel.step === 0 ? (panel.chosen.length ? qsTr("Seguir (%1)").arg(panel.chosen.length) : qsTr("Seguir")) : qsTr("Empezar")
                        onClicked: {
                            if (panel.busy) panel.work.stop()
                            else if (panel.step === 0) { panel.trouble = ""; panel.step = 1 }
                            else panel.start()
                        }
                    }
                }
            }
        }
    }
    FileDialog {
        id: certificateFile
        title: qsTr("Elegir un certificado")
        onAccepted: panel.certified.takeFile(selectedFile.toString())
    }
    FileDialog {
        id: phone
        title: qsTr("Elegir los archivos")
        fileMode: FileDialog.OpenFiles
        onAccepted: panel.work.add(selectedFiles.map((one) => one.toString()))
    }
    FileDialog {
        id: where
        title: qsTr("Guardar")
        fileMode: FileDialog.SaveFile
        onAccepted: {
            if (panel.work.save(selectedFile.toString())) { panel.close(); panel.app.tell(qsTr("Guardado")) }
            else panel.trouble = qsTr("No se ha podido guardar")
        }
    }
}
