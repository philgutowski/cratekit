import AppKit
import CrateEngine
import SwiftUI

/// The swipe service, the paired phones and pairing, in the menu (U1011).
///
/// Read at launch and when the menu opens, never on the minute. Each action runs one existing `crate` verb, then shows what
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
    func revoke(_ phone: String) async { state = await panel.revoke(phone) }
    func setNeverRemoves(_ phone: String, _ on: Bool) async { state = await panel.setNeverRemoves(phone, on) }
    func pair(_ cap: PhoneCap) async { state = await panel.pair(cap) }
    func closePairing() async {
        await panel.closePairing()
        state = await panel.state
    }
}

/// The swipe row, the Phones submenu and Pair a phone.
struct SwipeMenuView: View {
    @ObservedObject var model: SwipeModel
    /// The glance's swipe facts, for each phone's answers waiting.
    let waiting: Readable<SwipeFacts>?
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        MenuLinesView(lines: ServiceMenu.lines(model.state.service, down: model.state.serviceDown))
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
                        Toggle("Never removes", isOn: Binding(
                            get: { phone.neverRemoves },
                            set: { on in Task { await model.setNeverRemoves(phone.phone, on) } }))
                        Button("Revoke \(phone.label)") { Task { await model.revoke(phone.phone) } }
                    }
                }
            }
        }
        Menu("Pair a phone") {
            Button("Whose dislikes may remove") { pair(.remove) }
            Button("That never removes") { pair(.mark) }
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
                Text("Choose Pair a phone in the menu.")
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
                Text("Until \(code.expires), for one phone that \(code.cap == PhoneCap.mark.rawValue ? "never removes" : "may remove")")
                    .font(.caption)
            }
        }
        .padding(24)
        .frame(minWidth: 320)
        .onDisappear { Task { await model.closePairing() } }
    }
}
