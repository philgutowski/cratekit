import Foundation

/// Why one `crate status` call gave no glance. Each case is shown with its
/// message, never as a quiet menu.
public enum StatusFailure: Equatable, Sendable {
    /// The crate path is not usable, so nothing was run.
    case setup(CrateSetup)
    /// The process could not be started.
    case launchFailed(String)
    /// The call ran past its timeout and was stopped.
    case timedOut(after: TimeInterval, stderr: String)
    /// The call was ended by a signal the app did not send.
    case signalled(Int32, stderr: String)
    /// Standard output was not an envelope.
    case undecodable(status: Int32, reason: String, firstBytes: String, stderr: String)
    /// The verb refused, its cause's reason and message.
    case refused(reason: String, message: String)
    /// The verb printed an envelope but exited non zero.
    case exitStatus(Int32, stderr: String)
    /// The envelope's glance could not be read.
    case glance(GlanceError)

    public var message: String {
        switch self {
        case .setup(let setup):
            return setup.summary
        case .launchFailed(let reason):
            return "crate could not be started: \(reason)"
        case .timedOut(let after, let stderr):
            return "crate status did not answer within \(Int(after)) seconds" + Self.said(stderr)
        case .signalled(let signal, let stderr):
            return "crate status was ended by signal \(signal)" + Self.said(stderr)
        case .undecodable(let status, let reason, let firstBytes, let stderr):
            let start = firstBytes.isEmpty ? "nothing" : "\"\(Self.oneLine(firstBytes))\""
            return "crate status printed no envelope (\(reason)), exiting with status \(status);"
                + " it printed \(start)" + Self.said(stderr)
        case .refused(let reason, let message):
            return "crate status refused (\(reason)): \(message)"
        case .exitStatus(let status, let stderr):
            return "crate status exited with status \(status)" + Self.said(stderr)
        case .glance(let error):
            return error.message
        }
    }

    /// At most a line's worth of `text`, its whitespace runs folded, kept
    /// from its start.
    static func oneLine(_ text: String, limit: Int = 200) -> String {
        let folded = text.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        return folded.count > limit ? String(folded.prefix(limit)) + "..." : folded
    }

    /// What crate said on standard error, as a labelled clause, kept from its end,
    /// since a traceback's last line names the error and its first does not.
    static func said(_ stderr: String, limit: Int = 200) -> String {
        let folded = stderr.split(whereSeparator: { $0.isWhitespace }).joined(separator: " ")
        if folded.isEmpty { return "" }
        let kept = folded.count > limit ? "..." + String(folded.suffix(limit)) : folded
        return "; on standard error: " + kept
    }
}

/// What one status call came to: a glance, or why there is none.
public enum StatusOutcome: Equatable, Sendable {
    case reading(Glance)
    case failure(StatusFailure)

    /// Read the result of running `crate status`.
    public init(_ result: VerbResult) {
        switch result {
        case .setup(let setup):
            self = .failure(.setup(setup))
        case .launchFailed(let reason):
            self = .failure(.launchFailed(reason))
        case .timedOut(let after, let stderr):
            self = .failure(.timedOut(after: after, stderr: stderr))
        case .signalled(let signal, let stderr):
            self = .failure(.signalled(signal, stderr: stderr))
        case .undecodable(let status, let firstBytes, let reason, let stderr):
            self = .failure(
                .undecodable(status: status, reason: reason, firstBytes: firstBytes, stderr: stderr))
        case .envelope(let envelope, let status, let stderr):
            if let cause = envelope.cause {
                self = .failure(.refused(reason: cause.reason, message: cause.message))
            } else if status != 0 {
                self = .failure(.exitStatus(status, stderr: stderr))
            } else {
                do {
                    self = .reading(try Glance.from(envelope: envelope))
                } catch let error as GlanceError {
                    self = .failure(.glance(error))
                } catch {
                    self = .failure(.glance(.wrongType(path: "glance", expected: "\(error)")))
                }
            }
        }
    }
}

/// A glance and the moment the call that read it finished.
public struct GoodReading: Equatable, Sendable {
    public let glance: Glance
    public let at: Date

    public init(glance: Glance, at: Date) {
        self.glance = glance
        self.at = at
    }
}

/// What the app knows: the last call's glance if it succeeded, or its
/// failure, and the last good reading either way, kept with its time.
public struct StatusState: Equatable, Sendable {
    /// The last call's reading, nil unless the last call succeeded.
    public private(set) var current: GoodReading?
    /// The latest reading any call gave, which outlives a failed call.
    public private(set) var lastGood: GoodReading?
    /// The last call's failure, nil unless the last call failed.
    public private(set) var failure: StatusFailure?
    /// When the failed call finished.
    public private(set) var failedAt: Date?

    /// Nothing read yet.
    public static let initial = StatusState()

    /// This state after a call that finished at `at` with `outcome`.
    public func recording(_ outcome: StatusOutcome, at: Date) -> StatusState {
        var next = self
        switch outcome {
        case .reading(let glance):
            let reading = GoodReading(glance: glance, at: at)
            next.current = reading
            next.lastGood = reading
            next.failure = nil
            next.failedAt = nil
        case .failure(let failure):
            // Never the last reading as current: it is kept only as lastGood.
            next.current = nil
            next.failure = failure
            next.failedAt = at
        }
        return next
    }
}

/// The menu bar icon: one state per `attention` word, each its own shape so
/// it reads without colour, and one for the time before the first call ends.
public enum StatusIcon: Equatable, Sendable, CaseIterable {
    case reading
    case ok
    case gate
    case running
    case backupDue
    case swipesWaiting
    case fail

    /// The icon for `attention`; a word this app does not know reads `fail`.
    public init(_ attention: Attention) {
        switch attention {
        case .ok: self = .ok
        case .gate: self = .gate
        case .running: self = .running
        case .backupDue: self = .backupDue
        case .swipesWaiting: self = .swipesWaiting
        case .fail, .unknown: self = .fail
        }
    }

    /// The icon for what the app knows: a failed call reads `fail`, never
    /// the last reading's word.
    public init(_ state: StatusState) {
        if let current = state.current {
            self = StatusIcon(current.glance.attention)
        } else if state.failure != nil {
            self = .fail
        } else {
            self = .reading
        }
    }

    /// The SF Symbol drawn in the menu bar, a distinct shape per state.
    public var symbolName: String {
        switch self {
        case .reading: return "ellipsis.circle"
        case .ok: return "checkmark.circle"
        case .gate: return "hand.raised"
        case .running: return "arrow.triangle.2.circlepath"
        case .backupDue: return "externaldrive.badge.exclamationmark"
        case .swipesWaiting: return "iphone"
        case .fail: return "xmark.octagon"
        }
    }

    /// What the icon says to a screen reader and in its tooltip.
    public var label: String {
        switch self {
        case .reading: return "Cratekit: reading status"
        case .ok: return "Cratekit: ok"
        case .gate: return "Cratekit: a gate is waiting"
        case .running: return "Cratekit: a job is running"
        case .backupDue: return "Cratekit: a backup is due"
        case .swipesWaiting: return "Cratekit: a phone's answers are waiting"
        case .fail: return "Cratekit: something failed or could not be read"
        }
    }
}

/// One line of the status menu.
public struct MenuLine: Equatable, Sendable {
    public enum Kind: Equatable, Sendable {
        /// A line that names a section or the state of the whole.
        case heading
        /// A fact the glance says.
        case item
        /// A source or a call that could not be read, with its message.
        case problem
    }

    public let kind: Kind
    public let text: String
    /// Folded under the window's closed Details disclosure (U1082): what the
    /// engine said, ids and commands included, kept but not read first.
    public let inDetails: Bool

    public init(_ kind: Kind, _ text: String, inDetails: Bool = false) {
        self.kind = kind
        self.text = text
        self.inDetails = inDetails
    }

    /// This line, folded under Details.
    public var folded: MenuLine { MenuLine(kind, text, inDetails: true) }
}

/// The status menu as lines: a projection of the glance that adds nothing
/// the verb did not say, so the tests read the menu without a screen.
public enum StatusMenu {
    /// The menu for what the app knows. A failed call leads with its failure
    /// and shows the last good reading under its time, never as current.
    public static func lines(for state: StatusState, timeZone: TimeZone = .current) -> [MenuLine] {
        if let current = state.current {
            return lines(for: current, timeZone: timeZone)
        }
        guard let failure = state.failure else {
            return [MenuLine(.heading, "Reading crate status")]
        }
        var made = [MenuLine(.problem, "Status could not be read: \(failure.message)")]
        if let failedAt = state.failedAt {
            made.append(MenuLine(.item, "Failed at \(stamp(failedAt, timeZone))"))
        }
        guard let last = state.lastGood else {
            made.append(MenuLine(.item, "No good reading yet"))
            return made
        }
        made.append(MenuLine(.heading, "Last good reading, at \(stamp(last.at, timeZone)):"))
        return made + readingLines(for: last)
    }

    /// The menu for the current reading: the reading, then when it was read,
    /// so a reading an open menu or a sleeping Mac kept is seen as old.
    public static func lines(for reading: GoodReading, timeZone: TimeZone = .current) -> [MenuLine] {
        readingLines(for: reading) + [MenuLine(.item, "Read at \(stamp(reading.at, timeZone))")]
    }

    /// The lines of one reading, its ages measured at the reading's time.
    public static func readingLines(for reading: GoodReading) -> [MenuLine] {
        let glance = reading.glance
        var made: [MenuLine] = [attentionLine(glance.attention)]
        made.append(contentsOf: backupLines(glance.backup))
        made.append(rekordboxLine(glance.rekordbox))
        made.append(contentsOf: jobLines(glance.jobsRunning))
        made.append(contentsOf: gateLines(glance.gates, at: reading.at))
        made.append(nightLine(glance.night))
        made.append(contentsOf: swipeLines(glance.swipe))
        for (key, message) in glance.otherUnreadable.sorted(by: { $0.key < $1.key }) {
            made.append(MenuLine(.problem, "\(key) could not be read: \(message)"))
        }
        return made
    }

    static func attentionLine(_ attention: Attention) -> MenuLine {
        switch attention {
        case .ok:
            return MenuLine(
                .heading, "ok: every source answered, no gate, no job running, both backups under five days, no phone answers held for rekordbox or a backup")
        case .gate:
            return MenuLine(.heading, "gate: a run is waiting for an answer")
        case .running:
            return MenuLine(.heading, "running: a job is running")
        case .backupDue:
            return MenuLine(.heading, "backup-due: a backup is five days old, or its age is unknown")
        case .swipesWaiting:
            return MenuLine(
                .heading,
                "swipes-waiting: a phone's answers wait, the last unattended run found rekordbox open or a backup stale")
        case .fail:
            return MenuLine(
                .heading, "fail: a source could not be read, or a backup is recorded ahead of now")
        case .unknown(let word):
            return MenuLine(
                .problem,
                "fail: crate said \"\(word)\", a word this app does not know, so it is read as fail")
        }
    }

    static func backupLines(_ backup: Readable<BackupAges>) -> [MenuLine] {
        switch backup {
        case .unreadable(let message):
            return [MenuLine(.problem, "Backup ages could not be read: \(message)")]
        case .value(let ages):
            return [portionLine("Files backup", ages.files),
                    portionLine("Database backup", ages.database)]
        }
    }

    static func portionLine(_ name: String, _ portion: BackupPortion) -> MenuLine {
        switch portion.state {
        case .known:
            guard let seconds = portion.ageSeconds else {
                return MenuLine(.item, "\(name): known, with no age")
            }
            return MenuLine(.item, "\(name): \(days(seconds)) old")
        case .neverRecorded:
            return MenuLine(.item, "\(name): never recorded")
        case .recordedInTheFuture:
            let when = portion.completedAt.map { ", at \($0)" } ?? ""
            return MenuLine(.problem, "\(name): recorded ahead of now\(when)")
        case .unknown(let word):
            let age = portion.ageSeconds.map { ", \(days($0)) old" } ?? ""
            return MenuLine(.problem, "\(name): \"\(word)\", a state this app does not know\(age)")
        }
    }

    static func rekordboxLine(_ state: Readable<RekordboxState>) -> MenuLine {
        switch state {
        case .unreadable(let message):
            return MenuLine(.problem, "rekordbox could not be checked: \(message)")
        case .value(.closed):
            return MenuLine(.item, "rekordbox: closed")
        case .value(.open):
            return MenuLine(.item, "rekordbox: open")
        case .value(.unknown):
            return MenuLine(.item, "rekordbox: unknown, the scan could not confirm it is closed")
        case .value(.unrecognised(let word)):
            return MenuLine(.problem, "rekordbox: \"\(word)\", a state this app does not know")
        }
    }

    static func jobLines(_ jobs: Readable<[RunningJob]>) -> [MenuLine] {
        switch jobs {
        case .unreadable(let message):
            return [MenuLine(.problem, "Running jobs could not be read: \(message)")]
        case .value(let found) where found.isEmpty:
            return [MenuLine(.item, "No job running")]
        case .value(let found):
            return [MenuLine(.heading, "Jobs running:")]
                + found.map { MenuLine(.item, "\($0.verb), job \($0.jobId), \($0.state)") }
        }
    }

    static func gateLines(_ gates: Readable<[GateItem]>, at: Date) -> [MenuLine] {
        switch gates {
        case .unreadable(let message):
            return [MenuLine(.problem, "Waiting gates could not be read: \(message)")]
        case .value(let found) where found.isEmpty:
            return [MenuLine(.item, "No gate waiting")]
        case .value(let found):
            return [MenuLine(.heading, "Gates waiting:")] + found.map { gateLine($0, at: at) }
        }
    }

    static func gateLine(_ item: GateItem, at: Date) -> MenuLine {
        switch item {
        case .unreadable(let runId, let message):
            return MenuLine(.problem, "Run \(runId) could not be read: \(message)")
        case .gate(let gate):
            let writes = gate.writesDatabase ? "writes the database" : "writes no database"
            let old = gate.old ? ", old" : ""
            return MenuLine(
                .item, "\(gate.verb) at \(gate.gate), \(waiting(gate.since, at: at)), \(writes)\(old)")
        }
    }

    static func nightLine(_ night: Readable<NightPass>?) -> MenuLine {
        switch night {
        case .none:
            return MenuLine(.item, "Night pass: none recorded")
        case .some(.unreadable(let message)):
            return MenuLine(.problem, "Night pass could not be read: \(message)")
        case .some(.value(let pass)):
            return MenuLine(.item, "Night pass: \(pass.line)")
        }
    }

    static func swipeLines(_ swipe: Readable<SwipeFacts>) -> [MenuLine] {
        let facts: SwipeFacts
        switch swipe {
        case .unreadable(let message):
            return [MenuLine(.problem, "Phone answers could not be read: \(message)")]
        case .value(let found):
            facts = found
        }
        var made: [MenuLine] = []
        let total = facts.waiting.values.reduce(0, +)
        if total == 0 {
            made.append(MenuLine(.item, "No phone answers waiting"))
        } else {
            let phones = facts.waiting.sorted { $0.key < $1.key }
                .map { "\($0.value) from \($0.key)" }.joined(separator: ", ")
            made.append(MenuLine(.item, "Phone answers waiting: \(phones)"))
        }
        switch facts.reason {
        case .none:
            if total > 0 { made.append(MenuLine(.item, "Nothing recorded holds them")) }
        case .rekordboxOpen:
            made.append(MenuLine(.item, "Held: the last unattended run found rekordbox open"))
        case .backupStale:
            made.append(MenuLine(.item, "Held: the last unattended run found a backup stale"))
        case .needsPerson:
            made.append(MenuLine(.item, "Held: no unattended apply takes them, a person applies them"))
        case .unrecognised(let word):
            made.append(MenuLine(.problem, "Phone answers wait for \"\(word)\", a reason this app does not know"))
        }
        if total > 0, let blockers = facts.blockers { made.append(blockersLine(blockers)) }
        if let last = facts.lastApply {
            made.append(MenuLine(
                .item,
                "Last apply: \(last.at), by \(last.actor), run \(last.runId), removed \(last.removed), "
                    + "favourited \(last.favourited), genres \(last.genres)"))
        }
        return made
    }

    /// What holds the waiting answers now, each blocker the engine read live (U1080).
    static func blockersLine(_ blockers: [SwipeBlocker]) -> MenuLine {
        // The list reads only these three; a run may still refuse on what it does not.
        guard !blockers.isEmpty else { return MenuLine(.item, "Rekordbox, the backups and the volume: clear now") }
        let said = blockers.map { one -> String in
            switch (one.code, one.known) {
            case ("rekordbox_open", true): return "rekordbox is open"
            case ("rekordbox_open", false): return "whether rekordbox is open could not be read"
            case ("backup_stale", true): return "a backup is five days old or of unknown age"
            case ("backup_stale", false): return "the backup ages could not be read"
            case ("volume_away", true): return "the library volume is away"
            case ("volume_away", false): return "the library volume could not be checked"
            default: return "\"\(one.code)\", a blocker this app does not know"
            }
        }
        return MenuLine(.item, "In the way now: " + said.joined(separator: "; "))
    }

    /// Whole days, never rounded up.
    static func days(_ seconds: Int) -> String {
        let whole = seconds / 86_400
        if whole <= 0 { return "under a day" }
        return whole == 1 ? "1 day" : "\(whole) days"
    }

    /// How long a gate has waited at `at`, or its instant when that cannot
    /// be read as one.
    static func waiting(_ since: String, at: Date) -> String {
        guard let start = ISO8601DateFormatter().date(from: since) else {
            return "waiting since \(since)"
        }
        let seconds = Int(at.timeIntervalSince(start))
        if seconds < 60 { return "waiting under a minute" }
        if seconds < 3_600 { return "waiting \(count(seconds / 60, "minute"))" }
        if seconds < 86_400 { return "waiting \(count(seconds / 3_600, "hour"))" }
        return "waiting \(count(seconds / 86_400, "day"))"
    }

    static func count(_ number: Int, _ unit: String) -> String {
        number == 1 ? "1 \(unit)" : "\(number) \(unit)s"
    }

    /// A reading's time, to the minute, in `timeZone`.
    static func stamp(_ date: Date, _ timeZone: TimeZone) -> String {
        let formatter = DateFormatter()
        formatter.locale = Locale(identifier: "en_US_POSIX")
        formatter.timeZone = timeZone
        formatter.dateFormat = "yyyy-MM-dd HH:mm"
        return formatter.string(from: date)
    }
}
