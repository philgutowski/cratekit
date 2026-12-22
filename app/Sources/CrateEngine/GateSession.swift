import Foundation

/// The calls the gate view makes (U968): the verbs a person would type, as
/// the app, never anything a verb did not offer.
public enum GateCall {
    /// The actor every answer and every acknowledgment is recorded as (U962).
    public static let actor = "app"

    public static func show(_ run: String) -> VerbCall {
        VerbCall(["run", "show", run])
    }

    /// The answer to `screen`'s gate: bound to the digest the screen showed,
    /// then the run continued, its progress on standard error, under the call
    /// ceiling the screen names (U1089), since a continued verb keeps no root
    /// option of the command that first planned it.
    public static func decide(_ screen: GateScreen, _ option: String) -> VerbCall {
        var arguments = screen.callArguments + [
            "--progress", "json", "run", "decide", screen.runId, screen.name, option, "--actor", actor,
        ]
        if let digest = screen.digest { arguments += ["--expect-digest", digest] }
        // The continued verb runs as long as its work does, as a pass does.
        return VerbCall(arguments + ["--continue"], timeout: .infinity)
    }

    public static let acknowledge = VerbCall(["session", "ack", "--as", actor])
}

/// The refusals that mean the offer moved since the screen was shown: the
/// app's digest no longer offered (U962), or a recorded answer the continued
/// verb found stale. Each reloads the screen and answers nothing more.
public let movedReasons: Set<String> = ["decision-digest-mismatch", "decision-stale"]

/// The refusal a continued verb ends on at its next unanswered gate,
/// `gates.DecisionRequired`'s reason.
public let nextGateReason = "decision-required"

/// An envelope as lines: how it ended, what it says to do, and its warnings.
public func envelopeLines(_ envelope: Envelope, status: Int32) -> [MenuLine] {
    var made = [
        MenuLine(
            envelope.outcome.succeeded && status == 0 ? .heading : .problem,
            "\(envelope.verb) ended \(envelope.outcome.rawValue) (exit \(status))"),
    ]
    if let cause = envelope.cause {
        made.append(MenuLine(.problem, cause.message))
        if let remedy = cause.remediation.remedy { made.append(MenuLine(.item, "remedy: \(remedy)")) }
        made += cause.remediation.steps.map { MenuLine(.item, $0) }
    }
    if let pending = envelope.pendingHumanAction {
        made.append(MenuLine(.item, pending.summary))
        made += pending.steps.map { MenuLine(.item, $0) }
    }
    for warning in envelope.warnings {
        if let message = warning["message"]?.stringValue { made.append(MenuLine(.item, message)) }
    }
    return made
}

/// A result that holds no envelope, in words.
func unread(_ result: VerbResult, _ verb: String) -> String? {
    switch result {
    case .envelope:
        return nil
    case .setup(let setup):
        return setup.summary
    case .launchFailed(let reason):
        return "crate \(verb) could not be started: \(reason)"
    case .timedOut(let after, _):
        return "crate \(verb) was stopped after \(Int(after)) seconds"
    case .signalled(let signal, _):
        return "crate \(verb) was ended by signal \(signal)"
    case .undecodable(let status, _, let reason, _):
        return "crate \(verb) exited with status \(status) and printed no envelope (\(reason))"
    }
}

/// Where the gate view is.
public enum GatePhase: Equatable, Sendable {
    case idle
    case loading(run: String)
    /// A screen shown, which the view may answer; `note` says why it was
    /// shown again, when an answer was refused because the offer moved.
    case showing(GateScreen, note: GateNote?)
    case answering(GateScreen, option: String, progress: SyncProgress)
    /// The answer's envelope, as lines for Details, and what it did in a
    /// line or two, which the window opens with (U1064, U1083); nothing is
    /// left to answer here.
    case answered([MenuLine], plain: [String])
    case failed(String)

    /// The screen this view has shown and may answer, nil in every other phase.
    public var shownScreen: GateScreen? {
        if case .showing(let screen, _) = self { return screen }
        return nil
    }
}

/// Why a screen is shown again: a plain sentence, and the engine's own
/// message for Details (U1083).
public struct GateNote: Equatable, Sendable {
    public let said: String
    public let engine: String
}

/// What a tap on an option came to.
public enum AnswerStart {
    /// The answer was sent; the task ends with the view's phase after it.
    case sent(Task<GatePhase, Never>)
    /// It asks one confirmation first, with these words, for this screen
    /// alone; nothing was sent.
    case needsConfirmation(GateConfirmation, screen: GateScreen)
    /// It cannot be sent from this view, and why; nothing was sent.
    case refused(String)
}

/// One answer the gate view sent and how its verb ended, handed on so the
/// sync's ending can say how the landing it stopped at ended (U1106).
public struct GateAnswer: Equatable, Sendable {
    public let run: String
    public let gate: String
    public let option: String
    public let result: VerbResult

    public init(run: String, gate: String, option: String, result: VerbResult) {
        self.run = run
        self.gate = gate
        self.option = option
        self.result = result
    }
}

/// The gate view's engine: shows one run's waiting gate and answers it, as
/// the app, over the digest shown, one answer at a time.
public final class GateSession: @unchecked Sendable {
    public typealias Run = SyncController.Run
    public typealias Answered = @Sendable (GateAnswer) -> Void
    /// The backup check asked before a screen whose gate writes the database
    /// is shown (U1177), `crate session ack --as app` live.
    public typealias Acknowledge = @Sendable () async -> AcknowledgmentOutcome

    private let lock = NSLock()
    private let run: Run
    private let changed: @Sendable (GatePhase) -> Void
    private let answeredWith: Answered
    private let acknowledge: Acknowledge?
    private var current = GatePhase.idle
    private var sent: [VerbCall] = []
    private var loads = 0

    /// `answered` hears every answer sent and how its verb ended, before the
    /// phase after it is shown. `acknowledge`, when given, is asked before a
    /// screen whose gate writes the database is shown, and a check that did
    /// not mint holds every answer but the no answer (U1177).
    public init(
        run: @escaping Run, changed: @escaping @Sendable (GatePhase) -> Void = { _ in },
        answered: @escaping Answered = { _ in }, acknowledge: Acknowledge? = nil
    ) {
        self.run = run
        self.changed = changed
        self.answeredWith = answered
        self.acknowledge = acknowledge
    }

    /// A session that runs crate at the path the settings hold.
    public static func live(
        changed: @escaping @Sendable (GatePhase) -> Void, answered: @escaping Answered = { _ in }
    ) -> GateSession {
        GateSession(run: liveRun, changed: changed, answered: answered, acknowledge: liveAcknowledge)
    }

    /// `crate session ack --as app`, the backup check a writing gate is shown over (U1177).
    public static let liveAcknowledge: Acknowledge = {
        AcknowledgmentOutcome(await liveRun(GateCall.acknowledge) { _ in })
    }

    /// Runs crate at the settings' path, standard error handed on by line.
    public static let liveRun: Run = { call, onLine in
        await withCheckedContinuation { continuation in
            DispatchQueue.global(qos: .userInitiated).async {
                let runner = CrateRunner(path: CrateSettings.cratePath())
                continuation.resume(returning: runner.runPass(call, onLine: onLine))
            }
        }
    }

    public var phase: GatePhase {
        lock.lock()
        defer { lock.unlock() }
        return current
    }

    /// Every answer this session has sent, in order.
    public var answersSent: [VerbCall] {
        lock.lock()
        defer { lock.unlock() }
        return sent
    }

    private func set(_ phase: GatePhase) {
        lock.lock()
        current = phase
        lock.unlock()
        changed(phase)
    }

    /// Show the gate `runId` waits at, read fresh off `run show`.
    @discardableResult
    public func open(_ runId: String) -> Task<GatePhase, Never>? {
        lock.lock()
        if case .answering = current {
            lock.unlock()
            return nil
        }
        loads += 1
        let load = loads
        current = .loading(run: runId)
        lock.unlock()
        changed(.loading(run: runId))
        return Task {
            let phase = await self.shown(runId, note: nil)
            self.settle(phase, load: load)
            return phase
        }
    }

    /// Show `phase` only when its load is the latest open and nothing has
    /// replaced its loading since: a slower earlier load never replaces the
    /// screen a person is answering (U968 round one).
    private func settle(_ phase: GatePhase, load: Int) {
        lock.lock()
        guard load == loads, case .loading = current else {
            lock.unlock()
            return
        }
        current = phase
        lock.unlock()
        changed(phase)
    }

    private func shown(_ runId: String, note: GateNote?) async -> GatePhase {
        let result = await run(GateCall.show(runId)) { _ in }
        if let problem = unread(result, "run show") { return .failed(problem) }
        guard case .envelope(let envelope, let status, _) = result else {
            return .failed("crate run show printed no envelope")
        }
        if let cause = envelope.cause {
            return .failed("crate run show was refused: \(cause.message)")
        }
        guard status == 0 || Int(status) == envelope.exitCode else {
            return .failed("crate run show exited with status \(status)")
        }
        do {
            var screen = try GateScreen.read(envelope)
            // THE BACKUP CHECK BEFORE APPROVE (U1177): a writing gate is shown
            // over `session ack --as app`, and one it did not mint holds Approve.
            if screen.writesDatabase, screen.missing == nil, let acknowledge {
                let outcome = await acknowledge()
                if outcome.holdsApproval != nil { screen.backupHold = outcome }
            }
            return .showing(screen, note: note)
        } catch {
            return .failed(String(describing: error))
        }
    }

    /// Answer `option` to the screen this view shows. Nothing is sent unless
    /// a screen is shown, the option is available on it, and, when the
    /// option asks one, the confirmation was given on this very screen.
    /// `named` is the approval's plain name, for the confirm's words alone.
    public func answer(_ option: String, confirmedOn: GateScreen?, named: String? = nil) -> AnswerStart {
        lock.lock()
        // ONLY A SCREEN THIS VIEW SHOWS IS ANSWERED, and only once.
        guard let screen = current.shownScreen else {
            lock.unlock()
            return .refused("No approval is shown here to answer")
        }
        if let why = screen.unavailable(option) {
            lock.unlock()
            return .refused(why)
        }
        // A CONFIRMATION BINDS THE SCREEN IT NAMED: one given on another
        // screen, or on none, asks again and sends nothing.
        if let words = screen.confirmation(option, named: named), confirmedOn != screen {
            lock.unlock()
            return .needsConfirmation(words, screen: screen)
        }
        let call = GateCall.decide(screen, option)
        sent.append(call)
        current = .answering(screen, option: option, progress: SyncProgress())
        lock.unlock()
        changed(.answering(screen, option: option, progress: SyncProgress()))
        return .sent(
            Task {
                let result = await self.run(call) { line in self.read(line) }
                self.answeredWith(GateAnswer(run: screen.runId, gate: screen.name, option: option, result: result))
                let phase = await self.after(result, screen: screen)
                self.set(phase)
                return phase
            })
    }

    private func read(_ line: String) {
        lock.lock()
        guard case .answering(let screen, let option, var progress) = current else {
            lock.unlock()
            return
        }
        progress.read(line)
        current = .answering(screen, option: option, progress: progress)
        lock.unlock()
        changed(.answering(screen, option: option, progress: progress))
    }

    /// The phase after an answer: a moved offer shows the current screen and
    /// sends nothing more; anything else shows the envelope.
    private func after(_ result: VerbResult, screen: GateScreen) async -> GatePhase {
        if let problem = unread(result, "run decide") { return .failed(problem) }
        guard case .envelope(let envelope, let status, _) = result else {
            return .failed("crate run decide printed no envelope")
        }
        if let cause = envelope.cause, movedReasons.contains(cause.reason) {
            return await shown(
                screen.runId,
                note: GateNote(
                    said: "The plan changed after it was shown, so nothing was approved. This is the plan"
                        + " as it is now; nothing more was sent.",
                    engine: cause.message))
        }
        // THE RUN'S NEXT APPROVAL IS SHOWN NEXT (U1089): an answer whose
        // continued verb stops at another gate of the same run, as the pairs'
        // account gate follows their rekordbox gate, opens on that gate.
        if let cause = envelope.cause, cause.reason == nextGateReason,
            cause.detail["run_id"]?.stringValue == screen.runId,
            let next = cause.detail["gate"]?.stringValue, next != screen.name
        {
            return await shown(
                screen.runId,
                note: GateNote(
                    said: "Your answer was recorded. This run asks one more approval, shown here.",
                    engine: cause.message))
        }
        return .answered(envelopeLines(envelope, status: status), plain: GateResult.opening(envelope, status: status))
    }
}

/// One backup portion's age as `crate session ack` read it.
public struct BackupCheckAge: Equatable, Sendable {
    public let portion: String
    public let seconds: Double?
    public let state: String

    /// The age as the Cratekit window's Library section words it (U1083).
    public var said: String {
        let name: String
        switch portion {
        case "files": name = "Files backup"
        case "database": name = "Database backup"
        default: name = portion.prefix(1).uppercased() + portion.dropFirst() + " backup"
        }
        if let seconds { return "\(name): \(StatusMenu.days(Int(seconds))) old" }
        return state == "never_recorded" ? "\(name): never recorded" : "\(name): its age is unknown"
    }

    /// The age as the engine gave it, for Details.
    public var engine: String {
        if let seconds { return "\(portion): \(String(format: "%.1f", seconds / 86400)) days old" }
        return "\(portion): \(state)"
    }

    /// Five days, the rule the check refuses past.
    var tooOld: Bool { (seconds ?? 0) >= Double(backupDueSeconds) }
}

/// What came of `crate session ack --as app` (U962, U968), the backup check.
public enum AcknowledgmentOutcome: Equatable, Sendable {
    /// Minted now, or a valid one found on record, with the ages it read.
    case minted(ages: [BackupCheckAge], already: Bool)
    /// Refused, a backup too old among the reasons, with its remedy and ages.
    case refused(message: String, remedy: String?, steps: [String], ages: [BackupCheckAge])
    case failed(String)

    public init(_ result: VerbResult) {
        if let problem = unread(result, "session ack") {
            self = .failed(problem)
            return
        }
        guard case .envelope(let envelope, let status, _) = result else {
            self = .failed("crate session ack printed no envelope")
            return
        }
        if let cause = envelope.cause {
            self = .refused(
                message: cause.message, remedy: cause.remediation.remedy,
                steps: cause.remediation.steps, ages: Self.ages(cause.detail["portions"]))
        } else if envelope.outcome.succeeded && status == 0 {
            let summary = envelope.data["summary"]
            self = .minted(
                ages: Self.ages(summary?["shown"]),
                already: summary?["already_valid"]?.boolValue ?? false)
        } else {
            self = .failed(
                "crate session ack ended \(envelope.outcome.rawValue) with status \(status)")
        }
    }

    /// Each portion's age.
    static func ages(_ portions: JSONValue?) -> [BackupCheckAge] {
        (portions?.arrayValue ?? []).map { entry in
            BackupCheckAge(
                portion: entry["portion"]?.stringValue ?? "a portion",
                seconds: entry["age_seconds"]?.numberValue,
                state: entry["state"]?.stringValue ?? "unknown")
        }
    }

    /// The check's result in words (U1083): `Confirmed` and both ages, or why
    /// not and what to do; the engine's message, remedy and steps under Details.
    public var lines: [MenuLine] {
        switch self {
        case .minted(let ages, let already):
            var made = [MenuLine(.heading, already ? "Confirmed: the backups were already checked as recent" : "Confirmed")]
            made += ages.map { MenuLine(.item, $0.said) }
            made += ages.map { MenuLine(.detail, $0.engine) }
            return made
        case .refused(let message, let remedy, let steps, let ages):
            let said = ages.contains(where: \.tooOld)
                ? "Not confirmed: a backup is five days old or more. Make a backup, then confirm again."
                : "Not confirmed: the backups could not be checked as recent. Details says why."
            var made = [MenuLine(.problem, said)]
            made += ages.map { MenuLine(.item, $0.said) }
            made.append(MenuLine(.detail, message))
            if let remedy { made.append(MenuLine(.detail, "remedy: \(remedy)")) }
            made += steps.map { MenuLine(.detail, $0) }
            made += ages.map { MenuLine(.detail, $0.engine) }
            return made
        case .failed(let message):
            return [MenuLine(.problem, message)]
        }
    }

    /// Why a gate that writes the database offers no Approve over this check
    /// (U1177), in the backup check's words; nil when it minted or found one.
    public var holdsApproval: String? {
        switch self {
        case .minted:
            return nil
        case .refused(_, let remedy, _, let ages):
            if remedy == "run-backup" || ages.contains(where: \.tooOld) {
                return "Approve waits for a backup: a backup is five days old or more, or its age"
                    + " is unknown. Make a backup, then open this approval again."
            }
            if remedy == "mount-library-volume" {
                return "Approve waits for the library drive: connect it, then open this approval again."
            }
            return "Approve waits: the backups could not be checked as recent. Details says why."
        case .failed(let message):
            return "Approve waits: the backup check could not run (\(message))."
        }
    }

    /// Whether this refusal is settled by a backup, so the gate window
    /// offers Back up now (U1081).
    public var offersBackup: Bool {
        guard case .refused(_, let remedy, _, _) = self else { return false }
        return remedy == "run-backup"
    }

    /// The Sync that continues the pass the stop named: only after an
    /// acknowledgment on record, only when the glance allows a pass, and
    /// always the stop's own pass.
    public func continuing(_ passRun: String?, availability: SyncAvailability) -> SyncAvailability? {
        guard case .minted = self, case .available(let named) = availability else { return nil }
        return .available(passRun: passRun ?? named)
    }
}
