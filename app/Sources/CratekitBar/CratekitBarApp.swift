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
    @StateObject private var gate: GateModel
    @StateObject private var swipe = SwipeModel()
    @StateObject private var stuck: SwipeStuckModel
    @StateObject private var detail = DetailModel()
    @StateObject private var schedule = ScheduleModel()
    @StateObject private var backup: BackupModel

    init() {
        let sync = SyncModel()
        let stuck = SwipeStuckModel()
        let backup = BackupModel()
        _sync = StateObject(wrappedValue: sync)
        // The approval window hands each answer to the sync, so its ending
        // says how the landing it stopped at ended (U1106).
        _gate = StateObject(wrappedValue: GateModel(sync: sync))
        _stuck = StateObject(wrappedValue: stuck)
        _backup = StateObject(wrappedValue: backup)
        _model = StateObject(wrappedValue: StatusModel(sync: sync, stuck: stuck, backup: backup))
        // LSUIElement in the bundle's Info.plist keeps the Dock icon away;
        // this keeps it away for an unbundled `swift run` too.
        NSApplication.shared.setActivationPolicy(.accessory)
    }

    var body: some Scene {
        MenuBarExtra {
            StatusMenuView(model: model, sync: sync, gate: gate, swipe: swipe, stuck: stuck, detail: detail, schedule: schedule, backup: backup)
        } label: {
            let summary = model.summary(phones: swipe.facts, sync: sync, backup: backup)
            HStack(spacing: 2) {
                // The record with the state's badge; the plain symbol when
                // the app runs unbundled and has no mark in its resources.
                if let mark = MenuBarMark.image(badge: summary.symbolName) {
                    Image(nsImage: mark)
                } else {
                    Image(systemName: summary.symbolName)
                }
                if let badge = summary.badge { Text(badge) }
            }
            .accessibilityLabel(summary.label)
            .help(summary.label)
        }
        Window("Cratekit", id: DetailModel.windowId) {
            DetailView(detail: detail, status: model, sync: sync, swipe: swipe, stuck: stuck, gate: gate, schedule: schedule, backup: backup)
        }
        Window(PlainWords.approvalWindow, id: GateModel.windowId) {
            GateView(gate: gate, status: model, sync: sync, detail: detail)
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
    private let backup: BackupModel
    private var ticking: Task<Void, Never>?
    private var menuOpens: NSObjectProtocol?

    /// The menu's summary, the app's own pass and its acknowledgment folded in.
    func summary(phones: PhoneFacts, sync: SyncModel, backup: BackupModel) -> MenuSummary {
        MenuSummary.of(
            state, phones: phones, syncRunning: sync.phase.isRunning, backupRunning: backup.running,
            pending: MenuSummary.pending(after: sync.ending), progress: sync.progress,
            lastSync: sync.last)
    }
    /// Each phone's answers waiting, or why they could not be read: a failed
    /// status call is said, never shown as not read yet.
    var swipeWaiting: Readable<SwipeFacts>? {
        if let current = state.current { return current.glance.swipe }
        if let failure = state.failure { return .unreadable(failure.message) }
        return nil
    }

    init(sync: SyncModel, stuck: SwipeStuckModel, backup: BackupModel) {
        self.sync = sync
        self.stuck = stuck
        self.backup = backup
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
            // A backup running holds the apply, as the apply holds a backup (U1081).
            let applying = stuck.read(glance, busy: sync.phase.isRunning || backup.underWay(self), status: self)
            sync.read(glance, opened: stuck.opened)
            // After the swipe watch, so a quit that starts the apply holds the
            // backup it also owes until the apply ends (U1102).
            backup.read(glance, applyDue: applying, status: self, sync: sync, stuck: stuck)
        }
    }
}

/// The Sync item's state: the pass running or how the last one ended, one
/// pass at a time, and status read again when a pass ends.
@MainActor
final class SyncModel: ObservableObject {
    @Published private(set) var phase = SyncPhase.idle
    /// The last ending and when the app read it, for `Last sync` (U1082).
    @Published private(set) var last: LastSync?
    /// What the engine said when it refused the app's answer to the landing
    /// the pass stopped at, shown under its waiting ending (U1106).
    @Published private(set) var refusal: [MenuLine] = []
    /// How many passes have ended, so the watch tells two endings alike apart.
    private var ended = 0
    private var controller: SyncController!
    private var watch = SyncWatch()
    private let notices = StuckNotices()

    init() {
        controller = SyncController.live { [weak self] phase in
            Task { @MainActor in self?.update(phase) }
        }
    }

    private func update(_ next: SyncPhase) {
        phase = next
        switch next {
        case .ended(let ending):
            ended += 1
            last = LastSync(ending, at: Date())
        case .running:
            last = nil
            refusal = []
        case .idle:
            break
        }
    }

    /// The window's lines: the progress in the menu's words, or the ending's
    /// plain sentence first with the engine's lines under Details.
    var lines: [MenuLine] {
        switch phase {
        case .idle: return []
        case .running(let progress): return SyncWords.lines(progress)
        case .ended(let ending):
            // A refused answer is named under the sentence and its step, above Details.
            let lines = ending.windowLines
            let head = lines.prefix { $0.kind != .detail }
            return Array(head) + refusal + lines.dropFirst(head.count)
        }
    }

    /// The ending after the approval window's answer `answer` (U1106): a
    /// landing applied or dismissed says so, a refusal is named under the
    /// ending that still waits, and any other answer changes nothing.
    func settle(_ answer: GateAnswer) {
        guard case .ended(let ending) = phase,
            let read = ending.answered(
                run: answer.run, gate: answer.gate, option: answer.option, result: answer.result, at: Date())
        else { return }
        refusal = read.refusal
        if read.ending != ending { show(read.ending) }
    }

    /// Show `next` in place of the ended pass's ending; `Last sync` is
    /// dated when the landing is first read settled.
    private func show(_ next: SyncEnding) {
        let firstSettled = next.settled != nil && last?.ending.settled == nil
        phase = .ended(next)
        last = LastSync(next, at: firstSettled ? Date() : last?.at ?? Date())
    }

    /// The running pass's progress, nil when none runs.
    var progress: SyncProgress? {
        if case .running(let progress) = phase { return progress }
        return nil
    }

    /// Post or clear what a good reading makes news (U1082); `opened` are
    /// the runs the app itself brought to a gate and opened.
    func read(_ glance: Glance, opened: Set<String>) {
        // A GATE ANSWERED ELSEWHERE NO LONGER WAITS HERE (U1106): a landing
        // or pair run the reading no longer lists is read as answered.
        if case .ended(let ending) = phase, let next = ending.reread(glance, at: Date()) {
            refusal = []
            show(next)
        }
        let seen = SyncSeen(
            running: phase.isRunning, ended: ended, ending: ending, leftovers: controller.leftovers)
        for step in watch.read(glance, sync: seen, opened: opened) {
            switch step {
            case .notify(let notice): notices.post(identifier: notice.identifier, title: notice.title, body: notice.body)
            case .clear(let identifier): notices.clear(identifier: identifier)
            }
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

/// The menu (U1041): a plain verdict, up to three things that need Phillip,
/// one line each for the library, sync and the phones, when the night pass
/// next runs or that it is off (U1074), the night pass when it stopped, older gates in a submenu, then the Cratekit window, Refresh and
/// Quit. Every detail, ids included, is in the window.
struct StatusMenuView: View {
    @ObservedObject var model: StatusModel
    @ObservedObject var sync: SyncModel
    @ObservedObject var gate: GateModel
    @ObservedObject var swipe: SwipeModel
    @ObservedObject var stuck: SwipeStuckModel
    @ObservedObject var detail: DetailModel
    @ObservedObject var schedule: ScheduleModel
    @ObservedObject var backup: BackupModel
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        let summary = model.summary(phones: swipe.facts, sync: sync, backup: backup)
        Text(summary.verdict).bold()
        ForEach(Array(summary.needsYou.enumerated()), id: \.offset) { _, action in
            if action.target == .swipeReview,
               let held = stuck.reviewHeld(syncRunning: sync.phase.isRunning, backingUp: backup.underWay(model)) {
                Button(held) {}.disabled(true)
            } else {
                Button(action.title) { act(action.target) }
            }
        }
        Divider()
        Text(summary.library)
        Button(summary.sync) {
            sync.start(SyncAvailability.of(model.state), status: model)
        }
        // Held while the app's own swipe apply runs, as that apply holds for a pass.
        .disabled(!summary.syncEnabled || stuck.applying || stuck.reviewing)
        .help(SyncWords.explainer)
        if let last = summary.lastSync {
            Button(last.title) { act(last.target) }
        }
        Menu(summary.phones) {
            // A phone away over a day, in full (U1079).
            ForEach(PhoneReach.sentences(swipe.facts, now: Date()), id: \.self) { Text($0) }
            if let address = summary.phoneAddress {
                Button("Copy phone address") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(address, forType: .string)
                }
                Divider()
            }
            SwipeMenuView(model: swipe, waiting: model.swipeWaiting)
        }
        Button(ScheduleMenu.line(schedule.state.reading)) { act(.window(.sync)) }
        if let night = summary.night {
            Menu(night.title) {
                Button("Show what to do...") { act(night.target) }
            }
        }
        if !summary.older.isEmpty {
            Menu(MenuSummary.olderTitle(summary.older.count)) {
                ForEach(summary.older, id: \.runId) { older in
                    Menu(older.title) {
                        Button("Open...") { act(.gate(runId: older.runId)) }
                        if older.dismissable {
                            Button("Dismiss...") { detail.dismiss(older, status: model) }
                        }
                    }
                }
            }
        }
        Divider()
        Button("Open Cratekit...") { act(.window(.needsYou)) }
        Button("Refresh") {
            Task { await model.refresh() }
        }
        .keyboardShortcut("r")
        Button("Quit Cratekit") {
            NSApplication.shared.terminate(nil)
        }
        .keyboardShortcut("q")
    }

    func act(_ target: MenuTarget) {
        switch target {
        case .gate(let run):
            gate.open(run: run)
            openWindow(id: GateModel.windowId)
        case .acknowledgment(let passRun):
            gate.openAcknowledgment(passRun: passRun)
            openWindow(id: GateModel.windowId)
        case .window(let section):
            detail.scroll.go(section)
            openWindow(id: DetailModel.windowId)
        case .swipeReview:
            stuck.review(syncRunning: sync.phase.isRunning, backingUp: backup.underWay(model), status: model) { run in
                gate.open(run: run)
                openWindow(id: GateModel.windowId)
                NSApplication.shared.activate(ignoringOtherApps: true)
            }
        }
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
            case .detail:
                // The menu shows no id; the window keeps it under Details (U1083).
                EmptyView()
            }
        }
    }
}
