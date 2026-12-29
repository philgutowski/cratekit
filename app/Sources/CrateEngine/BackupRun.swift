import Foundation

/// Back up now (U1081): the backup a person types. `crate backup run` with no
/// flag queues the job and prints the command that drives it, `crate backup
/// run --job <id>`, which the app then runs. No rehearsal, check, full or
/// emptied flag is ever built and no restore verb is run: the verb's own
/// refusals (rekordbox and its agent, the root, the destination) decide.
public enum BackupCall {
    /// The handler key a backup job runs under, as the glance's jobs name it.
    public static let handlerKey = "backup.run"
    /// No timeout: a backup runs as long as its transfers do.
    public static let queue = VerbCall(["backup", "run"], timeout: .infinity)

    /// One portion alone (U1102), the backup the app starts on its own.
    public static func queue(only portion: BackupPortionName) -> VerbCall {
        VerbCall(["backup", "run", "--only", portion.rawValue], timeout: .infinity)
    }

    /// The command the queue's envelope names for a job it left queued.
    public static func drive(job: String) -> VerbCall {
        VerbCall(["backup", "run", "--job", job], timeout: .infinity)
    }

    /// The refusals a person settles at the Mac, each in plain words with its
    /// one step. A Python test holds these keys to the engine's reasons; any
    /// other refusal is shown by its own message.
    public static let said: [String: String] = [
        "rekordbox-running": "rekordbox or its agent is running, so the database was not backed up. Quit rekordbox, then back up again.",
        "rekordbox-absence-unconfirmed": "Whether rekordbox is closed could not be confirmed, so the database was not backed up. Quit rekordbox, then back up again.",
        "library-root-absent": "The library drive is not connected. Connect it, then back up again.",
        "library-root-unproven": "No library was found on the library drive, usually because it is not connected. Connect it, then back up again.",
        "library-root-foreign": "The drive connected is not the library's. Connect the library drive, then back up again.",
        "database-absent": "The rekordbox database was not found, usually because the library drive is not connected. Connect it, then back up again.",
        "backup-destination-unreadable": "The backup destination could not be reached. Check the Mac is online, then back up again.",
    ]

    /// Which reason speaks when a job names several, its items' causes
    /// among them: the one a person settles first.
    public static let precedence = [
        "rekordbox-running", "rekordbox-absence-unconfirmed", "library-root-absent", "library-root-foreign",
        "library-root-unproven", "database-absent", "backup-destination-unreadable",
    ]

    /// The refusals that mean the library drive is away, tried again at once
    /// when it comes back (U1243). A Python test holds these and `settled` to
    /// the engine's reasons.
    public static let driveAway: Set<String> = ["library-root-absent", "database-absent"]

    /// The refusals trying again cannot settle, and a job a person cancelled,
    /// said and then left until something changes (U1243). A reason in neither
    /// set is tried again.
    public static let settled: Set<String> = [
        "library-root-unproven", "library-root-foreign", "backup-destination-foreign",
        "destination-not-configured", "remote-not-configured", "rclone-missing",
        "backup-facts-unreadable", cancelled,
    ]
    /// The reason a job a person cancelled ends with, which the engine would run again.
    public static let cancelled = "cancelled"

    /// What the files are said to wait for when the database ended the job for both.
    static let oneJobStopped = "the job that also held the database did not finish"

    /// What rclone's message holds when the destination has no room left: a
    /// disk's own words, then what the storage services answer.
    static let noRoomWords = [
        "no space left on device", "file too big for remaining disk space", "disk quota exceeded",
        "insufficient storage", "storage quota", "storagequotaexceeded", "insufficient_space", "insufficient space",
        "storage cap exceeded", "storage_limit_exceeded", "over quota",
    ]
    /// Whether `cause` is a database copy its destination had no room for,
    /// where each try would leave another unfinished snapshot folder (U1243).
    /// THE DATABASE ALONE: it is copied from where it lies, while the files
    /// portion copies some stores into a folder on this Mac first, so there
    /// the same words can mean this Mac's disk, and a try leaves nothing.
    static func hasNoRoom(_ cause: Cause) -> Bool {
        guard cause.reason == "backup-transfer-failed",
              cause.detail["portions"]?.arrayValue?.compactMap(\.stringValue) == ["database"] else { return false }
        let message = cause.message.lowercased()
        return noRoomWords.contains { message.contains($0) }
    }
    public static let noRoomSaid = "The backup destination has no room left. Make room there, then back up again."

    /// The warning a job already open carries when the verb reports it rather
    /// than filing a second, `backup.cli.ALREADY_QUEUED`; a Python test holds
    /// it to the verb. Such a job may have been asked with a check or the
    /// emptied override, which its envelope does not say, so the app never
    /// drives it (review round one).
    public static let alreadyQueued = "backup-already-queued"
    public static let askedEarlier = "A backup asked for earlier is already queued, so the app did not run it,"
        + " since it may carry a setting this app never uses. Continue or cancel it in the terminal, then back up again."

    /// What the button does, said beside it before the click.
    public static let explanation = "Copies the library's files to the backup and takes a snapshot of"
        + " the rekordbox database. It changes nothing in the library and needs rekordbox closed."
}

/// What holds Back up now apart from the glance: the app's own runs.
public struct BackupHolds: Equatable, Sendable {
    public var backingUp = false
    public var syncRunning = false
    public var applying = false
    public var reviewing = false

    public init(backingUp: Bool = false, syncRunning: Bool = false, applying: Bool = false, reviewing: Bool = false) {
        self.backingUp = backingUp
        self.syncRunning = syncRunning
        self.applying = applying
        self.reviewing = reviewing
    }
}

/// Whether Back up now may run, and if not, the button's title saying why.
/// The verb's refusals stay the authority; this only spares a doomed start.
public enum BackupAvailability: Equatable, Sendable {
    case available
    case unavailable(String)

    public static let title = "Back up now"
    public static let backingUp = "Backing up..."
    /// What Sync, the review and the apply say while a backup holds them.
    public static let held = "A backup is running"
    /// What a backup says while the swipe apply holds it.
    public static let applyHeld = "Waiting for the swipe apply to finish"

    public static func of(_ state: StatusState, holds: BackupHolds = BackupHolds()) -> BackupAvailability {
        // A backup running, whoever started it, reads as one.
        if holds.backingUp { return .unavailable(backingUp) }
        guard let reading = state.current else { return .unavailable("Waiting for status") }
        return of(glance: reading.glance, holds: holds)
    }

    /// The same rule over one glance, which the app's own backups read (U1102).
    public static func of(glance: Glance, holds: BackupHolds) -> BackupAvailability {
        if holds.backingUp { return .unavailable(backingUp) }
        switch glance.jobsRunning {
        case .unreadable:
            return .unavailable("Waiting for status")
        case .value(let jobs) where jobs.contains(where: { $0.verb == BackupCall.handlerKey }):
            return .unavailable(backingUp)
        case .value(let jobs) where !jobs.isEmpty:
            return .unavailable("Waiting for a job to finish")
        case .value:
            break
        }
        if holds.syncRunning { return .unavailable("Waiting for the sync pass to finish") }
        if holds.applying { return .unavailable(applyHeld) }
        if holds.reviewing { return .unavailable("Waiting for the swipe review to finish") }
        switch glance.rekordbox {
        case .value(.closed): return .available
        case .unreadable: return .unavailable("Waiting for status")
        default: return .unavailable("Quit rekordbox to back up")
        }
    }

    /// The button's title.
    public var title: String {
        switch self {
        case .available: return Self.title
        case .unavailable(let why): return why
        }
    }

    /// Whether a backup is running now, the app's own or one the glance names.
    public static func isRunning(_ state: StatusState, backingUp: Bool) -> Bool {
        if backingUp { return true }
        guard case .value(let jobs)? = state.current?.glance.jobsRunning else { return false }
        return jobs.contains { $0.verb == BackupCall.handlerKey }
    }
}

/// Whether a backup that did not finish is worth trying again (U1243).
public enum BackupRetry: Equatable, Sendable {
    /// After a wait that grows.
    case later
    /// After the same wait, and at once when the library drive comes back.
    case driveBack
    /// Not until something changes.
    case settled
}

/// What a backup came to, read off the verb's envelope as `SyncEnding` is,
/// never off the exit code alone. Only a job that succeeded with both ages
/// read back fresh is said as backed up.
public enum BackupEnding: Equatable, Sendable {
    /// Backed up, each portion's new age as the Library section words it.
    case backedUp([String])
    /// A backup already under way elsewhere, followed in the glance.
    case underWay
    /// Refused: the plain words and step when the reason is one a person
    /// settles at the Mac, else nil, the engine's message, and whether trying
    /// again could settle it.
    case refused(words: String?, message: String, retry: BackupRetry = .later)
    /// No envelope, or none that says the backup was done.
    case failed(String)

    /// What the queue's envelope says to do next: drive the job it left
    /// queued, or end here.
    enum Next: Equatable {
        case drive(String)
        case end(BackupEnding)
    }

    static func afterQueue(_ result: VerbResult) -> Next {
        if let problem = unread(result, "backup run") { return .end(.failed(problem)) }
        guard case .envelope(let envelope, let status, let stderr) = result else {
            return .end(.failed("crate backup run printed no envelope"))
        }
        if let cause = envelope.cause { return .end(refusal(cause)) }
        let state = envelope.data["state"]?.stringValue
        guard envelope.outcome.succeeded, status == 0, let state else {
            return .end(.failed(
                "crate backup run ended \(envelope.outcome.rawValue) with status \(status) and named no job"
                    + StatusFailure.said(stderr)))
        }
        // A job asked earlier is left to the terminal, never driven from here.
        if let twin = envelope.warnings.first(where: { $0["code"]?.stringValue == BackupCall.alreadyQueued }) {
            return .end(.refused(words: BackupCall.askedEarlier, message: twin["message"]?.stringValue ?? ""))
        }
        switch state {
        case "queued":
            guard let job = envelope.data["job_id"]?.stringValue, !job.isEmpty else {
                return .end(.failed("crate backup run queued a job and named none"))
            }
            return .drive(job)
        case "running":
            return .end(.underWay)
        default:
            // A job the verb reports open in another state carries its cause.
            if let message = envelope.data["cause"]?["message"]?.stringValue {
                let reason = envelope.data["cause"]?["reason"]?.stringValue ?? ""
                return .end(.refused(words: BackupCall.said[reason], message: message, retry: Self.retry([reason])))
            }
            return .end(.failed("crate backup run reported a job \(state), which this app does not drive"))
        }
    }

    /// The ending of `crate backup run --job`, over the portions it was asked
    /// for (U1102), both when none is named.
    public init(driven result: VerbResult, portions: [BackupPortionName] = []) {
        if let problem = unread(result, "backup run") {
            self = .failed(problem)
            return
        }
        guard case .envelope(let envelope, let status, let stderr) = result else {
            self = .failed("crate backup run printed no envelope")
            return
        }
        if let cause = envelope.cause {
            self = Self.refusal(cause)
            return
        }
        let state = envelope.data["state"]?.stringValue ?? "unknown"
        guard envelope.outcome.succeeded, status == 0, state == "succeeded" else {
            self = .failed(
                "crate backup run ended \(envelope.outcome.rawValue) with status \(status), the job \(state),"
                    + " which this app does not read as a backup made" + StatusFailure.said(stderr))
            return
        }
        let asked = Set((portions.isEmpty ? BackupPortionName.allCases : portions).map(\.rawValue))
        let ages = (envelope.data["ages"]?.arrayValue ?? [])
            .filter { asked.contains($0["portion"]?.stringValue ?? "") }
            .map(Self.portion)
        // Every portion asked for read back fresh, or it is not said as done.
        guard ages.count == asked.count, ages.allSatisfy({ $0.fresh }) else {
            self = .failed(
                "the backup job ended but the ages it read back are not all under five days: "
                    + ages.map { $0.line }.joined(separator: "; "))
            return
        }
        self = .backedUp(ages.map { $0.line })
    }

    /// A refusal in words: the job's own reason, each item's cause it wraps
    /// and the reasons it lists, read for the first a person settles at the
    /// Mac, whose message is the item's own.
    static func refusal(_ cause: Cause) -> BackupEnding {
        var chain = [cause]
        while let next = chain.last?.inner { chain.append(next) }
        let listed = (cause.detail["permanent_reasons"]?.arrayValue ?? []).compactMap { $0.stringValue }
        let reasons = chain.map { $0.reason } + listed
        if let full = chain.first(where: BackupCall.hasNoRoom) {
            return .refused(words: BackupCall.noRoomSaid, message: full.message, retry: .settled)
        }
        // One the engine calls retryable is, whatever permanent one it wraps,
        // but for a job a person cancelled.
        let again = cause.retryable && !reasons.contains(BackupCall.cancelled)
        let retry: BackupRetry = again ? .later : Self.retry(listed.isEmpty ? reasons : listed, each: !listed.isEmpty)
        guard let reason = BackupCall.precedence.first(where: { reasons.contains($0) }) else {
            return .refused(words: nil, message: cause.message, retry: retry)
        }
        let message = chain.last(where: { $0.reason == reason })?.message ?? cause.message
        return .refused(words: BackupCall.said[reason], message: message, retry: retry)
    }

    /// Whether trying again could settle `reasons` (U1243). `each` is when
    /// they are the items' own, one a portion, so all must be settled by hand;
    /// otherwise they are one refusal and what wraps it.
    static func retry(_ reasons: [String], each: Bool = false) -> BackupRetry {
        if reasons.contains(where: BackupCall.driveAway.contains) { return .driveBack }
        let settled = each
            ? reasons.allSatisfy(BackupCall.settled.contains)
            : reasons.contains(where: BackupCall.settled.contains)
        return settled ? .settled : .later
    }

    /// What one job for both portions, ended so, says of the files: a
    /// destination with no room for the database settles nothing about them.
    var ofTheFiles: BackupEnding {
        guard case .refused(BackupCall.noRoomSaid, _, _) = self else { return self }
        return .refused(words: nil, message: BackupCall.oneJobStopped)
    }

    /// Whether this ending is worth trying again; only a refusal can be not.
    public var retry: BackupRetry {
        guard case .refused(_, _, let retry) = self else { return .later }
        return retry
    }

    /// One portion of `data.ages` as the Library section words it.
    static func portion(_ entry: JSONValue) -> (line: String, fresh: Bool) {
        let word = entry["portion"]?.stringValue ?? "a portion"
        let name = word == "files" ? "Files backup" : word == "database" ? "Database backup" : word
        let seconds = entry["age_seconds"]?.numberValue.map { Int($0) }
        let made = BackupPortion(
            state: BackupAgeState(rawValue: entry["state"]?.stringValue ?? "unknown"),
            ageSeconds: seconds, completedAt: entry["completed_at"]?.stringValue)
        let fresh = made.state == .known && (seconds.map { $0 >= 0 && $0 < backupDueSeconds } ?? false)
        return (StatusMenu.portionLine(name, made).text, fresh)
    }

    /// The Library section's lines for this ending.
    public var lines: [MenuLine] {
        switch self {
        case .backedUp(let ages):
            return [MenuLine(.heading, "Backed up")] + ages.map { MenuLine(.item, $0) }
        case .underWay:
            return [MenuLine(.item, "A backup already under way is running; the ages update when it ends")]
        case .refused(let words, let message, _):
            guard let words else { return [MenuLine(.problem, "Not backed up: \(message)")] }
            return [MenuLine(.problem, "Not backed up: \(words)"), MenuLine(.detail, message)]
        case .failed(let message):
            return [MenuLine(.problem, "Not backed up: \(message)")]
        }
    }
}

/// What a run of the app's own came to: the ending it is said by, and each
/// portion's own (U1243).
public struct BackupEndings: Equatable, Sendable {
    public let overall: BackupEnding
    public let byPortion: [BackupPortionName: BackupEnding]
}

/// Where Back up now is: nothing run, a backup running, or how it ended.
public enum BackupPhase: Equatable, Sendable {
    case idle
    case running
    case ended(BackupEnding)

    public var isRunning: Bool { self == .running }
}

/// Runs Back up now, one at a time, as `SyncController` runs a pass.
public final class BackupController: @unchecked Sendable {
    public typealias Run = SyncController.Run

    private let lock = NSLock()
    private let run: Run
    private let changed: @Sendable (BackupPhase) -> Void
    private var current = BackupPhase.idle
    private var started = 0
    private var running: [BackupPortionName] = []

    public init(run: @escaping Run, changed: @escaping @Sendable (BackupPhase) -> Void = { _ in }) {
        self.run = run
        self.changed = changed
    }

    /// A controller that runs crate at the path the settings hold, in a
    /// process group of its own, so quitting the app leaves it running.
    public static func live(changed: @escaping @Sendable (BackupPhase) -> Void) -> BackupController {
        BackupController(run: GateSession.liveRun, changed: changed)
    }

    public var phase: BackupPhase {
        lock.lock()
        defer { lock.unlock() }
        return current
    }

    /// The portions the backup running now was asked for, empty for both
    /// (Back up now) or when none runs (U1102).
    public var portions: [BackupPortionName] {
        lock.lock()
        defer { lock.unlock() }
        return running
    }

    /// How many backups this controller has started.
    public var backupsStarted: Int {
        lock.lock()
        defer { lock.unlock() }
        return started
    }

    /// Start a backup when `availability` allows one and none is running.
    /// Returns the task that ends with its endings, or nil when nothing started.
    /// `portions` runs each named portion as a job of its own, in order, every
    /// one whatever the one before came to, and ends on the first that did not
    /// end backed up (U1102, review round one); none named is Back up now,
    /// both portions in one job.
    @discardableResult
    public func begin(
        _ availability: BackupAvailability, portions: [BackupPortionName] = []
    ) -> Task<BackupEndings, Never>? {
        guard availability == .available else { return nil }
        lock.lock()
        // ONE AT A TIME: a second click while one runs starts nothing.
        if current.isRunning {
            lock.unlock()
            return nil
        }
        current = .running
        running = portions
        started += 1
        lock.unlock()
        changed(.running)
        return Task {
            guard !portions.isEmpty else {
                // One job for both, so its ending is each portion's, but for one.
                let ending = self.finish(await self.backUp(BackupCall.queue, portions: []))
                return BackupEndings(overall: ending, byPortion: [.database: ending, .files: ending.ofTheFiles])
            }
            var each: [BackupPortionName: BackupEnding] = [:]
            var lines: [String] = []
            var first: BackupEnding?
            for portion in portions {
                let ending = await self.backUp(BackupCall.queue(only: portion), portions: [portion])
                each[portion] = ending
                if case .backedUp(let said) = ending {
                    lines += said
                } else if first == nil {
                    first = ending
                }
            }
            return BackupEndings(overall: self.finish(first ?? .backedUp(lines)), byPortion: each)
        }
    }

    /// `begin`, ending with the one ending the run is said by.
    @discardableResult
    public func start(
        _ availability: BackupAvailability, portions: [BackupPortionName] = []
    ) -> Task<BackupEnding, Never>? {
        guard let made = begin(availability, portions: portions) else { return nil }
        return Task { await made.value.overall }
    }

    /// Queue one backup and drive the job the queue names.
    private func backUp(_ queue: VerbCall, portions: [BackupPortionName]) async -> BackupEnding {
        switch BackupEnding.afterQueue(await run(queue) { _ in }) {
        case .drive(let job):
            return BackupEnding(driven: await run(BackupCall.drive(job: job)) { _ in }, portions: portions)
        case .end(let said):
            return said
        }
    }

    private func finish(_ ending: BackupEnding) -> BackupEnding {
        lock.lock()
        current = .ended(ending)
        running = []
        lock.unlock()
        changed(.ended(ending))
        return ending
    }
}
