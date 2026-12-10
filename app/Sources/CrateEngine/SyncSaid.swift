import Foundation

/// A pass in plain words (U1082): the step it is at, how it ended, and the
/// one thing to do next, with no verb, gate, job or run id, flag or instant.
/// The engine's own lines are kept, folded under the window's Details.
public enum SyncWords {
    /// What a sync does, said beside the button and as the menu item's tooltip.
    public static let explainer = "Sync downloads what is new in the account, tags and prepares it,"
        + " and adds nothing to rekordbox until you approve the landing."

    /// A plain word for each of `sync land`'s steps, `sync_land.PAIRED_STEPS`,
    /// which tests/test_app_sync_words.py holds to the engine's names.
    public static let steps: [String: String] = [
        "preflight": "checking the Mac",
        "sync": "reading the account",
        "intake": "listing the playlists",
        "missing": "finding what is new",
        "download": "downloading",
        "tag": "tagging",
        "guess": "suggesting tags",
        "analyze": "analysing",
        "restamp": "writing the analysis",
        "name": "naming the files",
        "rehearse": "rehearsing on a copy",
        "land": "preparing the landing",
        "pair": "reading the playlist pairs",
    ]

    /// `step 3 of 12, downloading`, or `step 3 of 12` for a step the app
    /// does not know, never the engine's name for it.
    public static func step(_ step: ProgressStep) -> String {
        let at = "step \(step.index) of \(step.of)"
        return steps[step.name].map { "\(at), \($0)" } ?? at
    }

    /// The job's counts when the job is the current step's and says its total.
    static func counts(_ progress: SyncProgress) -> String? {
        guard let step = progress.step, let job = progress.job, job.step == step.name,
              let total = job.total else { return nil }
        return "\(job.settled ?? 0) of \(total)"
    }

    /// The Sync item while the app's pass runs.
    public static func title(_ progress: SyncProgress) -> String {
        guard let step = progress.step else { return "Sync: starting" }
        let tail = counts(progress).map { ", \($0)" } ?? ""
        return MenuSummary.clip("Sync: \(self.step(step))\(tail)")
    }

    /// The verdict while the app's pass runs.
    public static func working(_ progress: SyncProgress) -> String {
        guard let step = progress.step else { return "Working: syncing" }
        return MenuSummary.clip("Working: syncing, step \(step.index) of \(step.of)")
    }

    /// The window's progress lines, in the same words as the menu.
    public static func lines(_ progress: SyncProgress) -> [MenuLine] {
        var made = [MenuLine(.heading, progress.step.map { "Syncing, \(step($0))" } ?? "Sync is starting")]
        if let done = counts(progress) { made.append(MenuLine(.item, "\(done) done")) }
        if progress.skipped > 0 {
            made.append(MenuLine(.problem, "\(progress.skipped) line(s) of crate's progress could not be read"))
        }
        if let last = progress.last { made.append(MenuLine(.detail, "Last event: \(last.text)")) }
        return made
    }

    // MARK: refusals

    /// A refusal a person settles at the Mac: why, in a few words for the
    /// last sync line, as a sentence, and the one step.
    public struct Refusal: Equatable, Sendable {
        public let short: String
        public let sentence: String
        public let step: String
    }

    static let rekordbox = Refusal(
        short: "rekordbox is open", sentence: "The sync stopped because rekordbox is open.",
        step: "Quit rekordbox, then sync again.")
    static let backup = Refusal(
        short: "a backup is too old", sentence: "The sync stopped because a backup is five days old or more.",
        step: "Use Back up now in the window's Library section, then sync again.")
    static let drive = Refusal(
        short: "the library drive is away", sentence: "The sync stopped because the library drive is not connected.",
        step: "Connect the library drive, then sync again.")
    static let otherDrive = Refusal(
        short: "the library drive is away",
        sentence: "The sync stopped because the drive at the library's place is not the library's.",
        step: "Connect the library drive, then sync again.")
    static let staging = Refusal(
        short: "another pass is staging", sentence: "The sync stopped because another pass is preparing downloads.",
        step: "Wait for it to finish, then sync again.")

    /// The words keyed on the cause's reason, held to the engine's own
    /// reasons by tests/test_app_sync_words.py.
    public static let refusals: [String: Refusal] = [
        "rekordbox-running": rekordbox,
        "backup-acknowledgment-backup-too-old": backup,
        "library-volume-unmounted": drive,
        "library-volume-not-mounted": drive,
        "library-volume-mismatch": otherDrive,
        "staging-held": staging,
    ]

    /// The cause's reason, or the first reason in its chain the app has
    /// words for, since a step's refusal can arrive wrapped.
    static func reason(_ cause: Cause) -> String {
        var chain = [cause]
        while let inner = chain.last?.inner, chain.count < 16 { chain.append(inner) }
        return chain.first { refusals[$0.reason] != nil }?.reason ?? cause.reason
    }

    /// A message shown outside Details only when every word of it is plain.
    static func plain(_ message: String) -> Bool {
        let words = message.split(separator: " ").map(String.init)
        return !words.isEmpty && !words.contains(where: MenuSummary.looksInternal)
            && !message.contains("crate ")
            && message.rangeOfCharacter(from: CharacterSet(charactersIn: "()'\"`[]{}=")) == nil
    }
}

/// An ending said in plain words: a sentence and the one step, if any.
public struct SyncSaid: Equatable, Sendable {
    public let sentence: String
    public let step: String?
}

/// When the app's last pass ended, for the menu's relative time.
public struct LastSync: Equatable, Sendable {
    public let ending: SyncEnding
    public let at: Date

    public init(_ ending: SyncEnding, at: Date) {
        self.ending = ending
        self.at = at
    }
}

extension SyncEnding {
    /// Whether this ending waits on a person with nothing else in the menu
    /// to answer it: refused, failed, or several earlier passes left open.
    public var stopped: Bool {
        switch self {
        case .refused, .failed, .openPasses: return true
        default: return false
        }
    }

    /// The ending in a plain sentence and its one step.
    public var said: SyncSaid {
        switch self {
        case .atGate(_, _, _, _, let pairs):
            let more = pairs?.sentence.map { " " + $0 } ?? ""
            return SyncSaid(
                sentence: "The sync is ready to land and waits for your approval." + more,
                step: "Open the Landing approval to read the plan and approve it.")
        case .atAcknowledgment:
            return SyncSaid(
                sentence: "The sync stopped to check the backups.",
                step: "Choose Confirm the backups are recent, and the sync continues.")
        case .nothingToLand(_, let warnings, let pairs):
            // THE PAIRS WAITING ARE SAID FIRST (U1089): their approval is the one thing to do.
            if let waiting = pairs?.sentence {
                let reported = warnings.isEmpty
                    ? "" : " The pass reported \(MenuSummary.count(warnings.count, "warning")); Details has each."
                return SyncSaid(sentence: "Nothing new landed. " + waiting + reported, step: pairs?.step)
            }
            guard !warnings.isEmpty else { return SyncSaid(sentence: "The sync found nothing new.", step: nil) }
            return SyncSaid(
                sentence: "Nothing landed, and the pass reported \(MenuSummary.count(warnings.count, "warning")).",
                step: "Read each one under Details.")
        case .openPasses:
            return SyncSaid(
                sentence: "The sync stopped because several earlier passes are still open.",
                step: "Details names them; one is continued from a terminal.")
        case .waiting:
            return SyncSaid(
                sentence: "The sync stopped at a step that waits for you.",
                step: "Details says what it needs.")
        case .refused(let message, _, _, _, let reason):
            if let known = SyncWords.refusals[reason] { return SyncSaid(sentence: known.sentence, step: known.step) }
            guard SyncWords.plain(message) else {
                return SyncSaid(sentence: "The sync stopped.", step: "Details says why.")
            }
            var said = message
            while let last = said.last, ".;:,".contains(last) { said.removeLast() }
            return SyncSaid(sentence: "The sync stopped: \(said).", step: nil)
        case .failed:
            return SyncSaid(sentence: "The sync could not finish.", step: "Details says why.")
        case .settled(let settled):
            // THE PAIRS STILL WAITING ARE SAID AFTER IT, and dropped once none waits (U1106).
            let more = settled.pairs?.sentence.map { " " + $0 } ?? ""
            return SyncSaid(sentence: settled.sentence + more, step: settled.pairs?.step)
        }
    }

    /// The window's lines: the plain sentence and its step first, then every
    /// line the engine's ending carries, exit status, ids and steps, under Details.
    public var windowLines: [MenuLine] {
        let said = self.said
        var made = [MenuLine(stopped ? .problem : .heading, said.sentence)]
        if let step = said.step { made.append(MenuLine(.item, step)) }
        if case .refused(_, _, let status, _, let reason) = self {
            made.append(MenuLine(.detail, "Exit status \(status), reason \(reason)"))
        }
        return made + lines.map(\.folded)
    }

    /// How the pass ended, for `Last sync: ...`.
    public var lastWords: String {
        switch self {
        case .nothingToLand(_, let warnings, let pairs):
            if pairs?.waitsForYou == true { return "nothing new, playlist pairs waiting" }
            if pairs?.stuck != nil { return "nothing new, playlist pairs stuck" }
            return warnings.isEmpty ? "nothing new" : "nothing landed, \(MenuSummary.count(warnings.count, "warning"))"
        case .atGate, .atAcknowledgment, .waiting:
            return "waiting for your approval"
        case .openPasses:
            return "stopped, earlier passes are open"
        case .refused(_, _, _, _, let reason):
            return SyncWords.refusals[reason].map { "stopped, \($0.short)" } ?? "stopped"
        case .failed:
            return "failed"
        case .settled(let settled):
            return settled.lastWords
        }
    }
}

extension LastSync {
    /// The menu's line under the Sync item, opening the window at Sync.
    public func action(now: Date) -> MenuAction {
        let ago = MenuSummary.ago(max(0, Int(now.timeIntervalSince(at))))
        return MenuAction(MenuSummary.clip("Last sync: \(ending.lastWords), \(ago)"), .window(.sync))
    }
}

// MARK: notifications

/// One notification about a sync, an approval or the night pass (U1082).
public struct SyncNotice: Equatable, Sendable {
    public let identifier: String
    public let title: String
    public let body: String

    /// The identifier of the notice for a pass the app started.
    public static let passIdentifier = "cratekit.sync.pass"
    /// The identifier of the night pass's notice.
    public static let nightIdentifier = "cratekit.sync.night"

    public static func approvalIdentifier(_ runId: String) -> String { "cratekit.approval.\(runId)" }
}

/// What one reading asks of the app's notifications.
public enum SyncWatchStep: Equatable, Sendable {
    case notify(SyncNotice)
    case clear(String)
}

/// The app's own pass as one reading sees it.
public struct SyncSeen: Equatable, Sendable {
    public let running: Bool
    /// How many of the app's passes have ended, so two endings alike are two.
    public let ended: Int
    public let ending: SyncEnding?
    /// How many tracks the ended pass left behind, refused for good or
    /// waiting on a question (U1088), read off its summary.
    public let leftovers: Int

    public init(running: Bool, ended: Int, ending: SyncEnding?, leftovers: Int = 0) {
        self.running = running
        self.ended = ended
        self.ending = ending
        self.leftovers = leftovers
    }

    public static let idle = SyncSeen(running: false, ended: 0, ending: nil)
}

/// Watches successive good readings and the app's pass for what is new
/// (U1082), as `SwipeWatch` does for stuck answers: a pass the app started
/// ending, an approval that was not in the last reading, and a night pass
/// newly stopped or refused. Each is notified once and cleared once it no
/// longer holds. The first reading of each source posts nothing, since the
/// badge already says it; a source that could not be read posts and clears
/// nothing. It decides only what is said; nothing here writes.
public struct SyncWatch: Equatable, Sendable {
    /// The gates last read, nil before the first readable list.
    public private(set) var gates: Set<String>?
    /// The approvals notified and not yet cleared.
    public private(set) var notified: Set<String> = []
    /// The night pass's stop last read, nil when it did not stop; the outer
    /// nil before the first readable night.
    public private(set) var night: String??
    /// The passes ended when last read, nil before the first reading.
    public private(set) var ended: Int?
    /// Whether the pass's notice is up, and the gate it waits on, if one.
    public private(set) var passNotice = false
    public private(set) var passGate: String?

    public init() {}

    /// The steps `glance`, a reading that succeeded, asks for. `opened` are
    /// the runs the app itself brought to their gate and opened, which are
    /// never news.
    public mutating func read(_ glance: Glance, sync: SyncSeen, opened: Set<String> = []) -> [SyncWatchStep] {
        var steps: [SyncWatchStep] = []
        // The gates the pass's own ending brought: its landing's run, or for
        // a stop at another step's gate, whose run it does not name, every
        // gate new in that reading. Its notice says them.
        var passOwns: ((WaitingGate) -> Bool) = { _ in false }

        if sync.running, passNotice {
            passNotice = false
            passGate = nil
            steps.append(.clear(SyncNotice.passIdentifier))
        }
        if let seen = ended, !sync.running, sync.ended > seen, let ending = sync.ending {
            passNotice = true
            // A pass that stopped nowhere else waits on its pairs' run (U1089).
            let pairsRun = ending.pairs?.waitsForYou == true ? ending.pairs?.run : nil
            if case .atGate(_, let run, _, _, _) = ending { passGate = run } else { passGate = pairsRun }
            if let run = passGate {
                // The pairs' approval the pass brought is said by its notice too.
                passOwns = { $0.runId == run || $0.runId == pairsRun }
                if let pairsRun, pairsRun != run, notified.remove(pairsRun) != nil {
                    steps.append(.clear(SyncNotice.approvalIdentifier(pairsRun)))
                }
                // An approval notice already up for the landing gives way to the pass's.
                if notified.remove(run) != nil { steps.append(.clear(SyncNotice.approvalIdentifier(run))) }
            } else if case .waiting = ending {
                passOwns = { _ in true }
            }
            steps.append(.notify(Self.notice(ending, leftovers: sync.leftovers)))
        }
        ended = sync.ended

        if case .value(let items) = glance.gates {
            var current: [String: WaitingGate] = [:]
            for item in items {
                if case .gate(let one) = item { current[one.runId] = one }
            }
            for run in notified.sorted() where current[run] == nil {
                notified.remove(run)
                steps.append(.clear(SyncNotice.approvalIdentifier(run)))
            }
            if let gate = passGate, passNotice, current[gate] == nil {
                passNotice = false
                passGate = nil
                steps.append(.clear(SyncNotice.passIdentifier))
            }
            if let before = gates {
                // An approval the pass's own ending brought is said by its notice.
                let new = current.values.filter { gate in
                    !before.contains(gate.runId) && !gate.old && !opened.contains(gate.runId)
                        && !passOwns(gate) && gate.runId != passGate
                }
                for gate in new.sorted(by: { $0.runId < $1.runId }) {
                    notified.insert(gate.runId)
                    steps.append(.notify(Self.approval(gate)))
                }
            }
            gates = Set(current.keys)
        }

        switch glance.night {
        case .unreadable?:
            break
        case .value(let pass)?:
            read(night: pass.outcome == "stopped" || pass.outcome == "refused" ? pass : nil, into: &steps)
        case nil:
            read(night: nil, into: &steps)
        }
        return steps
    }

    private mutating func read(night pass: NightPass?, into steps: inout [SyncWatchStep]) {
        let stop = pass.map { "\($0.outcome) \($0.line)" }
        defer { night = .some(stop) }
        guard case .some(let before) = night else { return }
        if let pass, stop != before {
            steps.append(.notify(Self.nightNotice(pass)))
        } else if stop == nil, before != nil {
            steps.append(.clear(SyncNotice.nightIdentifier))
        }
    }

    static func notice(_ ending: SyncEnding, leftovers: Int = 0) -> SyncNotice {
        let said = ending.said
        let title: String
        var body: String
        switch ending {
        case .nothingToLand(_, let warnings, let pairs) where pairs?.waitsForYou == true:
            // U1089. The notice names the pairs waiting at a gate.
            title = "Cratekit: sync finished, playlist pairs wait for your approval"
            body = [pairs?.sentence, warnings.isEmpty ? nil : "Nothing new landed; Details has the warnings."]
                .compactMap { $0 }.joined(separator: " ")
        case .nothingToLand(_, _, let pairs) where pairs?.stuck != nil:
            // U1107. A pair run no approval window opens is said with its command, never as an approval.
            title = "Cratekit: sync finished, playlist pairs are stuck"
            body = said.sentence
        case .nothingToLand(_, let warnings, _):
            title = warnings.isEmpty ? "Cratekit: sync finished, nothing new" : "Cratekit: sync finished, nothing landed"
            body = warnings.isEmpty ? "There was nothing new in the account." : said.sentence
        case .atGate(_, _, _, _, let pairs):
            title = "Cratekit: the sync is waiting for your approval"
            body = [said.step ?? said.sentence, pairs?.sentence].compactMap { $0 }.joined(separator: " ")
        case .atAcknowledgment, .waiting:
            title = "Cratekit: the sync is waiting for your approval"
            body = said.step ?? said.sentence
        case .refused, .failed, .openPasses:
            title = "Cratekit: the sync stopped"
            body = [said.sentence, said.step].compactMap { $0 }.joined(separator: " ")
        case .settled:
            // Never a pass's own ending; read once its landing is answered (U1106).
            title = "Cratekit: sync finished"
            body = said.sentence
        }
        if let left = leftSaid(leftovers) { body += " " + left }
        return SyncNotice(identifier: SyncNotice.passIdentifier, title: title, body: body)
    }

    /// The sentence a notice adds for the tracks a pass left behind (U1088),
    /// nil when it left none.
    static func leftSaid(_ count: Int) -> String? {
        guard count > 0 else { return nil }
        let tracks = count == 1 ? "1 track was" : "\(count) tracks were"
        return "\(tracks) left behind, refused for good or waiting on a question."
    }

    static func approval(_ gate: WaitingGate) -> SyncNotice {
        SyncNotice(
            identifier: SyncNotice.approvalIdentifier(gate.runId),
            title: "Cratekit: \(MenuSummary.gateName(gate)) is waiting",
            body: "Open it from the Cratekit menu to read it and answer.")
    }

    static func nightNotice(_ pass: NightPass) -> SyncNotice {
        let cause = MenuSummary.plainNight(pass.line)
        let body = cause.map { String($0.prefix(1)).uppercased() + $0.dropFirst() + "." }
            ?? "The Cratekit window says why."
        return SyncNotice(identifier: SyncNotice.nightIdentifier, title: "Cratekit: the night pass stopped", body: body)
    }
}
