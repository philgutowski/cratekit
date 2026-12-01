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
    @Published var confirming: (option: String, words: String, screen: GateScreen)?
    @Published private(set) var refusal: String?
    private var session: GateSession!

    init() {
        session = GateSession.live { [weak self] phase in
            Task { @MainActor in self?.phase = phase }
        }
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

    /// A tap on an option: refused, asked to confirm, or sent.
    func tap(_ option: String, confirmedOn: GateScreen? = nil) {
        refusal = nil
        switch session.answer(option, confirmedOn: confirmedOn) {
        case .sent:
            confirming = nil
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
                continuation = "The pass continues" + (passRun.map { " (pass \($0))" } ?? "")
                sync.start(go, status: status)
            } else {
                continuation = availability.reason ?? "Sync could not continue the pass"
            }
        }
    }
}

/// The one gate view: any gate through the same screen, the landing's
/// verdict first, and the backup acknowledgment.
struct GateView: View {
    @ObservedObject var gate: GateModel
    @ObservedObject var status: StatusModel
    @ObservedObject var sync: SyncModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 8) {
                switch gate.subject {
                case .none:
                    Text("No gate is open here. Choose one from the status menu.")
                case .some(.gate):
                    phaseView
                case .some(.acknowledgment(let passRun)):
                    acknowledgmentView(passRun)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .padding()
        }
        .frame(minWidth: 480, minHeight: 360)
        .alert("Confirm the answer", isPresented: $gate.confirmingShown) {
            Button(gate.confirming?.option ?? "Answer") {
                if let asked = gate.confirming { gate.tap(asked.option, confirmedOn: asked.screen) }
            }
            Button("Cancel", role: .cancel) { gate.confirming = nil }
        } message: {
            Text(gate.confirming?.words ?? "")
        }
    }

    @ViewBuilder private var phaseView: some View {
        switch gate.phase {
        case .idle:
            Text("Nothing shown yet")
        case .loading(let run):
            Text("Reading run \(run)...")
        case .showing(let screen, let note):
            if let note { Label(note, systemImage: "arrow.triangle.2.circlepath") }
            ScreenView(screen: screen, refusal: gate.refusal) { gate.tap($0) }
        case .answering(let screen, let option, let progress):
            Text("Answered \(option) to \(screen.name); the run continues").bold()
            MenuLinesText(lines: progress.lines)
        case .answered(let lines):
            MenuLinesText(lines: lines)
            Button("Refresh status") { Task { await status.refresh() } }
        case .failed(let message):
            Label(message, systemImage: "exclamationmark.triangle")
        }
    }

    @ViewBuilder private func acknowledgmentView(_ passRun: String?) -> some View {
        Text("The pass stopped at the backup acknowledgment").bold()
        Text("The app records it as app only while both backups are under five days old.")
        if let outcome = gate.acknowledgment {
            MenuLinesText(lines: outcome.lines)
            if let continuation = gate.continuation { Text(continuation) }
        } else {
            Button(gate.acknowledging ? "Acknowledging..." : "Acknowledge the backup") {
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

/// One gate's screen: the counts first for the swipe apply gate, the
/// verdict first for a landing, then the prompt,
/// the digest, the facts, and a button per option.
struct ScreenView: View {
    let screen: GateScreen
    let refusal: String?
    let tap: (String) -> Void

    var body: some View {
        if !screen.counts.isEmpty {
            // The swipe apply gate's counts lead (U1012), before anything else.
            Text("This apply would").font(.headline)
            ForEach(Array(screen.counts.enumerated()), id: \.offset) { _, count in
                switch count {
                case .line(let name, let value):
                    Text("\(name): \(value)").bold()
                case .list(let name, let items):
                    Text("\(name): \(items.joined(separator: ", "))").bold()
                }
            }
        }
        if let verdict = screen.verdict {
            Label(verdict.words, systemImage: verdict.appMayApply ? "checkmark.seal" : "xmark.seal")
                .font(.headline)
            ForEach(Array(screen.verdictLines.enumerated()), id: \.offset) { _, line in
                Text(line).font(.system(.caption, design: .monospaced))
            }
        }
        Text("\(screen.verb) at \(screen.name), run \(screen.runId)").bold()
        if let prompt = screen.prompt { Text(prompt) }
        Text("digest: \(screen.digest.map(GateScreen.short) ?? "none")")
        Text(screen.explicit == true ? "explicit: answered only as a separate act" : "not explicit")
        Text(screen.writesDatabase ? "writes the rekordbox database" : "writes no database")
        if let missing = screen.missing {
            Label("No screen can be shown: \(missing.reason)", systemImage: "exclamationmark.triangle")
            Text("show it again: \(missing.command)").textSelection(.enabled)
        }
        ForEach(Array(screen.cut.enumerated()), id: \.offset) { _, line in
            Label(line, systemImage: "scissors")
        }
        ForEach(Array(screen.facts.enumerated()), id: \.offset) { _, fact in
            switch fact {
            case .line(let name, let value):
                Text("\(name): \(value)")
            case .list(let name, let items):
                Text("\(name):")
                ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                    Text("  \(item)")
                }
            }
        }
        if let refusal { Label(refusal, systemImage: "hand.raised") }
        if screen.missing == nil {
            HStack {
                ForEach(screen.options, id: \.self) { option in
                    Button(option) { tap(option) }
                        .disabled(screen.unavailable(option) != nil)
                        .help(screen.unavailable(option) ?? "")
                }
            }
            ForEach(screen.options.compactMap(screen.unavailable), id: \.self) { why in
                Text(why).foregroundColor(.secondary)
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
            case .item:
                Text(line.text)
            case .problem:
                Label(line.text, systemImage: "exclamationmark.triangle")
            }
        }
    }
}
