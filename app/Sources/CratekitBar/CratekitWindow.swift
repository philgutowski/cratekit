import AppKit
import CrateEngine
import SwiftUI

/// The Cratekit window's state (U1041): the section to show and Dismiss on
/// an older gate, which reads the gate fresh, asks once, then answers abort.
@MainActor
final class DetailModel: ObservableObject {
    static let windowId = "cratekit"

    /// The section the window scrolls to, asked again on every click (U1078).
    @Published var scroll = DetailScroll()
    /// What the last Dismiss came to, nil before one.
    @Published private(set) var dismissal: String?

    private let dismissing = GateDismissal.live()

    /// Dismiss `older` after one confirm naming what is abandoned. Nothing is
    /// answered unless the person chooses Dismiss in the alert.
    func dismiss(_ older: OlderGate, status: StatusModel) {
        Task {
            let step = await dismissing.prepare(older)
            guard case .confirm(let offer) = step else {
                show(step)
                return
            }
            NSApplication.shared.activate(ignoringOtherApps: true)
            let alert = NSAlert()
            alert.messageText = offer.question
            alert.informativeText = offer.detail
            alert.alertStyle = .warning
            alert.addButton(withTitle: "Dismiss")
            alert.addButton(withTitle: "Cancel")
            guard alert.runModal() == .alertFirstButtonReturn else { return }
            show(await dismissing.dismiss(offer))
            await status.refresh()
        }
    }

    private func show(_ step: DismissStep) {
        switch step {
        case .confirm: return
        case .dismissed(let said): dismissal = said
        case .failed(let problem):
            dismissal = problem
            let alert = NSAlert()
            alert.messageText = "Not dismissed"
            alert.informativeText = problem
            alert.runModal()
        }
    }
}

/// The window: every section, with colour status, the full detail ids and
/// all for copying, and the menu's actions.
struct DetailView: View {
    @ObservedObject var opener: WindowOpener
    @ObservedObject var detail: DetailModel
    @ObservedObject var status: StatusModel
    @ObservedObject var sync: SyncModel
    @ObservedObject var swipe: SwipeModel
    @ObservedObject var stuck: SwipeStuckModel
    @ObservedObject var gate: GateModel
    @ObservedObject var schedule: ScheduleModel
    @ObservedObject var backup: BackupModel
    @Environment(\.openWindow) private var openWindow

    var body: some View {
        let summary = status.summary(phones: swipe.facts, sync: sync, backup: backup)
        ScrollViewReader { reader in
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    Label(summary.verdict, systemImage: summary.verdictSymbolName)
                        .font(.title2)
                        .foregroundStyle(colour(summary.tone))
                    if opener.place == .hidden {
                        Label(PlainWords.iconHidden, systemImage: "menubar.rectangle")
                    }
                    ForEach(blocks) { block in
                        GroupBox(block.section.rawValue) {
                            VStack(alignment: .leading, spacing: 4) {
                                actions(block.section, summary)
                                DetailLines(lines: block.lines)
                            }
                            .frame(maxWidth: .infinity, alignment: .leading)
                        }
                        .id(block.section)
                    }
                    Button("Quit Cratekit") { NSApplication.shared.terminate(nil) }
                }
                .padding(20)
                .textSelection(.enabled)
            }
            .onAppear { reader.scrollTo(detail.scroll.section, anchor: .top) }
            .onChange(of: detail.scroll) { reader.scrollTo($0.section, anchor: .top) }
        }
        .frame(minWidth: 520, minHeight: 480)
        // Read again while the window is open, so the line goes once there is room.
        .task {
            while !Task.isCancelled {
                opener.look()
                try? await Task.sleep(nanoseconds: UInt64(IconWatch.interval * 1_000_000_000))
            }
        }
    }

    /// The sections with what the app itself knows added: the pass's progress
    /// or ending, the app's own apply, the swipe service and the last Dismiss.
    var blocks: [DetailBlock] {
        DetailSections.of(status.state, phones: swipe.state.phones.value).map { block -> DetailBlock in
            switch block.section {
            case .sync:
                // The pass's progress or ending first, in plain words (U1082).
                return DetailBlock(.sync, sync.lines + block.lines + ScheduleMenu.lines(schedule.state))
            case .phones:
                // A phone away over a day, and the step to bring it back (U1079).
                let away = PhoneReach.sentences(swipe.facts, now: Date()).map { MenuLine(.item, $0) }
                return DetailBlock(.phones, away + ServiceMenu.lines(swipe.state.service, down: swipe.state.serviceDown) + block.lines + stuck.lines)
            case .library:
                return DetailBlock(.library, block.lines + backup.lines(status))
            case .older:
                let said = detail.dismissal.map { [MenuLine(.item, "Last dismiss: \($0)")] } ?? []
                return DetailBlock(.older, block.lines + said)
            default:
                return block
            }
        }
    }

    @ViewBuilder
    func actions(_ section: DetailSection, _ summary: MenuSummary) -> some View {
        switch section {
        case .needsYou:
            ForEach(Array(summary.needsYou.enumerated()), id: \.offset) { _, action in
                actionButton(action, in: section)
            }
            HStack {
                // Reads what the menu reads when it opens (U1245).
                Button("Refresh") {
                    Task { await status.refresh() }
                    Task { await swipe.refresh() }
                }
                // Every problem the verdict counts is listed below with its step (U1081).
                if !Problems.of(status.state).isEmpty {
                    Button("Copy details") {
                        NSPasteboard.general.clearContents()
                        NSPasteboard.general.setString(
                            Problems.details(status.state, verdict: summary.verdict), forType: .string)
                    }
                }
            }
        case .library:
            BackupControls(backup: backup, status: status, sync: sync, stuck: stuck)
        case .phones:
            // The review lives here too, so the section the old button showed is no dead end.
            if let action = summary.swipe { actionButton(action, in: section) }
            // More than the backup holds the answers: the backup is offered too (U1081).
            if let offer = MenuSummary.phonesBackup(status.state) { actionButton(offer, in: section) }
            // All the menu's Phones submenu does, for an icon nobody can click (U1245).
            if let address = summary.phoneAddress { CopyPhoneAddress(address: address) }
            SwipeControls(model: swipe, waiting: status.swipeWaiting)
        case .sync:
            HStack(alignment: .top) {
                Button(summary.sync) { sync.start(SyncAvailability.of(status.state), status: status) }
                    .disabled(!summary.syncEnabled || stuck.applying || stuck.reviewing)
                Text(SyncWords.explainer).foregroundStyle(.secondary)
            }
            ScheduleControls(model: schedule)
            BackupScheduleControls()
        case .older:
            ForEach(summary.older, id: \.runId) { older in
                HStack {
                    Text(older.title)
                    Spacer()
                    Button("Open...") { act(.gate(runId: older.runId)) }
                    if older.dismissable {
                        Button("Dismiss...") { detail.dismiss(older, status: status) }
                    }
                }
            }
        default:
            EmptyView()
        }
    }

    /// One action in a section: a button that does something on every click,
    /// held while a review is under way, or plain text where it would only
    /// show this same section (U1078).
    @ViewBuilder
    func actionButton(_ action: MenuAction, in section: DetailSection) -> some View {
        if !action.acts(in: section) {
            Text(action.title)
        } else if action.target == .swipeReview,
                  let held = stuck.reviewHeld(syncRunning: sync.phase.isRunning, backingUp: backup.underWay(status)) {
            Button(held) {}.disabled(true)
        } else {
            Button(action.title) { act(action.target) }
        }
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
        case .swipeReview:
            stuck.review(syncRunning: sync.phase.isRunning, backingUp: backup.underWay(status), status: status) { run in
                gate.open(run: run)
                openWindow(id: GateModel.windowId)
            }
        }
    }

    func colour(_ tone: MenuSummary.Tone) -> Color {
        switch tone {
        case .good: return .green
        case .needsYou: return .orange
        case .problem: return .red
        case .working, .reading: return .secondary
        }
    }
}

/// Lines in the window: a heading bold, a problem red with its mark, and
/// every id, code and instant under one Details disclosure per section,
/// closed by default and selectable, so nothing shown before is lost (U1083).
struct DetailLines: View {
    let lines: [MenuLine]

    var body: some View {
        let shown = lines.filter { $0.kind != .detail }
        let details = lines.filter { $0.kind == .detail }
        ForEach(Array(shown.enumerated()), id: \.offset) { _, line in
            switch line.kind {
            case .heading:
                Text(line.text).bold()
            case .item, .detail:
                Text(line.text)
            case .problem:
                Label(line.text, systemImage: "exclamationmark.triangle").foregroundStyle(.red)
            }
        }
        if !details.isEmpty {
            DisclosureGroup(PlainWords.details) {
                VStack(alignment: .leading, spacing: 4) {
                    ForEach(Array(details.enumerated()), id: \.offset) { _, line in
                        Text(line.text).font(.caption)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .textSelection(.enabled)
            }
        }
    }
}
