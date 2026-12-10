import Foundation

/// How the landing a pass stopped at was answered (U1106): applied, dismissed,
/// or answered somewhere the app did not see, so the menu and the window stop
/// saying it waits once it no longer does.
public struct SyncSettled: Equatable, Sendable {
    public enum How: Equatable, Sendable {
        /// The app's own Approve applied it.
        case landed
        /// The app's own Dismiss answered it; nothing was written.
        case dismissed
        /// A good status reading no longer lists its gate: a terminal, the
        /// session, or an answer of the app's whose result could not be read.
        case elsewhere
        /// The app's answer was recorded, then refused as it was carried out,
        /// so the gate no longer waits and nothing landed (U1106 round one).
        case refused
    }

    public let how: How
    public let gate: String
    public let run: String
    /// How many tracks landed, `data.totals.landed`, nil when not said.
    public let landed: Int?
    /// The answer's envelope as lines, exit status first; empty when it was
    /// answered elsewhere.
    public let envelope: [MenuLine]
    /// The pass's pair step, kept while its gate still waits.
    public let pairs: SyncPairs?
    /// When the app read it settled.
    public let at: Date

    public init(
        how: How, gate: String, run: String, landed: Int? = nil, envelope: [MenuLine] = [],
        pairs: SyncPairs? = nil, at: Date
    ) {
        self.how = how
        self.gate = gate
        self.run = run
        self.landed = landed
        self.envelope = envelope
        self.pairs = pairs
        self.at = at
    }

    func with(pairs: SyncPairs?) -> SyncSettled {
        SyncSettled(how: how, gate: gate, run: run, landed: landed, envelope: envelope, pairs: pairs, at: at)
    }

    /// The landing in a plain sentence.
    var sentence: String {
        switch how {
        case .landed:
            guard let landed else { return "The landing was approved and applied." }
            return "The landing was approved and applied: \(MenuSummary.count(landed, "track")) landed."
        case .dismissed:
            return "The landing was dismissed, so nothing was written to the rekordbox library."
        case .elsewhere:
            return "The landing no longer waits for your approval; it was answered elsewhere."
        case .refused:
            return "The landing was answered in the app but not carried out, so nothing landed; Details says why."
        }
    }

    /// How it ended, for `Last sync: ...`.
    var lastWords: String {
        switch how {
        case .landed: return landed.map { "landed \(MenuSummary.count($0, "track"))" } ?? "landed"
        case .dismissed: return "landing dismissed, nothing written"
        case .elsewhere: return "landing answered"
        case .refused: return "landing refused, nothing landed"
        }
    }

    /// Details: the run, when it was read, and every line its answer printed.
    var lines: [MenuLine] {
        let heading: String
        switch how {
        case .landed: heading = "Sync landed after the app's approval"
        case .dismissed: heading = "Sync's landing dismissed in the app"
        case .elsewhere: heading = "Sync's landing gate no longer waits"
        case .refused: heading = "Sync's landing answered in the app and refused"
        }
        return [
            MenuLine(.heading, heading),
            MenuLine(.item, "run \(run) answered at \(gate), read \(ISO8601DateFormatter().string(from: at))"),
        ] + envelope + (pairs?.lines ?? [])
    }
}

/// What the app's own answer to a pass's landing came to (U1106): the
/// ending to show, and the refusal to name under it when the engine refused.
public struct SyncAnswered: Equatable, Sendable {
    public let ending: SyncEnding
    /// Empty unless the answer was refused or could not be read.
    public let refusal: [MenuLine]
}

extension SyncEnding {
    /// How the landing was answered, nil while the ending is any other.
    public var settled: SyncSettled? {
        if case .settled(let settled) = self { return settled }
        return nil
    }

    /// The landing gate this ending waits at, or was read answered at
    /// elsewhere, as `(run, gate)`.
    var landingRun: (run: String, gate: String)? {
        switch self {
        case .atGate(let gate, let run, _, _, _): return (run, gate)
        case .settled(let settled) where settled.how == .elsewhere: return (settled.run, settled.gate)
        default: return nil
        }
    }

    /// The ending after the app answered `option` to `gate` of `run` and the
    /// verb ended with `result`; nil when the answer is not to this ending's
    /// landing or leaves it as it was with nothing to say (the offer moved,
    /// or the run asks its next approval, which the window shows).
    public func answered(run: String, gate: String, option: String, result: VerbResult, at: Date) -> SyncAnswered? {
        guard let landing = landingRun, landing.run == run, landing.gate == gate else { return nil }
        let action = option == PlainWords.dismissOption ? "dismissed" : "applied"
        guard case .envelope(let envelope, let status, _) = result else {
            let problem = unread(result, "run decide") ?? "crate run decide printed no envelope"
            return SyncAnswered(ending: self, refusal: [
                MenuLine(.problem, "The landing's answer could not be read, so whether it was \(action) is not known; Details says why."),
                MenuLine(.detail, problem),
            ])
        }
        if let cause = envelope.cause {
            if movedReasons.contains(cause.reason) { return nil }
            if cause.reason == nextGateReason, cause.detail["run_id"]?.stringValue == run,
                let next = cause.detail["gate"]?.stringValue, next != gate { return nil }
        }
        guard envelope.cause == nil, envelope.outcome.succeeded, status == 0 else {
            return SyncAnswered(ending: self, refusal: [
                MenuLine(.problem, "The landing was not \(action); Details says why."),
            ] + envelopeLines(envelope, status: status).map(\.folded))
        }
        let how: SyncSettled.How
        switch option {
        case PlainWords.approveOption: how = .landed
        case PlainWords.dismissOption: how = .dismissed
        default: return nil
        }
        let landed = how == .landed ? envelope.data["totals"]?["landed"]?.numberValue.map { Int($0) } : nil
        let settled = SyncSettled(
            how: how, gate: gate, run: run, landed: landed,
            envelope: envelopeLines(envelope, status: status), pairs: pairs, at: at)
        return SyncAnswered(ending: .settled(settled), refusal: [])
    }

    /// The ending a good status reading leaves, nil when it changes nothing.
    /// A landing gate the reading no longer lists is read as answered
    /// elsewhere, or as refused when the app's own answer to it was
    /// (`refused`, its lines); a pair step whose run it no longer lists drops
    /// its sentence and keeps what it holds. A run the app is answering now
    /// (`answering`), or whose record could not be read, is not read as
    /// answered, and an unreadable list changes nothing.
    public func reread(
        _ glance: Glance, at: Date, answering: Set<String> = [], refused: [String: [MenuLine]] = [:]
    ) -> SyncEnding? {
        guard case .value(let items) = glance.gates else { return nil }
        var listed = answering
        for item in items {
            switch item {
            case .gate(let one): listed.insert(one.runId)
            case .unreadable(let run, _): listed.insert(run)
            }
        }
        let pairs = self.pairs
        let kept = pairs.map { $0.waitsForYou && !listed.contains($0.run ?? "") ? $0.answered : $0 }
        switch self {
        case .atGate(let gate, let run, let rehearsal, let steps, _):
            if !listed.contains(run) {
                let lines = refused[run]
                return .settled(SyncSettled(
                    how: lines == nil ? .elsewhere : .refused, gate: gate, run: run,
                    envelope: (lines ?? []).filter { $0.kind == .detail }, pairs: kept, at: at))
            }
            return kept == pairs ? nil : .atGate(gate: gate, run: run, rehearsal: rehearsal, steps: steps, pairs: kept)
        case .nothingToLand(let step, let warnings, _):
            return kept == pairs ? nil : .nothingToLand(step: step, warnings: warnings, pairs: kept)
        case .settled(let settled):
            return kept == pairs ? nil : .settled(settled.with(pairs: kept))
        default:
            return nil
        }
    }
}

extension SyncPairs {
    /// The pair step once its gate no longer waits: what it holds for your
    /// choice kept, its run, gate and message dropped (U1106).
    var answered: SyncPairs {
        SyncPairs(state: "answered", waiting: nil, run: nil, gate: nil, held: held)
    }
}

/// The app's sync ending as the menu and the window show it (U1106): the
/// pass's ending, replaced as its landing is answered in the app or read
/// answered elsewhere, the refusal of the app's own answer named under it,
/// and `Last sync`'s time. It decides only what is said; nothing here writes.
public struct SyncShown: Equatable, Sendable {
    public private(set) var ending: SyncEnding?
    public private(set) var last: LastSync?
    /// The refusal of the app's answer to the landing that still waits.
    public private(set) var refusal: [MenuLine] = []
    /// The runs the app is answering now.
    public private(set) var answering: Set<String> = []
    /// The runs whose answer from the app was refused, with the refusal.
    private var refused: [String: [MenuLine]] = [:]

    public init() {}

    /// A pass starts: nothing ended yet.
    public mutating func started() {
        self = SyncShown()
    }

    /// The pass ended at `ending`.
    public mutating func ended(_ ending: SyncEnding, at: Date) {
        self = SyncShown()
        self.ending = ending
        last = LastSync(ending, at: at)
    }

    /// The approval window sent an answer to `run`.
    public mutating func began(run: String) {
        answering.insert(run)
        refused[run] = nil
        refusal = []
    }

    /// The answer the approval window sent ended.
    public mutating func answered(_ answer: GateAnswer, at: Date) {
        answering.remove(answer.run)
        guard let ending,
            let read = ending.answered(
                run: answer.run, gate: answer.gate, option: answer.option, result: answer.result, at: at)
        else { return }
        refusal = read.refusal
        if !read.refusal.isEmpty { refused[answer.run] = read.refusal }
        if read.ending != ending { show(read.ending, at: at) }
    }

    /// A good status reading.
    public mutating func read(_ glance: Glance, at: Date) {
        guard let ending, let next = ending.reread(glance, at: at, answering: answering, refused: refused)
        else { return }
        if next.settled != nil { refusal = [] }
        show(next, at: at)
    }

    /// `Last sync` is dated when the landing is first read settled, and by
    /// the app's own answer, which says when it landed.
    private mutating func show(_ next: SyncEnding, at: Date) {
        let dated = next.settled != nil && (ending?.settled == nil || ending?.settled?.how == .elsewhere)
        ending = next
        last = LastSync(next, at: dated ? at : last?.at ?? at)
    }

    /// The window's lines: the ending's sentence and step, the refusal, then Details.
    public var windowLines: [MenuLine] {
        guard let lines = ending?.windowLines else { return [] }
        let head = lines.prefix { $0.kind != .detail }
        return Array(head) + refusal + Array(lines.dropFirst(head.count))
    }
}
