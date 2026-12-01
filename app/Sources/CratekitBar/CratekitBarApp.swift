import AppKit
import CrateEngine
import SwiftUI

/// The menu bar app: an icon that says whether Cratekit needs Phillip, and a
/// menu of what `crate status` says, with no Dock icon (U966).
///
/// Sync runs a pass, `crate sync land`, and shows each step to where it
/// stops (U967); the gate window answers any waiting gate as `app` and mints
/// the backup acknowledgment a pass stopped at (U968). The swipe menu shows
/// the swipe service and the phones and pairs a phone (U1011). A phone's
/// answers stuck on rekordbox open or a backup stale are notified once per
/// reason, and applied by `crate swipe serve --apply-waiting` once rekordbox
/// quits (U1012). The app talks
/// to the engine only through crate's verbs, by way of CrateEngine, and writes
/// nothing itself.
@main
struct CratekitBarApp: App {
    @StateObject private var model: StatusModel
    @StateObject private var sync: SyncModel
    @StateObject private var gate = GateModel()
    @StateObject private var swipe = SwipeModel()
    @StateObject private var stuck: SwipeStuckModel

    init() {
        let sync = SyncModel()
        let stuck = SwipeStuckModel()
        _sync = StateObject(wrappedValue: sync)
        _stuck = StateObject(wrappedValue: stuck)
        _model = StateObject(wrappedValue: StatusModel(sync: sync, stuck: stuck))
        // LSUIElement in the bundle's Info.plist keeps the Dock icon away;
        // this keeps it away for an unbundled `swift run` too.
        NSApplication.shared.setActivationPolicy(.accessory)
    }

    var body: some Scene {
        MenuBarExtra {
            StatusMenuView(model: model, sync: sync, gate: gate, swipe: swipe, stuck: stuck)
        } label: {
            Image(systemName: model.icon.symbolName)
                .accessibilityLabel(model.icon.label)
                .help(model.icon.label)
        }
        Window("Cratekit gate", id: GateModel.windowId) {
            GateView(gate: gate, status: model, sync: sync)
        }
        Window("Pair a phone", id: PairingView.windowId) {
            PairingView(model: swipe)
        }
        .windowResizability(.contentSize)
    }
}

/// The status the menu and the icon show, refreshed every minute and when
/// the menu opens, one call at a time.
@MainActor
final class StatusModel: ObservableObject {
    @Published private(set) var state = StatusState.initial

    private let refresher = StatusRefresher.live()
    private let sync: SyncModel
    private let stuck: SwipeStuckModel
    private var ticking: Task<Void, Never>?
    private var menuOpens: NSObjectProtocol?

    var icon: StatusIcon { StatusIcon(state) }
    var lines: [MenuLine] { StatusMenu.lines(for: state) }
    /// Each phone's answers waiting, or why they could not be read: a failed
    /// status call is said, never shown as not read yet.
    var swipeWaiting: Readable<SwipeFacts>? {
        if let current = state.current { return current.glance.swipe }
        if let failure = state.failure { return .unreadable(failure.message) }
        return nil
    }

    init(sync: SyncModel, stuck: SwipeStuckModel) {
        self.sync = sync
        self.stuck = stuck
        ticking = Task { [weak self] in
            while !Task.isCancelled {
                await self?.refresh()
                try? await Task.sleep(nanoseconds: UInt64(StatusRefresher.interval * 1_000_000_000))
            }
        }
        // The menu bar extra's menu is the app's only menu, so a menu that
        // begins tracking is the status menu opening.
        menuOpens = NotificationCenter.default.addObserver(
            forName: NSMenu.didBeginTrackingNotification, object: nil, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in await self?.refresh() }
        }
    }

    /// Read status, then hand a reading that succeeded to the stuck answers'
    /// watch, never a failed one.
    func refresh() async {
        state = await refresher.refresh()
        if let glance = state.current?.glance {
            stuck.read(glance, busy: sync.phase.isRunning, status: self)
        }
    }
}

/// The Sync item's state: the pass running or how the last one ended, one
/// pass at a time, and status read again when a pass ends.
@MainActor
final class SyncModel: ObservableObject {
    @Published private(set) var phase = SyncPhase.idle
    private var controller: SyncController!

    init() {
        controller = SyncController.live { [weak self] phase in
            Task { @MainActor in self?.phase = phase }
        }
    }

    var lines: [MenuLine] {
        switch phase {
        case .idle: return []
        case .running(let progress): return progress.lines
        case .ended(let ending): return ending.lines
        }
    }

    /// Start a pass when the glance allows one, then read status when it ends,
    /// so the glance shows whatever now waits.
    /// The ending the last pass came to, nil while none has ended.
    var ending: SyncEnding? {
        if case .ended(let ending) = phase { return ending }
        return nil
    }

    func start(_ availability: SyncAvailability, status: StatusModel) {
        guard let pass = controller.start(availability) else { return }
        Task {
            _ = await pass.value
            await status.refresh()
        }
    }
}

/// The menu: the status lines, a button per waiting gate, Sync, the swipe
/// menu, then Refresh and Quit.
struct StatusMenuView: View {
    @ObservedObject var model: StatusModel
    @ObservedObject var sync: SyncModel
    @ObservedObject var gate: GateModel
    @ObservedObject var swipe: SwipeModel
    @ObservedObject var stuck: SwipeStuckModel
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        MenuLinesView(lines: model.lines)
        MenuLinesView(lines: stuck.lines)
        ForEach(waitingGates, id: \.runId) { one in
            Button("Answer \(one.verb) at \(one.gate)...") { show { gate.open(run: one.runId) } }
        }
        Divider()
        let availability = SyncAvailability.of(model.state)
        Button(sync.phase.isRunning ? "Sync is running" : "Sync") {
            sync.start(availability, status: model)
        }
        // Held while the app's own swipe apply runs, as that apply holds for a pass.
        .disabled(sync.phase.isRunning || stuck.applying || availability.reason != nil)
        if !sync.phase.isRunning, let reason = availability.reason {
            Text(reason)
        }
        MenuLinesView(lines: sync.lines)
        switch sync.ending {
        case .some(.atGate(_, let run, _, _)):
            Button("Answer the landing gate...") { show { gate.open(run: run) } }
        case .some(.atAcknowledgment(_, _, let passRun)):
            Button("Acknowledge the backup...") { show { gate.openAcknowledgment(passRun: passRun) } }
        default:
            EmptyView()
        }
        Divider()
        SwipeMenuView(model: swipe, waiting: model.swipeWaiting)
        Divider()
        Button("Refresh") {
            Task { await model.refresh() }
        }
        .keyboardShortcut("r")
        Button("Quit Cratekit") {
            NSApplication.shared.terminate(nil)
        }
        .keyboardShortcut("q")
    }
}

extension StatusMenuView {
    /// The gates the glance lists as waiting, each opened in the gate window.
    var waitingGates: [WaitingGate] {
        guard case .value(let items)? = model.state.current?.glance.gates else { return [] }
        return items.compactMap { item in
            if case .gate(let one) = item { return one }
            return nil
        }
    }

    /// Bring the gate window forward with `prepare` done.
    func show(_ prepare: () -> Void) {
        prepare()
        openWindow(id: GateModel.windowId)
        NSApplication.shared.activate(ignoringOtherApps: true)
    }
}

/// Menu lines as menu items: a heading bold, a problem with its mark.
struct MenuLinesView: View {
    let lines: [MenuLine]

    var body: some View {
        ForEach(Array(lines.enumerated()), id: \.offset) { _, line in
            switch line.kind {
            case .heading:
                Text(line.text).bold()
            case .item:
                Text(line.text)
            case .problem:
                Label(line.text, systemImage: "exclamationmark.triangle")
            }
        }
    }
}
