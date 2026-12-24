import Foundation

/// The night record's outcome that leaves a pass begun to be continued:
/// `sync_night.WAITING_ACK`. A pass waiting at its gate shows in `gates`,
/// which makes Sync unavailable on its own.
public let nightWaitingAtAcknowledgment = "waiting-at-acknowledgment"

/// The backup age past which a portion is due, `status_glance.BACKUP_DUE_AGE`.
public let backupDueSeconds = 5 * 24 * 60 * 60

/// The call a pass is (U967): the one verb a person would type, with the
/// pass to continue when one is named. `--pairs` plans the paired playlists
/// last and stops at their gates, answering neither (U1089).
public enum SyncCall {
    public static let verb = ["--progress", "json", "sync", "land", "--pairs"]

    public static func call(passRun: String?) -> VerbCall {
        // The timeout is not read: a pass runs as long as its downloads do.
        VerbCall(verb + (passRun.map { ["--pass-run", $0] } ?? []), timeout: .infinity)
    }
}

/// Whether Sync may start now, and if not, why. The engine's own refusals
/// stay the authority; this only spares a start the glance says is doomed.
public enum SyncAvailability: Equatable, Sendable {
    /// Sync may start, continuing `passRun` when one is named.
    case available(passRun: String?)
    case unavailable(String)

    public static func of(_ state: StatusState) -> SyncAvailability {
        guard let reading = state.current else {
            return .unavailable("Sync waits until crate status has been read")
        }
        let glance = reading.glance
        switch glance.jobsRunning {
        case .unreadable(let message):
            return .unavailable("Sync waits: the running jobs could not be read: \(message)")
        case .value(let jobs) where !jobs.isEmpty:
            // The job's verb and id are the Jobs section's Details (U1083).
            return .unavailable(jobs.count == 1
                ? "Sync waits: a job is running; it may start once the job ends"
                : "Sync waits: \(jobs.count) jobs are running; it may start once they end")
        case .value:
            break
        }
        switch glance.gates {
        case .unreadable(let message):
            return .unavailable("Sync waits: the waiting approvals could not be read: \(message)")
        case .value(let items) where !items.isEmpty:
            return .unavailable(MenuSummary.syncHold(items).reason)
        case .value:
            break
        }
        switch glance.rekordbox {
        case .value(.closed):
            break
        case .value(.open):
            return .unavailable("Sync waits: rekordbox is open; quit it first")
        case .value(.unknown):
            return .unavailable("Sync waits: whether rekordbox is open could not be told")
        case .value(.unrecognised(let word)):
            return .unavailable("Sync waits: rekordbox is said to be \(word)")
        case .unreadable(let message):
            return .unavailable("Sync waits: whether rekordbox is open could not be read: \(message)")
        }
        switch glance.backup {
        case .unreadable(let message):
            return .unavailable("Sync waits: the backup ages could not be read: \(message)")
        case .value(let ages):
            for (name, portion) in [("files", ages.files), ("database", ages.database)] {
                guard portion.state == .known, let age = portion.ageSeconds, age < backupDueSeconds
                else {
                    return .unavailable("Sync waits: a backup is due (\(name)); run one first")
                }
            }
        }
        return .available(passRun: passToContinue(glance.night))
    }

    /// The pass the night record leaves waiting at the acknowledgment, if any.
    static func passToContinue(_ night: Readable<NightPass>?) -> String? {
        guard case .value(let pass)? = night, pass.outcome == nightWaitingAtAcknowledgment,
            let run = pass.passRun, !run.isEmpty
        else { return nil }
        return run
    }

    /// Why Sync is unavailable, or nil when it is not.
    public var reason: String? {
        if case .unavailable(let reason) = self { return reason }
        return nil
    }
}

/// The pass's pair step (U1089), read off `data.summary.pairs`: how many
/// paired playlists wait at the pair gates, under which run, and each twin
/// whose missing tracks stay held. Nil on a pass that planned no pairs.
public struct SyncPairs: Equatable, Sendable {
    /// `sync_land.PAIRS_WAITING`: a pair gate waits, `run` at `gate`.
    public static let waitingState = "waiting"
    /// `sync_land.PAIRS_ANSWERED`: an earlier pair run waits answered in part.
    public static let answeredState = "answered-in-part"
    /// `sync_land.PAIRS_SAME`: every pair is already the same list or waits with nothing to write.
    public static let sameState = "same"
    /// `sync_land.PAIRS_UNPLANNED`: the pairs were not planned, `message` says why.
    public static let unplannedState = "not-planned"

    public let state: String
    /// The pairs with something to write, nil when not counted.
    public let waiting: Int?
    public let run: String?
    public let gate: String?
    /// Each twin holding tracks for your choice, as `name: count`.
    public let held: [String]
    public let message: String
    /// Whether the approval window can open `run` (U1107): it has a gate open,
    /// which `crate status` lists. A run answered in part with none open is
    /// stuck, and `stuck` says so with `clears`, never an approval to open.
    public let openable: Bool
    /// The one command that clears a run answered in part, when named.
    public let clears: String?

    public init(
        state: String, waiting: Int?, run: String?, gate: String?, held: [String] = [], message: String = "",
        openable: Bool = true, clears: String? = nil
    ) {
        self.state = state
        self.waiting = waiting
        self.run = run
        self.gate = gate
        self.held = held
        self.message = message
        self.openable = openable
        self.clears = clears
    }

    /// The pair step a pass's summary carries, nil when it carries none.
    public static func of(_ summary: JSONValue?) -> SyncPairs? {
        guard let pairs = summary?["pairs"], let state = pairs["state"]?.stringValue else { return nil }
        let held = (pairs["on_hold"]?.arrayValue ?? []).compactMap { entry -> String? in
            guard let name = entry["pair"]?.stringValue else { return nil }
            return "\(name): \(entry["count"].map(GateScreen.text) ?? "some")"
        }
        return SyncPairs(
            state: state, waiting: pairs["waiting"]?.numberValue.map { Int($0) },
            run: pairs["run"]?.stringValue, gate: pairs["gate"]?.stringValue,
            held: held, message: pairs["message"]?.stringValue ?? "",
            // A pass before U1107 named no `openable`: a waiting gate is open.
            openable: pairs["openable"]?.boolValue ?? (state == Self.waitingState),
            clears: pairs["clears"]?.stringValue)
    }

    /// Whether an approval a person can open waits: a pair gate, or a run
    /// answered in part with a gate open (U1107).
    public var waitsForYou: Bool {
        guard run != nil else { return false }
        return state == Self.waitingState || (state == Self.answeredState && openable)
    }

    /// A run answered in part that no approval window can open, said with the
    /// command that clears it (U1107); nil otherwise.
    public var stuck: String? {
        guard state == Self.answeredState, !openable, let run else { return nil }
        let at = gate.map { " at \($0)" } ?? ""
        let fix = clears.map { " Run \($0) to clear it, and the next sync plans them." } ?? ""
        let said = "pair run \(run) waits\(at), answered in part, with no approval to open, so no pair is planned."
        return "Playlist pairs are stuck: \(said)\(fix)"
    }

    /// The pairs waiting in a plain sentence, or a stuck run's, nil when neither.
    public var sentence: String? {
        guard waitsForYou else { return stuck }
        guard let count = waiting else { return "Playlist pairs wait for your approval." }
        return count == 1
            ? "1 playlist pair waits for your approval."
            : "\(count) playlist pairs wait for your approval."
    }

    /// The step a pair stop asks, nil when none waits.
    public var step: String? {
        waitsForYou ? "Open the playlist pairs approval to read what changes and approve it." : nil
    }

    /// The pair step's lines for Details.
    public var lines: [MenuLine] {
        var made: [MenuLine] = []
        if !message.isEmpty { made.append(MenuLine(.item, "pairs: \(message)")) }
        if let run, let gate { made.append(MenuLine(.item, "pair run \(run) waits on \(gate)")) }
        made += held.map { MenuLine(.item, "held for your choice, not queued: \($0)") }
        return made
    }
}

/// Where a pass stopped, read off its envelope by `data.summary.stopped_at`
/// and its exit code. Every case is a message the menu shows.
public enum SyncEnding: Equatable, Sendable {
    /// Stopped at the landing's gate, the run waiting there; the rehearsal's
    /// verdict when the summary names one, and the steps that answer it.
    /// `pairs` is the pass's pair step, when it planned one (U1089).
    case atGate(gate: String, run: String, rehearsal: String?, steps: [String], pairs: SyncPairs? = nil)
    /// Stopped at the backup acknowledgment the landing reads, the pass to
    /// continue once it is minted, and the steps that say how.
    case atAcknowledgment(summary: String, steps: [String], passRun: String?)
    /// Ended with nothing to land, at the step named, with each failing or
    /// warning check row and each warning the envelope carried (R-2380),
    /// and the pass's pair step, when it planned one (U1089).
    case nothingToLand(step: String?, warnings: [String] = [], pairs: SyncPairs? = nil)
    /// Several earlier passes hold open jobs; each is named.
    case openPasses([String])
    /// Stopped for a person at another step, another step's gate among them,
    /// with what it says to do and the pass to continue after.
    case waiting(stoppedAt: String?, summary: String, steps: [String], passRun: String?)
    /// Refused or failed, with the cause's message and its steps, and the
    /// pass to continue when the steps say to continue it. `reason` is the
    /// cause's, or the first in its chain the app has words for (U1082).
    case refused(message: String, steps: [String], status: Int32, passRun: String?, reason: String = "")
    /// No envelope, or none that says the pass succeeded: never a success.
    case failed(String)
    /// The landing the pass stopped at, answered since (U1106): applied or
    /// dismissed in the app, or no longer waiting at a status reading.
    case settled(SyncSettled)

    /// The summary key `sync_land.py` records where the pass stopped.
    public static let stoppedAtKey = "stopped_at"
    /// `tail.ACK_STOP`, the stop at the backup acknowledgment.
    public static let acknowledgmentStop = "backup-acknowledgment-missing"
    /// `tail.LAND_GATE`, the landing's own gate. A gate at any other step is
    /// that step's, and the pass continues after it is answered.
    public static let landingGate = "intake.land.native"

    public init(_ result: VerbResult, progress: SyncProgress = SyncProgress()) {
        let last = progress.last.map { "; its last event was \($0.text)" } ?? "; it wrote no event"
        switch result {
        case .envelope(let envelope, let status, let stderr):
            self = Self.reading(envelope, status: status, stderr: stderr, last: last)
        case .setup(let setup):
            self = .failed(setup.summary)
        case .launchFailed(let reason):
            self = .failed("crate sync land could not be started: \(reason)")
        case .timedOut(let after, let stderr):
            self = .failed(
                "crate sync land was stopped after \(after) seconds" + last
                    + StatusFailure.said(stderr))
        case .signalled(let signal, _):
            self = .failed("crate sync land was ended by signal \(signal)" + last)
        case .undecodable(let status, _, let reason, _):
            self = .failed(
                "crate sync land exited with status \(status) and printed no envelope (\(reason))"
                    + last)
        }
    }

    /// The pass's pair step, nil when it planned none (U1089).
    public var pairs: SyncPairs? {
        switch self {
        case .atGate(_, _, _, _, let pairs), .nothingToLand(_, _, let pairs): return pairs
        case .settled(let settled): return settled.pairs
        default: return nil
        }
    }

    /// The pass's summary: in `data`, or under a refusal's `detail.sync_land`.
    static func summary(_ envelope: Envelope) -> JSONValue? {
        envelope.cause?.detail["sync_land"]?["summary"] ?? envelope.data["summary"]
    }

    /// How many tracks the pass left behind, `summary.leftovers` (U1088);
    /// zero when it printed no envelope or no count.
    public static func leftovers(_ result: VerbResult) -> Int {
        guard case .envelope(let envelope, _, _) = result,
              let count = summary(envelope)?["leftovers"]?.numberValue, count > 0
        else { return 0 }
        return Int(count)
    }

    private static func reading(
        _ envelope: Envelope, status: Int32, stderr: String, last: String
    ) -> SyncEnding {
        let summary = summary(envelope)
        let stoppedAt = summary?[stoppedAtKey]?.stringValue
        let pending = envelope.pendingHumanAction
        if envelope.outcome == .pending, let pending, Int(status) == envelope.exitCode {
            let passRun = summary?["pass_run"]?.stringValue
            if let run = summary?["gate_run"]?.stringValue, stoppedAt == landingGate {
                return .atGate(
                    gate: landingGate, run: run,
                    rehearsal: summary?["rehearsal"]?["verdict"]?.stringValue,
                    steps: pending.steps, pairs: SyncPairs.of(summary))
            }
            if stoppedAt == acknowledgmentStop {
                return .atAcknowledgment(summary: pending.summary, steps: pending.steps, passRun: passRun)
            }
            if let open = summary?["open_passes"]?.arrayValue, !open.isEmpty {
                return .openPasses(open.compactMap { $0.stringValue })
            }
            return .waiting(
                stoppedAt: stoppedAt, summary: pending.summary, steps: pending.steps, passRun: passRun)
        }
        if envelope.outcome.succeeded && status == 0 && envelope.cause == nil {
            return .nothingToLand(step: stoppedAt, warnings: warned(envelope), pairs: SyncPairs.of(summary))
        }
        if let cause = envelope.cause, !envelope.outcome.succeeded {
            var steps = cause.remediation.steps
            if steps.isEmpty, let remedy = cause.remediation.remedy {
                steps = ["remedy: \(remedy)"]
            }
            // A STEP THAT FAILED KEEPS ITS PASS when crate's own steps say to
            // continue it, so the next Sync does not start over (U967).
            let passRun = summary?["pass_run"]?.stringValue
            let continues = passRun.map { run in
                steps.contains { $0.contains("crate sync land --pass-run \(run)") }
            } ?? false
            return .refused(
                message: cause.message, steps: steps, status: status,
                passRun: continues ? passRun : nil, reason: SyncWords.reason(cause))
        }
        return .failed(
            "crate sync land ended \(envelope.outcome.rawValue) with status \(status), which this app"
                + " does not read as a finished pass" + last + StatusFailure.said(stderr))
    }

    /// Each check row that failed or warned, as `title: detail`, then each
    /// warning's message: what a no_op pass must not hide (R-2380).
    static func warned(_ envelope: Envelope) -> [String] {
        let rows = envelope.data["checks"]?.arrayValue ?? []
        let failing = rows.compactMap { row -> String? in
            guard let status = row["status"]?.stringValue, status == "fail" || status == "warn" else { return nil }
            let title = row["title"]?.stringValue ?? row["key"]?.stringValue ?? "a check"
            return row["detail"]?.stringValue.map { "\(title): \($0)" } ?? title
        }
        let warnings = envelope.warnings.compactMap { warning in
            warning["message"]?.stringValue ?? warning["code"]?.stringValue
        }
        return failing + warnings
    }

    /// The pass this ending leaves to be continued by the next Sync: one
    /// stopped at the acknowledgment or at another step's gate, or one whose
    /// step failed with steps that say to continue it. Never one at
    /// the landing's gate, which the landing's own apply finishes.
    public var passToContinue: String? {
        switch self {
        case .atAcknowledgment(_, _, let passRun), .waiting(_, _, _, let passRun),
            .refused(_, _, _, let passRun, _):
            return passRun
        default:
            return nil
        }
    }

    /// The menu's lines for this ending. Each that leaves something waiting
    /// points at the glance, which shows it.
    public var lines: [MenuLine] {
        switch self {
        case .atGate(let gate, let run, let rehearsal, let steps, let pairs):
            var made = [
                MenuLine(.heading, "Sync stopped at the landing gate"),
                MenuLine(.item, "run \(run) waits on \(gate)"),
            ]
            if let rehearsal { made.append(MenuLine(.item, "the rehearsal's verdict: \(rehearsal)")) }
            return made + steps.map { MenuLine(.item, $0) } + (pairs?.lines ?? [])
        case .atAcknowledgment(let summary, let steps, _):
            return [
                MenuLine(.heading, "Sync stopped at the backup acknowledgment"),
                MenuLine(.item, summary),
            ] + steps.map { MenuLine(.item, $0) }
        case .nothingToLand(let step, let warnings, let pairs):
            return [
                MenuLine(.heading, "Sync found nothing to land"),
                MenuLine(.item, "the pass ended at its \(step ?? "last") step"),
            ] + warnings.map { MenuLine(.problem, $0) } + (pairs?.lines ?? [])
        case .openPasses(let runs):
            return [MenuLine(.heading, "Sync stopped: several earlier passes are open")]
                + runs.map { MenuLine(.item, "pass \($0)") }
        case .waiting(let stoppedAt, let summary, let steps, _):
            return [MenuLine(.heading, "Sync stopped at \(stoppedAt ?? "a step") for a person"),
                    MenuLine(.item, summary)]
                + steps.map { MenuLine(.item, $0) }
        case .refused(let message, let steps, let status, _, _):
            return [MenuLine(.problem, "Sync was refused (exit \(status)): \(message)")]
                + steps.map { MenuLine(.item, $0) }
        case .failed(let message):
            return [MenuLine(.problem, "Sync failed: \(message)")]
        case .settled(let settled):
            return settled.lines
        }
    }
}

/// Where the Sync item is: nothing run yet, a pass running, or how the last
/// one ended.
public enum SyncPhase: Equatable, Sendable {
    case idle
    case running(SyncProgress)
    case ended(SyncEnding)

    public var isRunning: Bool {
        if case .running = self { return true }
        return false
    }
}

/// Runs a pass, one at a time, and keeps its progress and its ending.
public final class SyncController: @unchecked Sendable {
    /// Runs one pass, handing each line of standard error on as it arrives.
    public typealias Run = @Sendable (VerbCall, @escaping @Sendable (String) -> Void) async -> VerbResult

    private let lock = NSLock()
    private let run: Run
    private let changed: @Sendable (SyncPhase) -> Void
    private var current = SyncPhase.idle
    private var started = 0
    private var left = 0

    public init(run: @escaping Run, changed: @escaping @Sendable (SyncPhase) -> Void = { _ in }) {
        self.run = run
        self.changed = changed
    }

    /// A controller that runs crate at the path the settings hold.
    public static func live(changed: @escaping @Sendable (SyncPhase) -> Void) -> SyncController {
        SyncController(
            run: { call, onLine in
                await withCheckedContinuation { continuation in
                    DispatchQueue.global(qos: .userInitiated).async {
                        let runner = CrateRunner(path: CrateSettings.cratePath())
                        continuation.resume(returning: runner.runPass(call, onLine: onLine))
                    }
                }
            }, changed: changed)
    }

    public var phase: SyncPhase {
        lock.lock()
        defer { lock.unlock() }
        return current
    }

    /// How many tracks the last pass to end left behind (U1088).
    public var leftovers: Int {
        lock.lock()
        defer { lock.unlock() }
        return left
    }

    /// How many passes this controller has started.
    public var passesStarted: Int {
        lock.lock()
        defer { lock.unlock() }
        return started
    }

    /// Start a pass when `availability` allows one and none is running.
    /// Returns the task that ends with its ending, or nil when nothing started.
    @discardableResult
    public func start(_ availability: SyncAvailability) -> Task<SyncEnding, Never>? {
        guard case .available(let named) = availability else { return nil }
        lock.lock()
        // ONE PASS AT A TIME: a second click while one runs starts nothing.
        if current.isRunning {
            lock.unlock()
            return nil
        }
        // A PASS THIS APP LEFT WAITING IS CONTINUED, not started again, since
        // a pass writes no night record (the night record's own comes first).
        var passRun = named
        if passRun == nil, case .ended(let last) = current { passRun = last.passToContinue }
        current = .running(SyncProgress())
        started += 1
        lock.unlock()
        changed(.running(SyncProgress()))
        let call = SyncCall.call(passRun: passRun)
        return Task {
            let result = await self.run(call) { line in self.read(line) }
            return self.finish(result)
        }
    }

    private func read(_ line: String) {
        lock.lock()
        guard case .running(var progress) = current else {
            lock.unlock()
            return
        }
        progress.read(line)
        current = .running(progress)
        lock.unlock()
        changed(.running(progress))
    }

    private func finish(_ result: VerbResult) -> SyncEnding {
        lock.lock()
        let progress: SyncProgress
        if case .running(let read) = current { progress = read } else { progress = SyncProgress() }
        let ending = SyncEnding(result, progress: progress)
        current = .ended(ending)
        left = SyncEnding.leftovers(result)
        lock.unlock()
        changed(.ended(ending))
        return ending
    }
}
