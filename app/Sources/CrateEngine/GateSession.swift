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
    /// then the run continued, its progress on standard error.
    public static func decide(_ screen: GateScreen, _ option: String) -> VerbCall {
        var arguments = [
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
    case showing(GateScreen, note: String?)
    case answering(GateScreen, option: String, progress: SyncProgress)
    /// The answer's envelope, as lines, and what it did in a line or two
    /// when the result has a plain form (U1064); nothing is left to answer here.
    case answered([MenuLine], plain: [String])
    case failed(String)

    /// The screen this view has shown and may answer, nil in every other phase.
    public var shownScreen: GateScreen? {
        if case .showing(let screen, _) = self { return screen }
        return nil
    }
}

/// What a tap on an option came to.
public enum AnswerStart {
    /// The answer was sent; the task ends with the view's phase after it.
    case sent(Task<GatePhase, Never>)
    /// It asks one confirmation first, with these words, for this screen
    /// alone; nothing was sent.
    case needsConfirmation(String, screen: GateScreen)
    /// It cannot be sent from this view, and why; nothing was sent.
    case refused(String)
}

/// The gate view's engine: shows one run's waiting gate and answers it, as
/// the app, over the digest shown, one answer at a time.
public final class GateSession: @unchecked Sendable {
    public typealias Run = SyncController.Run

    private let lock = NSLock()
    private let run: Run
    private let changed: @Sendable (GatePhase) -> Void
    private var current = GatePhase.idle
    private var sent: [VerbCall] = []
    private var loads = 0

    public init(run: @escaping Run, changed: @escaping @Sendable (GatePhase) -> Void = { _ in }) {
        self.run = run
        self.changed = changed
    }

    /// A session that runs crate at the path the settings hold.
    public static func live(changed: @escaping @Sendable (GatePhase) -> Void) -> GateSession {
        GateSession(run: liveRun, changed: changed)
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

    private func shown(_ runId: String, note: String?) async -> GatePhase {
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
            return .showing(try GateScreen.read(envelope), note: note)
        } catch {
            return .failed(String(describing: error))
        }
    }

    /// Answer `option` to the screen this view shows. Nothing is sent unless
    /// a screen is shown, the option is available on it, and, when the
    /// option asks one, the confirmation was given on this very screen.
    public func answer(_ option: String, confirmedOn: GateScreen?) -> AnswerStart {
        lock.lock()
        // ONLY A SCREEN THIS VIEW SHOWS IS ANSWERED, and only once.
        guard let screen = current.shownScreen else {
            lock.unlock()
            return .refused("No gate is shown here to answer")
        }
        if let why = screen.unavailable(option) {
            lock.unlock()
            return .refused(why)
        }
        // A CONFIRMATION BINDS THE SCREEN IT NAMED: one given on another
        // screen, or on none, asks again and sends nothing.
        if let words = screen.confirmation(option), confirmedOn != screen {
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
                note: "The answer was refused because the plan moved since it was shown: "
                    + cause.message + ". This is the run's current screen; nothing more was sent.")
        }
        return .answered(envelopeLines(envelope, status: status), plain: GateResult.plain(envelope))
    }
}

/// What came of `crate session ack --as app` (U962, U968).
public enum AcknowledgmentOutcome: Equatable, Sendable {
    /// Minted now, or a valid one found on record, with the ages it read.
    case minted(ages: [String], already: Bool)
    /// Refused, a backup too old among the reasons, with its remedy and ages.
    case refused(message: String, remedy: String?, steps: [String], ages: [String])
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

    /// Each portion's age as a line.
    static func ages(_ portions: JSONValue?) -> [String] {
        (portions?.arrayValue ?? []).map { entry in
            let portion = entry["portion"]?.stringValue ?? "a portion"
            if let seconds = entry["age_seconds"]?.numberValue {
                return "\(portion): \(String(format: "%.1f", seconds / 86400)) days old"
            }
            return "\(portion): \(entry["state"]?.stringValue ?? "unknown")"
        }
    }

    public var lines: [MenuLine] {
        switch self {
        case .minted(let ages, let already):
            return [MenuLine(.heading, already
                ? "A valid backup acknowledgment was already on record"
                : "The backup acknowledgment was recorded as the app")]
                + ages.map { MenuLine(.item, $0) }
        case .refused(let message, let remedy, let steps, let ages):
            return [MenuLine(.problem, "The acknowledgment was refused: \(message)")]
                + (remedy.map { [MenuLine(.item, "remedy: \($0)")] } ?? [])
                + steps.map { MenuLine(.item, $0) } + ages.map { MenuLine(.item, $0) }
        case .failed(let message):
            return [MenuLine(.problem, message)]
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
