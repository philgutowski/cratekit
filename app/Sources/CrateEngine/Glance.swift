import Foundation

/// The glance version this app reads. `src/cratekit/cli/status_glance.py`
/// bumps `VERSION` only when a key changes meaning or goes, and a glance of
/// another version is refused by name rather than read as if it were this one.
public let supportedGlanceVersion = 1

/// The one word `crate status` says about whether Cratekit needs Phillip,
/// most urgent first. A word this app does not know, from a newer engine, is
/// kept as `unknown`, never folded into one it does, and the icon reads it as
/// `fail` (U966).
public enum Attention: Equatable, Sendable {
    case fail
    case gate
    case running
    case backupDue
    /// A phone's answers wait because the last unattended apply found
    /// rekordbox open or a backup stale (U1009).
    case swipesWaiting
    case ok
    case unknown(String)

    public init(rawValue: String) {
        switch rawValue {
        case "fail": self = .fail
        case "gate": self = .gate
        case "running": self = .running
        case "backup-due": self = .backupDue
        case "swipes-waiting": self = .swipesWaiting
        case "ok": self = .ok
        default: self = .unknown(rawValue)
        }
    }

    public var rawValue: String {
        switch self {
        case .fail: return "fail"
        case .gate: return "gate"
        case .running: return "running"
        case .backupDue: return "backup-due"
        case .swipesWaiting: return "swipes-waiting"
        case .ok: return "ok"
        case .unknown(let raw): return raw
        }
    }
}

/// A source the glance read, or the message it carries instead when the
/// source could not be read. Never an empty answer standing in for one.
public enum Readable<Value: Equatable & Sendable>: Equatable, Sendable {
    case value(Value)
    case unreadable(String)
}

/// How a backup portion's age stands, in the glance's words.
public enum BackupAgeState: Equatable, Sendable {
    case known
    case neverRecorded
    case recordedInTheFuture
    case unknown(String)

    public init(rawValue: String) {
        switch rawValue {
        case "known": self = .known
        case "never-recorded": self = .neverRecorded
        case "recorded-in-the-future": self = .recordedInTheFuture
        default: self = .unknown(rawValue)
        }
    }
}

/// One backup portion: its state, its age in whole seconds and when it
/// completed, the last two null when nothing is recorded.
public struct BackupPortion: Equatable, Sendable {
    public let state: BackupAgeState
    public let ageSeconds: Int?
    public let completedAt: String?
    /// The last run's figures (U1102), nil from a crate older than them.
    public var lastRun: BackupFigures? = nil
    /// The database portion's alone (U1243): when the database last changed,
    /// nil where that could not be read or a crate older than it does not say.
    public var changedAt: String? = nil
}

/// How long a portion's last run took and what it sent (U1102), each nil
/// where the fact recorded none.
public struct BackupFigures: Equatable, Sendable {
    public let seconds: Int?
    public let sent: Int?
    public let sentBytes: Int?

    /// The figures as a clause the Library line ends with, empty when none.
    public var said: String {
        var parts: [String] = []
        if let seconds { parts.append("took \(Self.duration(seconds))") }
        if let sent {
            let files = sent == 1 ? "1 file" : "\(sent) files"
            parts.append("sent \(files)" + (sentBytes.map { " (\(Self.size($0)))" } ?? ""))
        }
        return parts.joined(separator: ", ")
    }

    static func duration(_ seconds: Int) -> String {
        if seconds < 60 { return "\(seconds)s" }
        if seconds < 3600 { return "\(seconds / 60)m" }
        return "\(seconds / 3600)h \(seconds % 3600 / 60)m"
    }

    static func size(_ bytes: Int) -> String {
        let units = ["bytes", "KB", "MB", "GB"]
        var value = Double(bytes)
        var unit = 0
        while value >= 1000 && unit < units.count - 1 {
            value /= 1000
            unit += 1
        }
        return unit == 0 ? "\(bytes) bytes" : String(format: "%.1f %@", value, units[unit])
    }
}

/// Both backup portions.
public struct BackupAges: Equatable, Sendable {
    public let files: BackupPortion
    public let database: BackupPortion
}

/// Whether rekordbox is running, as doctor's process scan says it. `unknown`
/// is the scan's own word for a process it could not read, never closed.
public enum RekordboxState: Equatable, Sendable {
    case closed
    case open
    case unknown
    /// A word this app does not know, kept as it was said.
    case unrecognised(String)

    public init(rawValue: String) {
        switch rawValue {
        case "closed": self = .closed
        case "open": self = .open
        case "unknown": self = .unknown
        default: self = .unrecognised(rawValue)
        }
    }
}

/// One job in state running.
public struct RunningJob: Equatable, Sendable {
    public let jobId: String
    public let verb: String
    public let state: String
}

/// One run waiting at a gate.
public struct WaitingGate: Equatable, Sendable {
    public let runId: String
    public let verb: String
    public let gate: String
    public let options: [String]
    /// Null when this build no longer declares the gate.
    public let explicit: Bool?
    public let writesDatabase: Bool
    /// When the run went idle, as an ISO 8601 instant.
    public let since: String
    /// Past the age `crate run retire` acts on.
    public let old: Bool
    /// The gate's plain name from the engine's table (U1041), nil when this
    /// build does not declare the gate or an older engine sent none.
    public let title: String?
}

/// An item of the glance's gate list: a waiting gate, or a run record that
/// could not be read, which is listed rather than hidden.
public enum GateItem: Equatable, Sendable {
    case gate(WaitingGate)
    case unreadable(runId: String, message: String)
}

/// Why a phone's answers wait, `crate status`'s stable codes (U1009).
public enum SwipeReason: Hashable, Sendable {
    /// Nothing waits, or the next sync applies what does.
    case none
    case rekordboxOpen
    case backupStale
    /// No unattended run will apply them; a person does.
    case needsPerson
    /// A code this app does not know, kept as it was said.
    case unrecognised(String)

    public init(rawValue: String) {
        switch rawValue {
        case "none": self = .none
        case "rekordbox_open": self = .rekordboxOpen
        case "backup_stale": self = .backupStale
        case "needs_person": self = .needsPerson
        default: self = .unrecognised(rawValue)
        }
    }
}

/// The latest apply that recorded who made it.
public struct LastApply: Equatable, Sendable {
    public let at: String
    public let runId: String
    public let actor: String
    public let removed: Int
    public let favourited: Int
    public let genres: Int
    /// The vocals answers and energy bands it set, nil from a crate before
    /// U1225, which counted neither.
    public var vocals: Int? = nil
    public var energy: Int? = nil
}

/// One thing that stops waiting answers applying right now, read live at the
/// status read by the apply gate's own checks (U1080).
public struct SwipeBlocker: Equatable, Sendable {
    /// `rekordbox_open`, `backup_stale` or `volume_away`; a newer code is kept as said.
    public let code: String
    /// False when the check could not read its facts, which is never clear.
    public let known: Bool

    public init(code: String, known: Bool) {
        self.code = code
        self.known = known
    }
}

/// What the last run with nobody at the gate would have removed, over the limit
/// such a run is held to (U1235), so a person approves it.
public struct SwipeOverLimit: Equatable, Sendable {
    /// Nil when the engine could not count them.
    public let remove: Int?
    public let limit: Int

    public init(remove: Int?, limit: Int) {
        self.remove = remove
        self.limit = limit
    }
}

/// The swipe facts a paired phone reads as its status line: each phone's
/// answers waiting, the last apply, and why answers wait.
public struct SwipeFacts: Equatable, Sendable {
    /// Answers waiting, by phone.
    public let waiting: [String: Int]
    /// Nil before the first apply.
    public let lastApply: LastApply?
    public let reason: SwipeReason
    /// Every blocker holding them now (U1080); nil from an engine that reads none.
    public var blockers: [SwipeBlocker]? = nil
    /// Set while they wait for removing more than may go unasked (U1235).
    public var overLimit: SwipeOverLimit? = nil
}

/// How the last night pass ended, its fields as `crate sync night --last`
/// prints them.
public struct NightPass: Equatable, Sendable {
    public let outcome: String
    public let line: String
    public let gateRun: String?
    public let passRun: String?
    public let staging: String?
}

/// `crate status`'s `data.summary.glance`, decoded against
/// `tests/schemas/status_glance.v1.json`. The menu is a projection of this
/// and nothing else.
public struct Glance: Equatable, Sendable {
    public let version: Int
    public let attention: Attention
    public let backup: Readable<BackupAges>
    public let rekordbox: Readable<RekordboxState>
    public let jobsRunning: Readable<[RunningJob]>
    public let gates: Readable<[GateItem]>
    /// Nil when no night pass is recorded.
    public let night: Readable<NightPass>?
    public let swipe: Readable<SwipeFacts>
    /// Any key this app does not know that carries an unreadable message,
    /// from a newer engine at the same version, so a source it could not read
    /// is still said rather than dropped.
    public let otherUnreadable: [String: String]
}

/// Why a status envelope's glance could not be read.
public enum GlanceError: Error, Equatable, Sendable {
    /// The glance names a version this app does not read.
    case unsupportedVersion(Int)
    /// A required key is absent; the path names it.
    case missing(String)
    /// A value is not the type the schema gives it.
    case wrongType(path: String, expected: String)

    public var message: String {
        switch self {
        case .unsupportedVersion(let version):
            return "the status glance is version \(version), and this app reads version \(supportedGlanceVersion)"
        case .missing(let path):
            return "the status glance has no \(path)"
        case .wrongType(let path, let expected):
            return "the status glance's \(path) is not \(expected)"
        }
    }
}

extension Glance {
    /// The glance in a `crate status` envelope's data.
    public static func from(envelope: Envelope) throws -> Glance {
        try decode(Field(envelope.data, "data").member("summary").member("glance"))
    }

    /// The glance from its own JSON value, `data.summary.glance`.
    public static func decode(_ value: JSONValue) throws -> Glance {
        try decode(Field(value, "glance"))
    }

    private static func decode(_ glance: Field) throws -> Glance {
        _ = try glance.object()
        // The version first, so a glance of another version is named as one
        // instead of failing on whichever key it moved.
        let version = try glance.member("version").int()
        guard version == supportedGlanceVersion else {
            throw GlanceError.unsupportedVersion(version)
        }
        let nightField = try glance.member("night")
        let night: Readable<NightPass>? =
            try nightField.value.isNull ? nil : nightField.readable(nightPass)
        return Glance(
            version: version,
            attention: Attention(rawValue: try glance.member("attention").string()),
            backup: try glance.member("backup").readable { source in
                BackupAges(
                    files: try portion(source.member("files")),
                    database: try portion(source.member("database")))
            },
            rekordbox: try glance.member("rekordbox").readable { source in
                RekordboxState(rawValue: try source.string())
            },
            jobsRunning: try glance.member("jobs_running").readable { source in
                try source.array().map(job)
            },
            gates: try glance.member("gates").readable { source in
                try source.array().map(gateItem)
            },
            night: night,
            swipe: try glance.member("swipe").readable(swipeFacts),
            otherUnreadable: try otherUnreadable(glance)
        )
    }

    /// The keys a version 1 glance carries.
    static let knownKeys: Set<String> = [
        "version", "attention", "backup", "rekordbox", "jobs_running", "gates", "night", "swipe",
    ]

    private static func otherUnreadable(_ glance: Field) throws -> [String: String] {
        var found: [String: String] = [:]
        for key in try glance.object().keys where !knownKeys.contains(key) {
            if let message = try glance.member(key).unreadableMessage() { found[key] = message }
        }
        return found
    }

    private static func portion(_ field: Field) throws -> BackupPortion {
        BackupPortion(
            state: BackupAgeState(rawValue: try field.member("state").string()),
            ageSeconds: try field.member("age_seconds").optionalInt(),
            completedAt: try field.member("completed_at").optionalString(),
            lastRun: try field.optionalMember("last_run").flatMap { run in
                let figures = BackupFigures(
                    seconds: try run.member("seconds").optionalInt(),
                    sent: try run.member("sent").optionalInt(),
                    sentBytes: try run.member("sent_bytes").optionalInt())
                // None recorded is no figures, as a crate older than them says.
                return figures.seconds == nil && figures.sent == nil && figures.sentBytes == nil ? nil : figures
            },
            changedAt: try field.optionalMember("changed_at")?.optionalString())
    }

    private static func job(_ field: Field) throws -> RunningJob {
        RunningJob(
            jobId: try field.member("job_id").string(),
            verb: try field.member("verb").string(),
            state: try field.member("state").string())
    }

    private static func gateItem(_ field: Field) throws -> GateItem {
        if let message = try field.unreadableMessage() {
            return .unreadable(runId: try field.member("run_id").string(), message: message)
        }
        return .gate(
            WaitingGate(
                runId: try field.member("run_id").string(),
                verb: try field.member("verb").string(),
                gate: try field.member("gate").string(),
                options: try field.member("options").array().map { try $0.string() },
                explicit: try field.member("explicit").optionalBool(),
                writesDatabase: try field.member("writes_database").bool(),
                since: try field.member("since").string(),
                old: try field.member("old").bool(),
                title: try field.optionalMember("title")?.optionalString()))
    }

    private static func swipeFacts(_ field: Field) throws -> SwipeFacts {
        var waiting: [String: Int] = [:]
        let byPhone = try field.member("waiting")
        for phone in try byPhone.object().keys {
            waiting[phone] = try byPhone.member(phone).int()
        }
        let lastField = try field.member("last_apply")
        let lastApply: LastApply? = try lastField.value.isNull ? nil : LastApply(
            at: try lastField.member("at").string(),
            runId: try lastField.member("run_id").string(),
            actor: try lastField.member("actor").string(),
            removed: try lastField.member("removed").int(),
            favourited: try lastField.member("favourited").int(),
            genres: try lastField.member("genres").int(),
            vocals: try lastField.optionalMember("vocals")?.int(),
            energy: try lastField.optionalMember("energy")?.int())
        let blockers = try field.optionalMember("blockers")?.array().map { one in
            SwipeBlocker(code: try one.member("code").string(), known: try one.member("known").bool())
        }
        let overLimit = try field.optionalMember("over_limit").flatMap { over in
            try over.value.isNull ? nil : SwipeOverLimit(
                remove: try over.member("remove").optionalInt(), limit: try over.member("limit").int())
        }
        return SwipeFacts(
            waiting: waiting, lastApply: lastApply,
            reason: SwipeReason(rawValue: try field.member("reason").string()),
            blockers: blockers, overLimit: overLimit)
    }

    private static func nightPass(_ field: Field) throws -> NightPass {
        NightPass(
            outcome: try field.member("outcome").string(),
            line: try field.member("line").string(),
            gateRun: try field.member("gate_run").optionalString(),
            passRun: try field.member("pass_run").optionalString(),
            staging: try field.member("staging").optionalString())
    }
}

/// One value in the glance with the path that reached it, so an error names
/// the key it is about.
private struct Field {
    let value: JSONValue
    let path: String

    init(_ value: JSONValue, _ path: String) {
        self.value = value
        self.path = path
    }

    func object() throws -> [String: JSONValue] {
        guard let members = value.objectValue else {
            throw GlanceError.wrongType(path: path, expected: "an object")
        }
        return members
    }

    /// A required key: absent is malformed, null is a value.
    func member(_ key: String) throws -> Field {
        guard let found = try object()[key] else {
            throw GlanceError.missing("\(path).\(key)")
        }
        return Field(found, "\(path).\(key)")
    }

    /// A key that may be absent, read as nil when it is.
    func optionalMember(_ key: String) throws -> Field? {
        guard let found = try object()[key] else { return nil }
        return Field(found, "\(path).\(key)")
    }

    func string() throws -> String {
        guard let text = value.stringValue else {
            throw GlanceError.wrongType(path: path, expected: "a string")
        }
        return text
    }

    func optionalString() throws -> String? {
        try value.isNull ? nil : string()
    }

    func bool() throws -> Bool {
        guard let flag = value.boolValue else {
            throw GlanceError.wrongType(path: path, expected: "a boolean")
        }
        return flag
    }

    func optionalBool() throws -> Bool? {
        try value.isNull ? nil : bool()
    }

    /// A whole number. JSON numbers arrive as doubles, so one with a fraction,
    /// or past what a double holds exactly, is not an integer.
    func int() throws -> Int {
        guard let number = value.numberValue, number == number.rounded(),
            abs(number) <= 9_007_199_254_740_992
        else {
            throw GlanceError.wrongType(path: path, expected: "an integer")
        }
        return Int(number)
    }

    func optionalInt() throws -> Int? {
        try value.isNull ? nil : int()
    }

    func array() throws -> [Field] {
        guard let elements = value.arrayValue else {
            throw GlanceError.wrongType(path: path, expected: "an array")
        }
        return elements.enumerated().map { Field($0.element, "\(path)[\($0.offset)]") }
    }

    /// The message of an `{"unreadable": "..."}` object, else nil.
    func unreadableMessage() throws -> String? {
        guard let members = value.objectValue, let message = members["unreadable"] else {
            return nil
        }
        guard let text = message.stringValue else {
            throw GlanceError.wrongType(path: "\(path).unreadable", expected: "a string")
        }
        return text
    }

    /// The source's value read by `read`, or its unreadable message.
    func readable<Value: Equatable & Sendable>(_ read: (Field) throws -> Value) throws -> Readable<Value> {
        if let message = try unreadableMessage() { return .unreadable(message) }
        return .value(try read(self))
    }
}
