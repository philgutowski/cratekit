import AppKit
import CrateEngine
import SwiftUI

/// The swipe service, the paired phones and pairing, in the menu (U1011)
/// and the window (U1245).
///
/// Read at launch, when the menu opens, and when the app is opened again or
/// Refresh is chosen, never on the minute. Each action runs one existing `crate` verb, then shows what
/// that verb said.
@MainActor
final class SwipeModel: ObservableObject {
    @Published private(set) var state = SwipePanelState()

    private let panel = SwipePanel.live()
    private var menuOpens: NSObjectProtocol?

    init() {
        menuOpens = NotificationCenter.default.addObserver(
            forName: NSMenu.didBeginTrackingNotification, object: nil, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in await self?.refresh() }
        }
        Task { await refresh() }
    }

    /// The service and the phones, as the menu's summary reads them.
    var facts: PhoneFacts { PhoneFacts(service: state.service, phones: state.phones, tailnet: state.tailnet) }

    func refresh() async { state = await panel.refresh() }
    func install() async { state = await panel.install() }
    func restart() async { state = await panel.restart() }
    /// Revoke `phone` once the person answers Revoke to the one question
    /// (U1083); Cancel runs nothing.
    func revoke(_ phone: PairedPhone, waiting: Readable<SwipeFacts>?) async {
        state = await panel.revoke(phone, waiting: waiting) { question in
            await MainActor.run { SwipeModel.ask(question) }
        }
    }

    @MainActor static func ask(_ question: RevokeQuestion) -> Bool {
        NSApplication.shared.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = question.title
        alert.informativeText = question.message
        alert.alertStyle = .warning
        alert.addButton(withTitle: RevokeQuestion.revoke)
        alert.addButton(withTitle: RevokeQuestion.cancel)
        // Return never revokes, since revoking cannot be undone; Escape still cancels.
        alert.buttons[0].keyEquivalent = ""
        return alert.runModal() == .alertFirstButtonReturn
    }

    func setNeverRemoves(_ phone: String, _ on: Bool) async { state = await panel.setNeverRemoves(phone, on) }
    func pair(_ cap: PhoneCap) async { state = await panel.pair(cap) }
    func closePairing() async {
        await panel.closePairing()
        state = await panel.state
    }
}

/// Copies the address a phone opens, in the menu and the window.
struct CopyPhoneAddress: View {
    let address: String

    var body: some View {
        Button("Copy phone address") {
            NSPasteboard.general.clearContents()
            NSPasteboard.general.setString(address, forType: .string)
        }
    }
}

/// The swipe row, the Phones submenu and Pair a phone.
struct SwipeMenuView: View {
    @ObservedObject var model: SwipeModel
    let waiting: Readable<SwipeFacts>?

    var body: some View {
        MenuLinesView(lines: ServiceMenu.lines(model.state.service, down: model.state.serviceDown))
        SwipeControls(model: model, waiting: waiting)
    }
}

/// The service's actions, the Phones menu and Pair a phone, in the menu and
/// in the window (U1245).
struct SwipeControls: View {
    @ObservedObject var model: SwipeModel
    /// The glance's swipe facts, for each phone's answers waiting.
    let waiting: Readable<SwipeFacts>?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        ForEach(ServiceMenu.actions(model.state.service, down: model.state.serviceDown), id: \.self) { action in
            switch action {
            case .install:
                Button("Install the swipe service") { Task { await model.install() } }
            case .restart:
                Button("Restart the swipe service") { Task { await model.restart() } }
            }
        }
        if let problem = model.state.actionProblem {
            Label(problem, systemImage: "exclamationmark.triangle")
        }
        Menu("Phones") {
            switch model.state.phones {
            case .notYet:
                Text("Not read yet")
            case .problem(let message):
                Label("Phones could not be read: \(message)", systemImage: "exclamationmark.triangle")
            case .value(let phones):
                if phones.isEmpty { Text("No phone paired") }
                ForEach(phones, id: \.phone) { phone in
                    Menu(PhoneList.line(phone, waiting: waiting, now: Date())) {
                        Toggle("Dislikes only mark, never delete", isOn: Binding(
                            get: { phone.neverRemoves },
                            set: { on in Task { await model.setNeverRemoves(phone.phone, on) } }))
                        Button("Revoke \(phone.label)...") { Task { await model.revoke(phone, waiting: waiting) } }
                    }
                }
            }
        }
        Menu("Pair a phone") {
            Button("A phone that can delete tracks") { pair(.remove) }
            Button("A phone that only marks dislikes") { pair(.mark) }
        }
    }

    private func pair(_ cap: PhoneCap) {
        Task {
            await model.pair(cap)
            openWindow(id: PairingView.windowId)
            NSApplication.shared.activate(ignoringOtherApps: true)
        }
    }
}

/// The pairing code as a QR code the phone scans, with its digits beside.
struct PairingView: View {
    static let windowId = "pair-a-phone"
    @ObservedObject var model: SwipeModel

    var body: some View {
        VStack(spacing: 12) {
            switch model.state.pairing {
            case .none, .some(.notYet):
                Text("Choose Pair a phone in the Cratekit menu or window.")
            case .some(.problem(let message)):
                Label(message, systemImage: "exclamationmark.triangle")
            case .some(.value(let code)):
                if let image = PairingQR.image(code.payload) {
                    Image(decorative: image, scale: 1)
                        .interpolation(.none)
                        .accessibilityLabel("QR code for pairing code \(code.shown)")
                } else {
                    Label("The QR code could not be drawn", systemImage: "exclamationmark.triangle")
                }
                Text(code.shown).font(.system(.title, design: .monospaced))
                ForEach(code.instructions(), id: \.self) { line in
                    Text(line).font(.caption).multilineTextAlignment(.center)
                }
            }
        }
        .padding(24)
        .frame(minWidth: 320)
        .onDisappear { Task { await model.closePairing() } }
    }
}
