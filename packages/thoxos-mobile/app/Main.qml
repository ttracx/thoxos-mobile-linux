// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: root
    required property var session
    width: 390
    height: 780
    visible: true
    title: "ThoxMind"
    color: "#09090B"
    font.family: "Inter"
    font.pixelSize: 15
    readonly property color ink: "#FAFAFA"
    readonly property color muted: "#A1A1AA"
    readonly property color panel: "#18181B"
    readonly property color edge: "#3F3F46"
    readonly property color focusGreen: "#37C77A"
    readonly property bool ready: session.modelName.length > 0
    readonly property bool shortView: height < 505
    readonly property bool hasChat: session.turns.length > 0 || session.pending.length > 0
    readonly property bool overLimit: draft.length > 3000

    component Copy: Text {
        color: root.ink
        font.family: root.font.family
        font.pixelSize: 15
        textFormat: Text.PlainText
        wrapMode: Text.Wrap
    }
    component ActionKey: Button {
        id: action
        property bool primary: false
        property bool quiet: false
        implicitHeight: 48
        implicitWidth: Math.max(48, label.implicitWidth + 28)
        Accessible.name: text
        contentItem: Copy {
            id: label
            text: action.text
            font.pixelSize: 14
            font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            color: !action.enabled ? "#A1A1AA" : action.primary ? "#09090B" : root.ink
        }
        background: Rectangle {
            radius: 16
            color: action.down ? "#85858F" : action.primary && action.enabled ? "#05A451"
                : action.quiet ? "transparent" : "#27272A"
            border.color: action.visualFocus ? root.focusGreen : "transparent"
            border.width: 2
        }
    }

    Shortcut { sequence: "Escape"; enabled: !confirm.visible; onActivated: {
        if (draft.activeFocus) { draft.focus = false; Qt.inputMethod.hide() }
        else root.close()
    } }
    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(620, parent.width - (parent.width < 355 ? 28 : 40))
        height: parent.height - (root.shortView ? 12 : 32)
        spacing: root.shortView ? 6 : 14
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            Image {
                source: "thoxos.svg"
                sourceSize.width: 34; sourceSize.height: 34
                Layout.preferredWidth: 34; Layout.preferredHeight: 34
                Accessible.ignored: true
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 1
                Copy { text: "ThoxMind"; font.pixelSize: 20; font.weight: Font.DemiBold }
                Copy {
                    objectName: "status"
                    Layout.fillWidth: true
                    text: root.ready ? root.session.modelName + "  ·  On device" :
                          root.session.busy ? "Checking local model…" : "Model unavailable"
                    font.pixelSize: 12; color: root.muted; elide: Text.ElideRight
                    maximumLineCount: 1
                }
            }
            ActionKey {
                objectName: "clear"
                text: "Clear"; quiet: true
                visible: root.hasChat && !root.session.busy
                onClicked: confirm.open()
            }
        }
        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: root.edge }

        ScrollView {
            id: intro
            Layout.fillWidth: true; Layout.fillHeight: true
            visible: !root.hasChat
            clip: true
            contentWidth: availableWidth
            ColumnLayout {
                width: intro.availableWidth
                spacing: 12
                Item { Layout.preferredHeight: root.shortView ? 0 : Math.max(0, (intro.height - 350) / 2) }
                Copy {
                    text: "ThoxOS Mobile"
                    font.pixelSize: 13; font.weight: Font.Medium; color: root.muted
                }
                Copy {
                    Layout.fillWidth: true
                    text: "What are you\nworking on?"
                    font.pixelSize: width < 310 ? 30 : 36
                    font.weight: Font.DemiBold
                    font.letterSpacing: -1
                    lineHeight: 1.02
                }
                Copy {
                    Layout.fillWidth: true
                    text: "This chat stays on your device. Closing the app clears the conversation."
                    color: root.muted; lineHeight: 1.22
                }
                Item { Layout.preferredHeight: 4 }
                Repeater {
                    model: [
                        {title: "Make a checklist", prompt: "Turn these notes into a short checklist:\n"},
                        {title: "Draft a reply", prompt: "Write a brief, friendly reply to this message:\n"},
                        {title: "Explain a passage", prompt: "Explain this in plain language:\n"}
                    ]
                    delegate: Button {
                        id: starter
                        required property var modelData
                        required property int index
                        objectName: "starter" + index
                        Layout.fillWidth: true
                        implicitHeight: 52
                        Accessible.name: modelData.title
                        contentItem: RowLayout {
                            anchors.fill: parent; anchors.leftMargin: 16; anchors.rightMargin: 16
                            Copy { text: starter.modelData.title; Layout.fillWidth: true; font.weight: Font.Medium }
                            Copy { text: "↗"; color: root.muted; font.pixelSize: 18; Accessible.ignored: true }
                        }
                        background: Rectangle {
                            color: starter.down ? "#27272A" : root.panel
                            radius: 16; border.color: starter.visualFocus ? root.focusGreen : root.edge
                        }
                        onClicked: {
                            const prefix = modelData.prompt
                            if (!draft.text.startsWith(prefix)) draft.insert(0, prefix)
                            draft.cursorPosition = draft.length
                            draft.forceActiveFocus()
                        }
                    }
                }
                Item { Layout.preferredHeight: 12 }
            }
        }
        ListView {
            id: thread
            objectName: "thread"
            Layout.fillWidth: true; Layout.fillHeight: true
            visible: root.hasChat
            model: root.session.turns
            spacing: 18
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            onCountChanged: Qt.callLater(positionViewAtEnd)
            onHeightChanged: if (visible) Qt.callLater(positionViewAtEnd)
            ScrollBar.vertical: ScrollBar { width: 3 }
            delegate: Column {
                required property var modelData
                width: thread.width - 8
                spacing: 6
                Copy {
                    text: parent.modelData.role === "user" ? "You" : "ThoxMind"
                    color: parent.modelData.role === "user" ? root.muted : root.focusGreen
                    font.pixelSize: 13; font.weight: Font.DemiBold
                }
                Copy {
                    width: parent.width; text: parent.modelData.content
                    lineHeight: 1.23; font.pixelSize: 16
                }
            }
            footer: Copy {
                visible: root.session.pending.length > 0
                width: thread.width - 8
                topPadding: root.session.pending.length ? 14 : 0
                text: root.session.pending.length ? "You\n" + root.session.pending + "\n\nThinking on device…" : ""
                color: root.muted
            }
        }

        RowLayout {
            Layout.fillWidth: true
            visible: root.session.errorText.length > 0 || root.overLimit
            Copy {
                Layout.fillWidth: true
                text: root.overLimit ? "Please shorten your message to 3,000 characters." : root.session.errorText
                font.pixelSize: 13; color: "#FD8080"
            }
            ActionKey {
                objectName: "retry"
                visible: !root.ready
                text: "Retry"
                onClicked: root.session.check()
            }
        }
        Rectangle {
            Layout.fillWidth: true
            implicitHeight: Math.min(root.shortView ? 74 : 134, Math.max(64, draft.contentHeight + 36))
            radius: 20
            color: root.panel
            border.color: draft.activeFocus ? root.focusGreen : "#85858F"
            RowLayout {
                anchors.fill: parent
                anchors.margins: 8
                spacing: 8
                ScrollView {
                    Layout.fillWidth: true; Layout.fillHeight: true
                    contentWidth: availableWidth; clip: true
                    TextArea {
                        id: draft
                        objectName: "draft"
                        placeholderText: "Message ThoxMind"
                        Accessible.name: placeholderText
                        placeholderTextColor: root.muted; color: root.ink
                        selectionColor: "#3F3F46"; selectedTextColor: root.ink
                        background: null
                        padding: 10
                        verticalAlignment: TextEdit.AlignVCenter
                        font.pixelSize: 16
                        textFormat: TextEdit.PlainText
                        wrapMode: TextEdit.Wrap
                        readOnly: root.session.pending.length > 0
                        inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText
                        Keys.onReturnPressed: event => {
                            if ((event.modifiers & Qt.ControlModifier) && send.enabled) send.clicked()
                            else event.accepted = false
                        }
                    }
                }
                ActionKey {
                    id: send
                    objectName: "send"
                    Layout.alignment: Qt.AlignBottom
                    text: "Send"
                    primary: true
                    enabled: root.ready && !root.session.busy && !root.overLimit && draft.text.trim().length > 0
                    onClicked: { root.session.send(draft.text); Qt.inputMethod.hide() }
                }
            }
        }
        Copy {
            Layout.fillWidth: true
            visible: !root.shortView
            horizontalAlignment: Text.AlignHCenter
            text: root.session.turns.length > 8 ? "Only the last four exchanges go to the local model."
                  : "AI can make mistakes. Check important details."
            color: root.muted; font.pixelSize: 12
        }
    }
    Connections {
        target: root.session
        function onDelivered() { draft.clear(); Qt.callLater(thread.positionViewAtEnd) }
        function onChanged() { if (root.session.pending.length) Qt.callLater(thread.positionViewAtEnd) }
    }
    Dialog {
        id: confirm
        objectName: "confirmClear"
        anchors.centerIn: parent
        width: Math.min(340, root.width - 32)
        modal: true
        padding: 18
        background: Rectangle { color: root.panel; radius: 20; border.color: root.edge }
        contentItem: ColumnLayout {
            spacing: 16
            Copy {
                text: "Clear this conversation?"; font.pixelSize: 18; font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            Copy { text: "Messages will be removed from this view. Your draft will stay."; Layout.fillWidth: true; color: root.muted }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                ActionKey { text: "Cancel"; onClicked: confirm.reject() }
                ActionKey { objectName: "acceptClear"; text: "Clear"; onClicked: confirm.accept() }
            }
        }
        onAccepted: root.session.clear()
    }
}
