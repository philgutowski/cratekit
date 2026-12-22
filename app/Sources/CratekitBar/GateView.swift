import AppKit
import CrateEngine
import SwiftUI

/// What the gate window shows: a run's gate, or the backup acknowledgment a
/// pass stopped at (U968).
enum GateWindowSubject: Equatable {
    case gate(run: String)
    case acknowledgment(passRun: String?)
}

/// The gate window's state. The engine decides; this only shows and taps.
@MainActor
final class GateModel: ObservableObject {
    static let windowId = "gate"

    @Published private(set) var subject: GateWindowSubject?
    @Published private(set) var phase = GatePhase.idle
    @Published private(set) var acknowledgment: AcknowledgmentOutcome?
    @Published private(set) var acknowledging = false
    @Published private(set) var continuation: String?
    @Published var confirming: (option: String, words: GateConfirmation, screen: GateScreen)?
    @Published private(set) var refusal: String?
    private var session: GateSession!

    /// `sync` hears each answer's result, so the sync's ending says how the
    /// landing it stopped at ended (U1106).
    private weak var sync: SyncModel?

    init(sync: SyncModel) {
        self.sync = sync
        session = GateSession.live(
            changed: { [weak self] phase in
                Task { @MainActor in self?.phase = phase }
            },
            answered: { [weak sync] answer in
                Task { @MainActor in sync?.settle(answer) }
            })
    }

    var confirmingShown: Bool {
        get { confirming != nil }
        set { if !newValue { confirming = nil } }
    }

    func open(run: String) {
        subject = .gate(run: run)
        refusal = nil
        confirming = nil
        session.open(run)
    }

    func openAcknowledgment(passRun: String?) {
        subject = .acknowledgment(passRun: passRun)
        acknowledgment = nil
        continuation = nil
    }

    /// A tap on an option: refused, asked to confirm, or sent. `named` is
    /// the approval's plain name, for the confirm's words alone.
    func tap(_ option: String, confirmedOn: GateScreen? = nil, named: String? = nil) {
        refusal = nil
        switch session.answer(option, confirmedOn: confirmedOn, named: named) {
        case .sent:
            confirming = nil
            // Until it ends, a reading does not take its gate for answered elsewhere (U1106).
            if case .answering(let screen, _, _) = session.phase { sync?.began(run: screen.runId) }
        case .needsConfirmation(let words, let screen):
            confirming = (option, words, screen)
        case .refused(let why):
            refusal = why
        }
    }

    /// Mint the acknowledgment as the app, then continue the stop's pass when
    /// the glance allows one.
    func acknowledge(status: StatusModel, sync: SyncModel) {
        guard case .acknowledgment(let passRun) = subject, !acknowledging else { return }
        acknowledging = true
        Task {
            let result = await GateSession.liveRun(GateCall.acknowledge) { _ in }
            let outcome = AcknowledgmentOutcome(result)
            acknowledgment = outcome
            acknowledging = false
            guard case .minted = outcome else { return }
            await status.refresh()
            let availability = SyncAvailability.of(status.state)
            if let go = outcome.continuing(passRun, availability: availability) {
                continuation = "The sync continues"
                sync.start(go, status: status)
            } else {
                continuation = availability.reason ?? "The sync could not continue"
            }
        }
    }
}

/// The one approval window: any gate through the same screen, the landing's
/// verdict first, and the backup check, in the menu's words (U1083).
struct GateView: View {
    @ObservedObject var gate: GateModel
    @ObservedObject var status: StatusModel
    @ObservedObject var sync: SyncModel
    @ObservedObject var detail: DetailModel
    @Environment(\.openWindow) private var openWindow

    /// The open approval's plain name, as the glance gives it.
    var named: String? {
        guard case .gate(let run)? = gate.subject else { return nil }
        return PlainWords.approvalName(run: run, in: status.state)
    }

    /// The window's title: the approval's plain name, or the backup check.
    var title: String {
        switch gate.subject {
        case .gate(let run)?: return PlainWords.approvalTitle(run: run, in: status.state)
        case .acknowledgment?: return "Backup check"
        case nil: return PlainWords.approvalWindow
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    switch gate.subject {
                    case .none:
                        Text(PlainWords.noApprovalOpen)
                    case .some(.gate):
                        phaseView
                    case .some(.acknowledgment(let passRun)):
                        acknowledgmentView(passRun)
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding()
            }
            // The answer stays in view below the scroll, however long the plan (U1064).
            if case .gate = gate.subject, let screen = gate.phase.shownScreen, screen.missing == nil {
                Divider()
                AnswerBar(screen: screen) { gate.tap($0, named: named) }
                    .padding()
            }
        }
        .frame(minWidth: 480, minHeight: 360)
        .navigationTitle(title)
        // The confirm says the act and what happens; the answer stays bound
        // to the screen it was asked on, whatever the words (U1083).
        .alert(gate.confirming?.words.title ?? "", isPresented: $gate.confirmingShown) {
            Button(gate.confirming?.words.button ?? "") {
                if let asked = gate.confirming { gate.tap(asked.option, confirmedOn: asked.screen, named: named) }
            }
            Button("Cancel", role: .cancel) { gate.confirming = nil }
        } message: {
            Text(gate.confirming?.words.message ?? "")
        }
    }

    @ViewBuilder private var phaseView: some View {
        switch gate.phase {
        case .idle:
            Text("Nothing shown yet")
        case .loading:
            Text("Reading the plan...")
        case .showing(let screen, let note):
            if let note { Label(note.said, systemImage: "arrow.triangle.2.circlepath") }
            ScreenView(screen: screen, refusal: gate.refusal, named: named, note: note?.engine)
        case .answering(_, let option, let progress):
            Text(PlainWords.progressing(option)).bold()
            MenuLinesText(lines: progress.lines)
        case .answered(let lines, let plain):
            if plain.isEmpty {
                MenuLinesText(lines: lines)
            } else {
                ForEach(Array(plain.enumerated()), id: \.offset) { _, line in Text(line) }
                DisclosureGroup(PlainWords.details) {
                    VStack(alignment: .leading, spacing: 4) { MenuLinesText(lines: lines) }
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)
                }
            }
            Button("Refresh status") { Task { await status.refresh() } }
        case .failed(let message):
            Label(message, systemImage: "exclamationmark.triangle")
        }
    }

    @ViewBuilder private func acknowledgmentView(_ passRun: String?) -> some View {
        Text("The sync stopped to check the backups").bold()
        Text("Cratekit checks that both backups are under five days old before new music lands.")
        if let outcome = gate.acknowledgment {
            DetailLines(lines: outcome.lines)
            // A backup too old is settled by one, from the window's Library (U1081).
            if outcome.offersBackup {
                Button("Back up now...") {
                    detail.scroll.go(.library)
                    openWindow(id: DetailModel.windowId)
                }
            }
            if let continuation = gate.continuation { Text(continuation) }
        } else {
            Button(gate.acknowledging ? "Checking the backups..." : "Confirm and continue the sync") {
                gate.acknowledge(status: status, sync: sync)
            }
            .disabled(gate.acknowledging)
        }
        if !sync.lines.isEmpty {
            Divider()
            MenuLinesText(lines: sync.lines)
        }
    }
}

/// One gate's screen (U1064): its plain summary, the rehearsal's verdict and
/// each track in words, with every fact under a Details disclosure closed by
/// default. A gate with no summary says so under its verdict line and keeps
/// its facts under Details too (U1083). The answer buttons are the window's
/// `AnswerBar`.
struct ScreenView: View {
    let screen: GateScreen
    let refusal: String?
    /// The approval's plain name, nil when the glance gives none.
    let named: String?
    /// The engine's message when the screen is shown again, for Details.
    let note: String?
    @State private var detailsShown = false

    var body: some View {
        // The backup check that holds Approve, first, in its own words (U1177).
        if let hold = screen.backupHold, let held = hold.holdsApproval {
            Label(held, systemImage: "externaldrive.badge.exclamationmark").font(.headline)
            DetailLines(lines: hold.lines)
        }
        if let summary = screen.summary {
            ForEach(Array(summary.headline.enumerated()), id: \.offset) { index, line in
                Text(line).font(index == 0 ? .headline : .body)
            }
            if let verdict = summary.verdict {
                Label(verdict, systemImage: summary.blocked == nil ? "checkmark.seal" : "xmark.seal")
            }
            if let blocked = summary.blocked {
                Label(blocked, systemImage: "hand.raised")
            }
            ForEach(Array(summary.tracks.enumerated()), id: \.offset) { _, line in
                Text(line)
            }
            if let refusal { Label(refusal, systemImage: "hand.raised") }
            details
        } else {
            if let verdict = screen.verdict {
                Label(verdict.words, systemImage: verdict.appMayApply ? "checkmark.seal" : "xmark.seal")
                    .font(.headline)
            }
            Text(screen.missing == nil
                ? "\(named ?? "This approval") has no summary here; Details has its plan."
                : "This plan cannot be shown here; Details says how to show it.")
            if let refusal { Label(refusal, systemImage: "hand.raised") }
            if screen.missing == nil {
                ForEach(screen.options.compactMap(screen.unavailable), id: \.self) { why in
                    Text(why).foregroundColor(.secondary)
                }
            }
            details
        }
    }

    /// Every fact the screen carries, closed by default and selectable.
    private var details: some View {
        DisclosureGroup(PlainWords.details, isExpanded: $detailsShown) {
            VStack(alignment: .leading, spacing: 4) {
                ForEach(Array((screen.detailLines + (note.map { [$0] } ?? [])).enumerated()), id: \.offset) { _, line in
                    Text(line).font(.caption)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .textSelection(.enabled)
        }
    }
}

/// The answer buttons, kept below the scroll, each labelled in the menu's
/// words (`PlainWords.label`), as `GateScreen.offeredOptions` and
/// `defaultOption` choose them; what a tap sends stays the option.
struct AnswerBar: View {
    let screen: GateScreen
    let tap: (String) -> Void

    var body: some View {
        HStack {
            Spacer()
            ForEach(screen.offeredOptions, id: \.self) { option in
                let why = screen.unavailable(option)
                let button = Button(PlainWords.label(option)) { tap(option) }
                    .disabled(why != nil)
                    .help(why ?? "")
                if option == screen.defaultOption {
                    button.keyboardShortcut(.defaultAction)
                } else {
                    button
                }
            }
        }
    }
}

/// Menu lines as text in a window.
struct MenuLinesText: View {
    let lines: [MenuLine]

    var body: some View {
        ForEach(Array(lines.enumerated()), id: \.offset) { _, line in
            switch line.kind {
            case .heading:
                Text(line.text).bold()
            case .item, .detail:
                Text(line.text)
            case .problem:
                Label(line.text, systemImage: "exclamationmark.triangle")
            }
        }
    }
}
