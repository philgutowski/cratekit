import Foundation

/// A portion `crate backup run --only` names (U1102).
public enum BackupPortionName: String, Equatable, Sendable, CaseIterable {
    case database
    case files

    /// The words the menu says it in.
    public var words: String {
        switch self {
        case .database: return "the database"
        case .files: return "the files"
        }
    }

    /// The portions in words, in the order they run.
    public static func said(_ portions: [BackupPortionName]) -> String {
        if portions.isEmpty || Set(portions) == Set(allCases) { return "the files and the database" }
        return portions.map(\.words).joined(separator: " and ")
    }
}

/// The time each day the app backs the files up (U1102), kept in the app's
/// own settings and changed from the Schedule section.
public enum BackupSchedule {
    /// The settings key the time is kept under.
    public static let key = "cratekit.backup.filesAt"
    /// After the night pass's default 03:17, so the two do not meet.
    public static let defaultTime = "05:47"
    /// The slots offered.
    public static let slots = ["01:47", "05:47", "09:47", "13:47", "22:47"]

    /// The time kept in `defaults`, or the default when none or one that is
    /// not a time is kept.
    public static func time(_ defaults: UserDefaults = .standard) -> String {
        defaults.string(forKey: key).flatMap(ScheduleVerbs.time) ?? defaultTime
    }

    /// The latest instant at `time` local time that is not after `now`.
    public static func lastSlot(_ time: String, now: Date, calendar: Calendar = .current) -> Date? {
        guard let checked = ScheduleVerbs.time(time) else { return nil }
        let parts = checked.split(separator: ":").compactMap { Int($0) }
        guard parts.count == 2,
              let today = calendar.date(bySettingHour: parts[0], minute: parts[1], second: 0, of: now)
        else { return nil }
        if today <= now { return today }
        return calendar.date(byAdding: .day, value: -1, to: today)
    }
}

/// What one reading asks of the app's own backups.
public enum BackupWatchStep: Equatable, Sendable {
    /// Nothing is owed.
    case none
    /// Start these portions now, in this order.
    case start([BackupPortionName])
    /// These portions are owed and wait for this, in the menu's words.
    case waiting([BackupPortionName], String)
}

/// Decides when the app backs up on its own (U1102): the database each time
/// rekordbox quits, through the same quit `SwipeWatch` reads, armed at
/// launch and again each time rekordbox is seen open, with the files beside
/// it when their last backup is two days old or more; and the files once a
/// day from the time `BackupSchedule` keeps. Nothing starts while a job, a
/// sync, a review, an apply or rekordbox holds the library, nor on the
/// reading that starts the waiting apply, which goes first. A run rekordbox
/// stopped is owed again at the next quit. Nothing here writes; the verb
/// decides everything else.
public struct BackupWatch: Equatable, Sendable {
    /// How old the files may be and still not ride a quit's backup.
    public static let filesFreshSeconds = 2 * 86_400

    /// Whether rekordbox closing owes a database backup.
    public private(set) var armed = true
    /// Whether a database backup is owed.
    public private(set) var owedDatabase = false
    /// The scheduled slot the files were last started for.
    public private(set) var filesStartedFor: Date?

    public init() {}

    /// The step `glance`, a reading that succeeded, asks for. `holds` are the
    /// app's own runs; `applyDue` is whether this reading starts the waiting
    /// apply; `filesAt` is the scheduled time.
    public mutating func read(
        _ glance: Glance, holds: BackupHolds, applyDue: Bool, now: Date, filesAt: String,
        calendar: Calendar = .current
    ) -> BackupWatchStep {
        switch glance.rekordbox {
        case .value(.open):
            armed = true
        case .value(.closed):
            if armed {
                armed = false
                owedDatabase = true
            }
        default:
            break
        }
        let slot = BackupSchedule.lastSlot(filesAt, now: now, calendar: calendar)
        let scheduled = slot.map { slot in
            filesStartedFor != slot && !Self.filesDone(glance, since: now.timeIntervalSince(slot))
        } ?? false
        var portions: [BackupPortionName] = []
        if owedDatabase { portions.append(.database) }
        if scheduled || (owedDatabase && !Self.filesDone(glance, since: TimeInterval(Self.filesFreshSeconds))) {
            portions.append(.files)
        }
        guard !portions.isEmpty else { return .none }
        if applyDue { return .waiting(portions, BackupAvailability.applyHeld) }
        switch BackupAvailability.of(glance: glance, holds: holds) {
        case .available:
            if portions.contains(.database) { owedDatabase = false }
            if portions.contains(.files) { filesStartedFor = slot }
            return .start(portions)
        case .unavailable(let why):
            return .waiting(portions, why)
        }
    }

    /// Whether the glance read the files portion as completed under `seconds`
    /// ago; an age it could not read is not done.
    static func filesDone(_ glance: Glance, since seconds: TimeInterval) -> Bool {
        guard case .value(let ages) = glance.backup, ages.files.state == .known,
              let age = ages.files.ageSeconds, age >= 0 else { return false }
        return TimeInterval(age) < seconds
    }
}
