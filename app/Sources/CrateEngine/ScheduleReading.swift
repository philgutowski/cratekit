import Foundation

/// A retry of a night refused for no internet (U1140) or a drive away (U1199),
/// as `crate schedule show` reads it in `summary.schedule.retry` (U1186).
public enum NightRetry: Equatable, Sendable {
    /// `retry` is null: no retry is pending.
    case none
    /// `pending: ...`, the verb's own words, its hour among them.
    case pending(String)
    /// Any other words the verb said of it: a retry it could not read, or
    /// one kept with no agent to run it.
    case problem(String)
    /// The key is missing or not text, so whether one is pending is unknown.
    case notShown

    /// The verb's prefix on a retry still to come (`schedule._retry_line`).
    static let pendingPrefix = "pending: "

    init(_ value: JSONValue?) {
        switch value {
        case .null?: self = .none
        case .string(let words)?:
            self = words.hasPrefix(Self.pendingPrefix)
                ? .pending(String(words.dropFirst(Self.pendingPrefix.count))) : .problem(words)
        default: self = .notShown
        }
    }

    /// The window's line for it, nil when none is pending.
    public var line: MenuLine? {
        switch self {
        case .none: return nil
        case .pending(let words): return MenuLine(.item, "Night retry pending: \(words)")
        case .problem(let words): return MenuLine(.problem, "Night retry: \(words)")
        case .notShown: return MenuLine(.item, "Night retry: not shown by this crate")
        }
    }
}

/// The night pass's schedule as `crate schedule show` reads it (U1074): the
/// app reads and runs the schedule verbs and holds no scheduling logic.
public struct ScheduleReading: Equatable, Sendable {
    /// Whether the agent's plist is there.
    public let installed: Bool
    /// The time it runs each day, `HH:MM`, nil when there is none.
    public let at: String?
    /// The absolute crate the installed agent runs, nil when none is installed.
    public let crate: String?
    /// launchd's word for it: `loaded`, `not loaded` or `unknown`.
    public let loaded: String
    /// When it next runs, in the verb's own words ("today at 13:30", "off").
    public let next: String
    /// The instant of the next run, nil when none is coming.
    public let nextRun: String?
    /// Every way the plist is not the night's agent, or launchd disagrees.
    public let problems: [String]
    /// The installation's names the agent carries, which a change runs under.
    public var environment: [String: String] = [:]
    /// A retry of a night refused for no internet or a drive away (U1186).
    public var retry: NightRetry = .notShown

    /// Read the envelope's `data`.
    public static func decode(_ data: JSONValue) throws -> ScheduleReading {
        let summary = try data.required("summary", in: "the envelope's data")
        let what = "the schedule"
        let schedule = try summary.required("schedule", in: "the summary")
        guard let problems = try schedule.required("problems", in: what).arrayValue?.compactMap(\.stringValue),
              problems.count == schedule["problems"]?.arrayValue?.count else {
            throw ShapeError(message: "\(what)'s problems are not a list of text")
        }
        return ScheduleReading(
            installed: try schedule.flag("installed", in: what),
            at: try schedule.optionalText("at", in: what),
            crate: try schedule.optionalText("crate", in: what),
            loaded: try schedule.text("loaded", in: what),
            // A crate older than U1074 says no next run; its time is unknown.
            next: schedule["next"]?.stringValue ?? "unknown",
            nextRun: schedule["next_run"]?.stringValue,
            problems: problems,
            environment: (schedule["environment"]?.objectValue ?? [:]).compactMapValues(\.stringValue),
            retry: NightRetry(schedule["retry"]))
    }

    /// What a run of `crate schedule show` came to. An agent that is not the
    /// night's refuses with its reading in `data`, which is kept and shown.
    public static func loaded(_ result: VerbResult) -> Loaded<ScheduleReading> {
        if case .envelope(let envelope, _, _) = result,
           envelope.cause?.reason == ScheduleVerbs.unusable,
           let reading = try? decode(envelope.data) {
            return .value(reading)
        }
        switch SwipeVerbs.data(result, verb: "schedule show") {
        case .failure(let problem):
            return .problem(problem.message)
        case .success(let data):
            do {
                return .value(try decode(data))
            } catch let error as ShapeError {
                return .problem("crate schedule show printed what this app cannot read: \(error.message)")
            } catch {
                return .problem("crate schedule show could not be read: \(error)")
            }
        }
    }
}

/// The schedule verbs, each an existing `crate` verb under `--output json`.
public enum ScheduleVerbs {
    public static let show = VerbCall(["schedule", "show"], timeout: 30)
    /// Install waits on launchd and may boot an agent out first.
    public static func install(at time: String) -> VerbCall {
        VerbCall(["schedule", "install", "--at", time], timeout: 120)
    }
    public static let remove = VerbCall(["schedule", "remove"], timeout: 120)

    /// The slots offered beside the typed field.
    public static let slots = ["03:17", "06:00", "12:00", "13:30", "18:00"]
    /// What turning it on installs when no time was ever chosen, crate's default.
    public static let defaultTime = "03:17"
    static let unusable = "schedule-agent-unusable"

    /// `typed` as `HH:MM` on the 24 hour clock, the form `--at` takes, or nil.
    /// The rule is `crate schedule install --at`'s, so nothing it refuses runs.
    public static func time(_ typed: String) -> String? {
        let text = typed.trimmingCharacters(in: .whitespaces)
        let parts = text.split(separator: ":", maxSplits: 1, omittingEmptySubsequences: false)
        guard parts.count == 2,
              (1...2).contains(parts[0].count), parts[1].count == 2,
              parts.allSatisfy({ $0.allSatisfy { ("0"..."9").contains($0) } }),
              let hour = Int(parts[0]), let minute = Int(parts[1]),
              (0...23).contains(hour), (0...59).contains(minute) else { return nil }
        return String(format: "%02d:%02d", hour, minute)
    }

    /// The crate that changes the schedule: the one the installed agent runs,
    /// else the one it ran before Off, when it is a crate that can be run, so
    /// moving the hour never changes which copy and which interpreter the
    /// night uses; else the app's own.
    public static func crate(for reading: ScheduleReading?, remembered: String? = nil, app: String?) -> String? {
        for candidate in [reading?.crate, remembered] {
            if let agent = candidate, runnable(agent) { return agent }
        }
        return app
    }

    /// Show's own rule: an executable file named crate.
    static func runnable(_ path: String) -> Bool {
        guard URL(fileURLWithPath: path).lastPathComponent == "crate" else { return false }
        if case .ready = CrateSetup.check(path) { return true }
        return false
    }

    /// A refusal of a schedule verb in plain words with its remedy.
    public static func words(_ problem: SwipeProblem) -> String {
        switch problem.reason {
        case "staging-held":
            return "A pass holds the staging lock, so the schedule was not changed. Try again when it ends."
        case "schedule-launchctl-failed":
            return "launchd did not take the change. Read the schedule again, then try once more. (\(problem.message))"
        case "schedule-agent-unwritten":
            return "The agent's file could not be written or removed. Make your Library/LaunchAgents folder writable, then try again. (\(problem.message))"
        case unusable:
            return "The installed agent is not the night pass's. Save a time to replace it, or turn it off. (\(problem.message))"
        case "schedule-platform-unsupported":
            return "The schedule needs launchd, which only macOS has."
        default:
            return problem.message
        }
    }
}

/// What the window's schedule controls show.
public struct ScheduleState: Equatable, Sendable {
    public var reading: Loaded<ScheduleReading> = .notYet
    /// What the last Save, Off or On came to, read back from launchd.
    public var said: String?
    /// Why the last action did not happen; nothing ran when the time was refused.
    public var problem: String?

    public init() {}
}

public enum ScheduleMenu {
    /// The menu's one line for the night's schedule.
    public static func line(_ reading: Loaded<ScheduleReading>) -> String {
        switch reading {
        case .notYet: return "Night pass: schedule not read yet"
        case .problem: return "Night pass: schedule could not be read"
        case .value(let found):
            return found.nextRun == nil ? "Night pass: \(found.next)" : "Night pass: next run \(found.next)"
        }
    }

    /// The window's lines: installed, the time, launchd, the next run, the crate.
    public static func lines(_ state: ScheduleState) -> [MenuLine] {
        var made: [MenuLine]
        switch state.reading {
        case .notYet:
            made = [MenuLine(.item, "Schedule: not read yet")]
        case .problem(let message):
            made = [MenuLine(.problem, "Schedule could not be read: \(message)")]
        case .value(let found):
            if found.installed {
                made = [MenuLine(.item, "Schedule: runs at \(found.at ?? "no time") each day, launchd: \(found.loaded)")]
                made.append(MenuLine(.item, "Next run: \(found.next)"))
                if let crate = found.crate { made.append(MenuLine(.item, "Runs \(crate)")) }
            } else {
                made = [MenuLine(.item, "Schedule: off, nothing installed (launchd: \(found.loaded))")]
            }
            made += found.problems.map { MenuLine(.problem, "Schedule: \($0)") }
            if let retry = found.retry.line { made.append(retry) }
        }
        if let said = state.said { made.append(MenuLine(.item, said)) }
        if let problem = state.problem { made.append(MenuLine(.problem, problem)) }
        return made
    }
}

/// One verb the controller ran and the crate it ran it with.
public struct ScheduleCall: Equatable, Sendable {
    public let crate: String?
    public let arguments: [String]
    public var carried: [String: String] = [:]
}

/// Runs the schedule verbs and keeps what `crate schedule show` read back.
public actor ScheduleController {
    /// Runs one verb with the crate at a path and the names an agent carries;
    /// the live app's runs crate, a test's a fake.
    public typealias Run = @Sendable (String?, VerbCall, [String: String]) async -> VerbResult

    private let run: Run
    private let appCrate: @Sendable () -> String?
    private let remember: @Sendable (String, String?, [String: String]) -> Void
    public private(set) var state = ScheduleState()
    /// The time turning it on installs: the last one installed or chosen.
    public private(set) var lastTime: String?
    /// The crate the agent last ran, which On installs with after Off.
    public private(set) var lastCrate: String?
    /// The names the agent last carried, kept for On after Off, across launches.
    public private(set) var lastEnvironment: [String: String]
    /// Every call made, with the crate it ran, for the tests.
    public private(set) var calls: [ScheduleCall] = []

    public init(run: @escaping Run, appCrate: @escaping @Sendable () -> String?,
                lastTime: String?, lastCrate: String? = nil, lastEnvironment: [String: String] = [:],
                remember: @escaping @Sendable (String, String?, [String: String]) -> Void = { _, _, _ in }) {
        self.run = run
        self.appCrate = appCrate
        self.lastTime = lastTime
        self.lastCrate = lastCrate
        self.lastEnvironment = lastEnvironment
        self.remember = remember
    }

    public static let lastTimeKey = "scheduleLastTime"
    public static let lastCrateKey = "scheduleLastCrate"
    public static let lastEnvironmentKey = "scheduleLastEnvironment"

    /// A controller over the real crate, its last time kept in the settings.
    public static func live(_ defaults: UserDefaults = .standard) -> ScheduleController {
        ScheduleController(
            run: { crate, call, carried in await CrateRunner(path: crate, carried: carried).run(call) },
            appCrate: { CrateSettings.cratePath() },
            lastTime: defaults.string(forKey: ScheduleController.lastTimeKey),
            lastCrate: defaults.string(forKey: ScheduleController.lastCrateKey),
            lastEnvironment: (defaults.dictionary(forKey: ScheduleController.lastEnvironmentKey) ?? [:])
                .compactMapValues { $0 as? String },
            remember: { time, crate, environment in
                UserDefaults.standard.set(time, forKey: ScheduleController.lastTimeKey)
                if let crate {
                    UserDefaults.standard.set(crate, forKey: ScheduleController.lastCrateKey)
                    UserDefaults.standard.set(environment, forKey: ScheduleController.lastEnvironmentKey)
                }
            })
    }

    private func call(_ crate: String?, _ verb: VerbCall, carried: [String: String] = [:]) async -> VerbResult {
        calls.append(ScheduleCall(crate: crate, arguments: verb.arguments, carried: carried))
        return await run(crate, verb, carried)
    }

    private func keep(_ time: String) {
        lastTime = time
        remember(time, nil, [:])
    }

    /// Read the schedule again with the app's crate; show writes nothing.
    @discardableResult
    public func refresh() async -> ScheduleState {
        state.reading = ScheduleReading.loaded(await call(appCrate(), ScheduleVerbs.show))
        if let found = state.reading.value, found.installed, let at = found.at {
            lastTime = at
            if let crate = found.crate, ScheduleVerbs.runnable(crate) {
                lastCrate = crate
                lastEnvironment = found.environment
            }
            remember(at, lastCrate, lastEnvironment)
        }
        return state
    }

    /// The crate and the names a change runs under: the agent's, else the
    /// last agent's, else the app's crate alone.
    private func runner() -> (crate: String?, carried: [String: String]) {
        let reading = state.reading.value
        let crate = ScheduleVerbs.crate(for: reading, remembered: lastCrate, app: appCrate())
        if let reading, reading.installed, crate == reading.crate { return (crate, reading.environment) }
        if crate == lastCrate { return (crate, lastEnvironment) }
        return (crate, [:])
    }

    /// Read fresh before a change; a read that failed changes nothing, since
    /// it cannot say which crate and installation the night uses.
    private func readBeforeChange() async -> Bool {
        await refresh()
        guard state.reading.value != nil else {
            state.problem = "The schedule could not be read, so nothing changed. Read it again, then try once more."
            return false
        }
        return true
    }

    /// Install at `typed`, refused here before any verb runs when it is not a
    /// time `--at` takes, then read back what launchd now holds.
    @discardableResult
    public func save(_ typed: String) async -> ScheduleState {
        state.said = nil
        state.problem = nil
        guard let time = ScheduleVerbs.time(typed) else {
            state.problem = "\"\(typed)\" is not a time of day as HH:MM on the 24 hour clock, so nothing changed."
            return state
        }
        // Read fresh, so the crate is the one the agent names now.
        guard await readBeforeChange() else { return state }
        let (crate, carried) = runner()
        let done = SwipeVerbs.data(
            await call(crate, ScheduleVerbs.install(at: time), carried: carried), verb: "schedule install")
        if case .failure(let problem) = done { state.problem = ScheduleVerbs.words(problem) }
        keep(time)
        await refresh()
        if case .success = done { state.said = readBack(asked: time, crate: crate) }
        return state
    }

    /// Turn it off: remove the agent, then read back.
    @discardableResult
    public func off() async -> ScheduleState {
        state.said = nil
        state.problem = nil
        guard await readBeforeChange() else { return state }
        let (crate, carried) = runner()
        let done = SwipeVerbs.data(await call(crate, ScheduleVerbs.remove, carried: carried), verb: "schedule remove")
        if case .failure(let problem) = done { state.problem = ScheduleVerbs.words(problem) }
        await refresh()
        if case .success = done, let found = state.reading.value {
            state.said = found.installed ? "Removed, but launchd still reads it installed" : "Turned off: nothing is installed"
        }
        return state
    }

    /// Turn it on again at the last time chosen, or crate's default.
    @discardableResult
    public func on() async -> ScheduleState {
        await save(lastTime ?? ScheduleVerbs.defaultTime)
    }

    /// What the install left, said from the read back, never from the request.
    private func readBack(asked: String, crate: String?) -> String? {
        guard let found = state.reading.value else { return nil }
        let with = crate.map { " with \($0)" } ?? ""
        guard found.installed, let at = found.at else {
            return "Installed\(with), but launchd now reads nothing installed"
        }
        let moved = at == asked ? "" : " (asked for \(asked))"
        return "Installed at \(at)\(moved)\(with), launchd: \(found.loaded), next run \(found.next)"
    }
}
