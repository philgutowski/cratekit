import Foundation

/// The landing's verdict on its rehearsal, as `land_native` names it (U964),
/// `skipped` when the plan only adds and the rule required none (U1092).
/// A word this app does not know is kept, and allows no apply.
public enum RehearsalVerdict: Equatable, Sendable {
    case equal
    case differsInPaths
    case differsInWrites
    case noRehearsal
    case skipped
    case unrecognised(String)

    public init(word: String) {
        switch word {
        case "equal": self = .equal
        case "differs-in-paths": self = .differsInPaths
        case "differs-in-writes": self = .differsInWrites
        case "none": self = .noRehearsal
        case "skipped": self = .skipped
        default: self = .unrecognised(word)
        }
    }

    /// The verdict in words, as the gate view puts it first.
    public var words: String {
        switch self {
        case .equal: return "The rehearsal is equal to this plan"
        case .differsInPaths: return "The rehearsal differs from this plan only in paths"
        case .differsInWrites: return "The rehearsal differs from this plan in what is written"
        case .noRehearsal: return "No rehearsal of this plan was kept"
        case .skipped: return "This plan only adds, so no rehearsal was required"
        case .unrecognised(let word): return "The rehearsal's verdict is \(word), which this app does not know"
        }
    }

    /// `land_native.APP_MAY_APPLY`: the verdicts the engine lets the app apply over.
    public var appMayApply: Bool { self == .equal || self == .differsInPaths || self == .skipped }

    /// The verdicts the rekordbox pair gate is approved over (U1186):
    /// `rehearsal_verbs.assert_may_apply` refuses every actor unless the
    /// rehearsal is equal or none was required, and it writes no
    /// `differs-in-paths`, so that word allows nothing here.
    public var pairMayApply: Bool { self == .equal || self == .skipped }
}

/// One fact a gate showed, read generically: a scalar as a line, a list as a
/// list, an object as its members. No verb has a screen of its own here.
public enum GateFact: Equatable, Sendable {
    case line(name: String, value: String)
    case list(name: String, items: [String])
}

/// Why a waiting gate has no screen to show, and the command that shows it.
public struct MissingScreen: Equatable, Sendable {
    public let reason: String
    public let command: String
}

/// The gate a run waits at, as `crate run show RUN` carries it in
/// `data.summary.gate` (U961), read for the gate view (U968).
public struct GateScreen: Equatable, Sendable {
    public let runId: String
    public let verb: String
    public let name: String
    /// `open`, `stale` or `unknown-option`; nil when no screen is kept.
    public let kind: String?
    public let prompt: String?
    public let options: [String]
    /// Nil when this build no longer declares the gate.
    public let explicit: Bool?
    public let writesDatabase: Bool
    public let digest: String?
    public let facts: [GateFact]
    /// The cut marker in words, empty when the screen is whole.
    public let cut: [String]
    /// Why no screen can be shown, and the command that shows it again.
    public let missing: MissingScreen?
    /// The rehearsal's verdict on the landing's gate and the rekordbox pair
    /// gate (U1186), nil for any other gate.
    public let verdict: RehearsalVerdict?
    /// The differing lines the verdict carries, as the screen kept them.
    public let verdictLines: [String]
    /// The counts the swipe apply gate leads with (U1012), empty for any other gate.
    public let counts: [GateFact]
    /// The few plain lines the window opens on (U1064), nil for a gate with
    /// no mapping, which is shown by its facts.
    public let summary: GateSummary?
    /// The root `--calls` (and `--calls-per-hour`) the screen says the
    /// continued verb needs (U1089), empty when it names none.
    public var callArguments: [String] = []
    /// The backup check this screen was read with when it holds Approve (U1177):
    /// set by `GateSession` on a screen whose gate writes the database when
    /// `crate session ack --as app` neither minted nor found an acknowledgment.
    public var backupHold: AcknowledgmentOutcome? = nil

    /// The landing's own gate (`tail.LAND_GATE`), the one that carries a verdict.
    public static let landingGate = SyncEnding.landingGate
    /// The fact the landing's verdict rides in (`land_cli.rehearsal_facts`).
    public static let verdictFact = "rehearsal_verdict"
    /// The swipe apply gate (U991), whose screen leads with its counts (U1012).
    public static let swipeApplyGate = "swipe.apply.confirm"
    /// The paired playlists' two gates (U1089), `pair_model.REKORDBOX_GATE` and `ACCOUNT_GATE`.
    public static let pairRekordboxGate = "sync.pair.rekordbox"
    public static let pairAccountGate = "sync.pair.account"
    /// The gates the app never applies (U1186): each verb refuses an answer
    /// the app records, so the window offers only the no answer and says who
    /// answers it, `what` naming the approval. A Python test reads this
    /// declaration and holds it to the gates whose verbs refuse the app.
    public static let appNeverApplies: [(gate: String, what: String)] = [
        (gate: "intake.unland.confirm", what: "A false match removal"),
    ]
    /// The gates whose screen carries a rehearsal verdict the app reads (U964, U1186).
    public static let verdictGates: Set<String> = [landingGate, pairRekordboxGate]
    /// `pair_screen.CALLS_FACT`: the call ceiling the verb continued from this screen needs.
    public static let callsFact = "calls to continue"
    /// Each count the swipe apply gate leads with, the phone's five (U1010, U1024),
    /// and the lists of the gate's facts it adds up. A Python test reads this
    /// declaration and holds each count to the phone's over a real plan.
    public static let swipeCountLists: [(name: String, lists: [String])] = [
        (name: "remove", lists: ["offered", "to finish"]),
        (name: "favourite", lists: ["favourites"]),
        (name: "genres", lists: ["genres"]),
        (name: "vocals", lists: ["vocals"]),
        (name: "energy", lists: ["energy bands"]),
    ]
    /// The options that answer no: nothing is written on them.
    public static let noAnswers: Set<String> = ["abort", "stop", "skip"]

    /// Why the screen could not be read off `run show`'s envelope.
    public enum ReadError: Error, Equatable, CustomStringConvertible {
        case noGate(runId: String)
        case malformed(String)

        public var description: String {
            switch self {
            case .noGate(let run): return "run \(run) waits at no gate"
            case .malformed(let why): return "run show's gate could not be read: \(why)"
            }
        }
    }

    /// The screen `run show`'s envelope carries.
    public static func read(_ envelope: Envelope) throws -> GateScreen {
        let summary = envelope.data["summary"]
        guard let runId = summary?["run_id"]?.stringValue, let verb = summary?["verb"]?.stringValue
        else { throw ReadError.malformed("the summary names no run or verb") }
        guard let gate = summary?["gate"], !gate.isNull else { throw ReadError.noGate(runId: runId) }
        guard let name = gate["name"]?.stringValue else { throw ReadError.malformed("the gate has no name") }
        guard let options = gate["options"]?.arrayValue?.compactMap({ $0.stringValue }) else {
            throw ReadError.malformed("the gate has no options")
        }
        guard let writes = gate["writes_database"]?.boolValue else {
            throw ReadError.malformed("the gate does not say whether it writes the database")
        }
        var missing: MissingScreen?
        if let gone = gate["screen_missing"], !gone.isNull {
            missing = MissingScreen(
                reason: gone["reason"]?.stringValue ?? "no screen was kept",
                command: gone["command"]?.stringValue ?? "crate run show \(runId)")
        }
        let shown = gate["shown"]?.objectValue ?? [:]
        var verdict: RehearsalVerdict?
        var verdictLines: [String] = []
        if verdictGates.contains(name) {
            // A screen that lost its verdict reads as an unknown one,
            // so apply stays unavailable; never as equal.
            let word = shown[verdictFact]?["verdict"]?.stringValue
            verdict = word.map(RehearsalVerdict.init(word:)) ?? .unrecognised("not shown")
            verdictLines = shown[verdictFact]?["lines"]?.arrayValue?.map(text) ?? []
            if let more = shown[verdictFact]?["more_lines"]?.numberValue, more > 0 {
                verdictLines.append("and \(Int(more)) more line(s)")
            }
        }
        let counts = name == swipeApplyGate ? swipeCounts(shown, cut: gate["cut"]) : []
        var screen = GateScreen(
            runId: runId, verb: verb, name: name,
            kind: gate["kind"]?.stringValue, prompt: gate["prompt"]?.stringValue,
            options: options, explicit: gate["explicit"]?.boolValue,
            writesDatabase: writes, digest: gate["digest"]?.stringValue,
            facts: facts(shown, leaving: verdictGates.contains(name) ? [verdictFact] : []),
            cut: cutLines(gate["cut"]), missing: missing,
            verdict: verdict, verdictLines: verdictLines,
            counts: counts,
            // A screen that was not kept has nothing to summarise.
            summary: missing != nil ? nil : GateSummary.of(
                name: name, shown: shown, cut: gate["cut"], verdict: verdict, counts: counts))
        screen.callArguments = callArguments(shown[callsFact])
        return screen
    }

    /// `--calls N`, and `--calls-per-hour M` when named, off the screen's
    /// fact; empty when the fact is absent or holds no whole positive count.
    static func callArguments(_ fact: JSONValue?) -> [String] {
        guard let calls = fact?["calls"]?.numberValue, calls >= 1, calls == calls.rounded() else { return [] }
        var made = ["--calls", String(Int(calls))]
        if let hour = fact?["calls_per_hour"]?.numberValue, hour >= 1, hour == hour.rounded() {
            made += ["--calls-per-hour", String(Int(hour))]
        }
        return made
    }

    /// Every fact the screen carries, as lines, for the window's Details
    /// (U1064), so the summary loses nothing the engine shows.
    public var detailLines: [String] {
        var made = ["\(verb) at \(name), run \(runId)"]
        if let prompt { made.append(prompt) }
        made.append("digest: \(digest ?? "none")")
        made.append(explicit == true ? "explicit: answered only as a separate act" : "not explicit")
        made.append(writesDatabase ? "writes the rekordbox database" : "writes no database")
        if let missing {
            made += ["No screen can be shown: \(missing.reason)", "show it again: \(missing.command)"]
        }
        made += cut
        if let verdict { made.append(verdict.words) }
        made += verdictLines
        for count in counts + facts {
            switch count {
            case .line(let name, let value):
                made.append("\(name): \(value)")
            case .list(let name, let items):
                made.append("\(name):")
                made += items.map { "  \($0)" }
            }
        }
        return made
    }

    /// The swipe apply gate's counts, each the length of the lists it adds
    /// up, a cut list with what it left out. A list the screen does not hold,
    /// or a cut that does not say what it left out, is said as not shown,
    /// never as none.
    static func swipeCounts(_ shown: [String: JSONValue], cut: JSONValue?) -> [GateFact] {
        swipeCountLists.map { count in
            var total = 0
            for list in count.lists {
                guard let items = shown[list]?.arrayValue else {
                    return .line(name: count.name, value: "not shown")
                }
                total += items.count
                if let shortened = cut?["lists"]?[list], !shortened.isNull {
                    guard let left = shortened["left_out"]?.numberValue, left >= 0 else {
                        return .line(name: count.name, value: "not shown")
                    }
                    total += Int(left)
                }
            }
            return .line(name: count.name, value: String(total))
        }
    }

    /// Each fact in key order, since a decoded object keeps no order of its own.
    static func facts(_ shown: [String: JSONValue], leaving: Set<String>) -> [GateFact] {
        shown.keys.sorted().filter { !leaving.contains($0) }.map { key in
            let value = shown[key]!
            switch value {
            case .array(let items):
                return .list(name: key, items: items.map(text))
            case .object(let members):
                return .list(
                    name: key, items: members.keys.sorted().map { "\($0): \(text(members[$0]!))" })
            default:
                return .line(name: key, value: text(value))
            }
        }
    }

    /// One value as a line: a string as itself, an object as its members.
    static func text(_ value: JSONValue) -> String {
        switch value {
        case .null: return "none"
        case .bool(let flag): return flag ? "yes" : "no"
        case .number(let number):
            return number == number.rounded() && abs(number) < 1e15
                ? String(Int(number)) : String(number)
        case .string(let words): return words
        case .array(let items): return items.map(text).joined(separator: ", ")
        case .object(let members):
            return members.keys.sorted().map { "\($0): \(text(members[$0]!))" }
                .joined(separator: ", ")
        }
    }

    /// The cut marker (`gates.cut_shown`) in words.
    static func cutLines(_ cut: JSONValue?) -> [String] {
        guard let cut, !cut.isNull else { return [] }
        var made = ["The run kept this screen short; the whole plan is shown by its command"]
        if let lists = cut["lists"]?.objectValue {
            for name in lists.keys.sorted() {
                let kept = lists[name]?["kept"].map(text) ?? "some"
                let out = lists[name]?["left_out"].map(text) ?? "some"
                made.append("\(name): \(kept) shown, \(out) left out")
            }
        }
        if let dropped = cut["dropped"]?.arrayValue, !dropped.isEmpty {
            made.append("left out: " + dropped.map(text).joined(separator: ", "))
        }
        return made
    }

    /// Whether `option` answers no.
    public func isNoAnswer(_ option: String) -> Bool { Self.noAnswers.contains(option) }

    /// Why `option` cannot be answered from this screen, or nil when it can.
    /// The engine's own refusals stay the authority; this spares a doomed tap.
    public func unavailable(_ option: String) -> String? {
        if let missing {
            return "No screen of this gate can be shown (\(missing.reason)); show it again with \(missing.command)"
        }
        guard options.contains(option) else { return "\(option) is not one of this gate's options" }
        if let what = neverApplied, !isNoAnswer(option) {
            return "\(what) is answered only by a person at the terminal: \(terminalCommand(option))"
        }
        if writesDatabase, !isNoAnswer(option), let held = backupHold?.holdsApproval {
            return held
        }
        if let verdict, !isNoAnswer(option), !mayApply(verdict) {
            if name == Self.pairRekordboxGate {
                return "\(option) is unavailable: \(verdict.words.lowercasedFirst), and the app approves"
                    + " rekordbox playlist changes only over a rehearsal equal to this plan, or a plan that needs none"
            }
            return "\(option) is unavailable: \(verdict.words.lowercasedFirst), and the app"
                + " applies a landing only over a rehearsal that is equal or differs only in paths"
        }
        return nil
    }

    /// Whether the app may answer yes over `verdict` at this gate.
    func mayApply(_ verdict: RehearsalVerdict) -> Bool {
        name == Self.pairRekordboxGate ? verdict.pairMayApply : verdict.appMayApply
    }

    /// The approval's name when the app never applies this gate, else nil.
    public var neverApplied: String? {
        Self.appNeverApplies.first { $0.gate == name }?.what
    }

    /// The command a person at the terminal answers `option` with.
    public func terminalCommand(_ option: String) -> String {
        "crate run decide \(runId) \(name) \(option) --continue"
    }

    /// The buttons the window offers (U1064), the no answers first. On a
    /// summarised gate an option that cannot be answered is left out, since
    /// the summary says why; on any other it stays, shown disabled, but for
    /// a gate the app never applies, which offers its no answers alone (U1186).
    public var offeredOptions: [String] {
        var shown = summary == nil ? options : options.filter { unavailable($0) == nil }
        if neverApplied != nil { shown = shown.filter(isNoAnswer) }
        return shown.filter(isNoAnswer) + shown.filter { !isNoAnswer($0) }
    }

    /// The option Return answers: apply, only when it can be answered.
    public var defaultOption: String? {
        options.contains("apply") && unavailable("apply") == nil ? "apply" : nil
    }

    /// The one confirmation an answer asks, or nil when it asks none: every
    /// option but the no answer, and every option of an explicit gate. It
    /// says the act and what happens in plain words (U1083), named by
    /// `named`, the approval's plain name when the glance gave one; the gate,
    /// the run and the digest stay in Details, and the answer stays bound to
    /// this screen by `GateSession`, whatever the words.
    public func confirmation(_ option: String, named: String? = nil) -> GateConfirmation? {
        guard !isNoAnswer(option) || explicit == true else { return nil }
        let act = PlainWords.label(option)
        let what: String
        switch name {
        case Self.landingGate: what = "this landing"
        case Self.swipeApplyGate: what = "these swipes"
        case Self.pairRekordboxGate: what = "these rekordbox playlist changes"
        case Self.pairAccountGate: what = "these account playlist changes"
        default: what = named.map { "the \($0.lowercasedFirst)" } ?? "this approval"
        }
        // A no answer writes nothing this approval plans, never the plan's sentence;
        // a run of two approvals goes on, so it claims nothing of the others.
        if isNoAnswer(option) {
            return GateConfirmation(title: "\(act) \(what)?", message: Self.noAnswerWords, button: act)
        }
        var message = summary?.headline.first ?? "\(named ?? "This approval")."
        if writesDatabase { message += " " + PlainWords.changesLibrarySentence }
        return GateConfirmation(title: "\(act) \(what)?", message: message, button: act)
    }

    /// What a no answer says (U1083): true of a run with one approval and of
    /// one with two, where another answer of the run may still write.
    public static let noAnswerWords = "Nothing this approval plans is written. Anything you approved before it still goes ahead."

    /// A digest in short form: its algorithm and first twelve characters.
    public static func short(_ digest: String) -> String {
        let parts = digest.split(separator: ":", maxSplits: 1)
        guard parts.count == 2 else { return String(digest.prefix(12)) }
        return "\(parts[0]):\(parts[1].prefix(12))"
    }
}

/// The one confirm an answer asks (U1083): its question naming the act, what
/// happens in a sentence or two, and the button, which repeats the act.
public struct GateConfirmation: Equatable, Sendable {
    public let title: String
    public let message: String
    public let button: String
}

extension String {
    var lowercasedFirst: String { prefix(1).lowercased() + dropFirst() }
}
