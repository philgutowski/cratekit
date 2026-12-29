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
    /// Nothing is owed that may be tried yet.
    case none
    /// Start these portions now, in this order.
    case start([BackupPortionName])
    /// These portions are owed and wait for this, in the menu's words.
    case waiting([BackupPortionName], String)
}

/// When an owed portion is tried next (U1243).
public enum BackupNextTry: Equatable, Sendable {
    case now
    case at(Date)
    /// Not until something changes, since a retry cannot settle the refusal.
    case held
}

/// A portion owed, and what its last try came to (U1243).
public struct BackupOwed: Equatable, Sendable {
    /// A backup completed after this settles it.
    public internal(set) var since: Date
    /// Owed only because launch could not read whether it was.
    public internal(set) var doubted = false
    /// The tries that failed since it was last asked for, which set the wait.
    public internal(set) var failures = 0
    /// How the last try ended, nil when none has failed.
    public internal(set) var failure: BackupEnding?
    public internal(set) var next = BackupNextTry.now

    func isDue(_ now: Date) -> Bool {
        switch next {
        case .now: return true
        case .at(let when): return now >= when
        case .held: return false
        }
    }
}

/// Decides when the app backs up on its own (U1102). The database is owed
/// each time rekordbox quits, through the same quit `SwipeWatch` reads, and
/// at launch only when it changed after its last good backup or either time
/// cannot be read (U1243), with the files beside it when their last backup is
/// two days old or more; and the files once a day from the time
/// `BackupSchedule` keeps. Nothing starts while a job, a sync, a review, an
/// apply or rekordbox holds the library, nor on the reading that starts the
/// waiting apply, which goes first.
///
/// A portion stays owed until a backup of it succeeds, the app's own or one a
/// reading shows completed since. One that failed is tried again after a wait
/// that grows, and at once when the library drive comes back (U1243). Nothing
/// here writes; the verb decides everything else.
public struct BackupWatch: Equatable, Sendable {
    /// How old the files may be and still not ride a quit's backup.
    public static let filesFreshSeconds = 2 * 86_400
    /// The waits before the first retry, the second, and every later one.
    public static let waits: [TimeInterval] = [5 * 60, 15 * 60, 60 * 60]

    /// The app's own backup running now.
    private struct Run: Equatable, Sendable {
        let portions: [BackupPortionName]
        let started: Date
    }

    /// Whether rekordbox closing owes a database backup.
    public private(set) var armed = false
    /// What is owed, by portion.
    public private(set) var owed: [BackupPortionName: BackupOwed] = [:]
    /// Whether launch has been asked if the database needs a backup.
    private var launched = false
    /// The scheduled slot last read, the one the files were last owed for, and
    /// the one they were last read as done for.
    private var slotRead: Date?
    private var slotOwed: Date?
    private var slotDone: Date?
    private var run: Run?
    /// Whether the last reading could not read the backup record, which lives
    /// on the library drive, and when it last could again.
    private var driveAway = false
    private var driveBackAt: Date?

    public init() {}

    /// The step `glance`, a reading that succeeded, asks for. `holds` are the
    /// app's own runs; `applyDue` is whether this reading starts the waiting
    /// apply; `filesAt` is the scheduled time. A `.start` is a run under way
    /// until `ended` or `abandoned` says otherwise.
    public mutating func read(
        _ glance: Glance, holds: BackupHolds, applyDue: Bool, now: Date, filesAt: String,
        calendar: Calendar = .current
    ) -> BackupWatchStep {
        readDrive(glance, now: now)
        readRekordbox(glance, now: now)
        readSlot(glance, slot: BackupSchedule.lastSlot(filesAt, now: now, calendar: calendar), now: now)
        settle(glance)
        let due = BackupPortionName.allCases.filter { owed[$0]?.isDue(now) == true && !isRunning($0) }
        guard !due.isEmpty else { return .none }
        if run != nil { return .waiting(due, BackupAvailability.backingUp) }
        if applyDue { return .waiting(due, BackupAvailability.applyHeld) }
        switch BackupAvailability.of(glance: glance, holds: holds) {
        case .available:
            run = Run(portions: due, started: now)
            return .start(due)
        case .unavailable(let why):
            return .waiting(due, why)
        }
    }

    /// A backup of `portions` a person started, so nothing starts beside it
    /// and a failure of it is tried again as one of the app's own is.
    public mutating func started(_ portions: [BackupPortionName], at now: Date) {
        run = Run(portions: portions, started: now)
    }

    /// The run a `.start` asked for never began, so all it named stays owed.
    public mutating func abandoned() { run = nil }

    /// How each portion of the run under way ended. A success clears it and
    /// anything else leaves it owed; one asked for again during the run (a
    /// quit, a new day's time) stays owed at once whatever the run came to.
    public mutating func ended(_ endings: [BackupPortionName: BackupEnding], now: Date) {
        guard let ran = run else { return }
        run = nil
        for portion in ran.portions {
            guard let ending = endings[portion] else { continue }
            var one = owed[portion] ?? BackupOwed(since: ran.started)
            let askedAgain = one.since > ran.started
            if case .backedUp = ending {
                one.failure = nil
                owed[portion] = askedAgain ? one : nil
                continue
            }
            one.failure = ending
            if !askedAgain {
                one.failures += 1
                one.next = next(after: ending, failures: one.failures, started: ran.started, now: now)
            }
            owed[portion] = one
        }
    }

    private func next(after ending: BackupEnding, failures: Int, started: Date, now: Date) -> BackupNextTry {
        let later = BackupNextTry.at(now.addingTimeInterval(Self.waits[min(failures, Self.waits.count) - 1]))
        // The drive came back while the run was failing for want of it.
        let back = driveBackAt.map { $0 > started } ?? false
        switch ending.retry {
        case .later: return later
        case .driveBack: return back ? .now : later
        case .settled: return back ? .now : .held
        }
    }

    // MARK: what a reading owes

    /// A drive back ends the wait of every portion that failed for want of it,
    /// or that was refused for something only a change can settle.
    private mutating func readDrive(_ glance: Glance, now: Date) {
        guard case .value = glance.backup else {
            driveAway = true
            return
        }
        guard driveAway else { return }
        driveAway = false
        driveBackAt = now
        for (portion, one) in owed where one.failure.map({ $0.retry != .later }) ?? false {
            owed[portion]?.next = .now
        }
    }

    private mutating func readRekordbox(_ glance: Glance, now: Date) {
        switch glance.rekordbox {
        case .value(.open):
            // Its quit owes one, so launch has nothing left to ask.
            armed = true
            launched = true
        case .value(.closed):
            if armed {
                armed = false
                oweDatabase(glance, now: now, doubted: false)
            } else if !launched {
                switch Self.standing(glance) {
                case .backedUp: break
                case .changed: oweDatabase(glance, now: now, doubted: false)
                case .unread: oweDatabase(glance, now: now, doubted: true)
                }
            }
            launched = true
        default:
            break
        }
    }

    /// The database, and the files beside it when theirs are two days old.
    private mutating func oweDatabase(_ glance: Glance, now: Date, doubted: Bool) {
        owe(.database, since: now, doubted: doubted)
        let fresh = TimeInterval(Self.filesFreshSeconds)
        if !Self.filesDone(glance, since: fresh) { owe(.files, since: now.addingTimeInterval(-fresh)) }
    }

    /// The files, once for each day's slot they are not read as done for. A
    /// new slot is also a change that ends what a refusal held.
    private mutating func readSlot(_ glance: Glance, slot: Date?, now: Date) {
        guard let slot else { return }
        if let slotRead, slotRead != slot {
            for (portion, one) in owed where one.next == .held { owed[portion]?.next = .now }
        }
        slotRead = slot
        if Self.filesDone(glance, since: now.timeIntervalSince(slot)) {
            slotDone = slot
            return
        }
        // Read as done for this slot before the drive went away.
        if driveAway && slotDone == slot { return }
        guard slotOwed != slot else { return }
        slotOwed = slot
        owe(.files, since: slot)
    }

    /// Ask for `portion` now, ending any wait it was in.
    private mutating func owe(_ portion: BackupPortionName, since: Date, doubted: Bool = false) {
        let held = owed[portion]
        owed[portion] = BackupOwed(
            since: held.map { max($0.since, since) } ?? since,
            doubted: doubted && (held?.doubted ?? true), failure: held?.failure)
    }

    /// Clear what a completed backup the glance shows has settled, and a doubt
    /// from launch once both times are read and the backup is the later. A
    /// portion running now waits for its own ending.
    private mutating func settle(_ glance: Glance) {
        guard case .value(let ages) = glance.backup else { return }
        for (portion, one) in owed where !isRunning(portion) {
            let made = Self.completed(portion == .files ? ages.files : ages.database)
            if let made, made > one.since { owed[portion] = nil }
        }
        if owed[.database]?.doubted == true, !isRunning(.database), Self.standing(glance) == .backedUp {
            owed[.database] = nil
        }
    }

    /// Whether the run under way is this portion's and it was not asked again since.
    private func isRunning(_ portion: BackupPortionName) -> Bool {
        guard let run, run.portions.contains(portion) else { return false }
        return (owed[portion]?.since ?? run.started) <= run.started
    }

    // MARK: what the glance says

    /// How the database stands against its last good backup.
    enum Standing: Equatable {
        case backedUp
        case changed
        case unread
    }

    /// `backedUp` only when both times were read and the backup completed in a
    /// later second than the database's last change; never on a doubt.
    static func standing(_ glance: Glance) -> Standing {
        guard case .value(let ages) = glance.backup else { return .unread }
        if ages.database.state == .neverRecorded { return .changed }
        guard let made = completed(ages.database), let changed = instant(ages.database.changedAt) else {
            return .unread
        }
        return changed < made ? .backedUp : .changed
    }

    /// When a portion's last backup completed, nil unless its age is one that
    /// can be believed.
    static func completed(_ portion: BackupPortion) -> Date? {
        guard portion.state == .known, let age = portion.ageSeconds, age >= 0 else { return nil }
        return instant(portion.completedAt)
    }

    private static func instant(_ said: String?) -> Date? {
        said.flatMap { ISO8601DateFormatter().date(from: $0) }
    }

    /// Whether the glance read the files portion as completed under `seconds`
    /// ago; an age it could not read is not done.
    static func filesDone(_ glance: Glance, since seconds: TimeInterval) -> Bool {
        guard case .value(let ages) = glance.backup, ages.files.state == .known,
              let age = ages.files.ageSeconds, age >= 0 else { return false }
        return TimeInterval(age) < seconds
    }

    // MARK: what the Library section says

    /// Every portion owed after `step`: what it waits for, or how its last try
    /// ended and when the next is (U1243). One running now is left out.
    public func lines(after step: BackupWatchStep, calendar: Calendar = .current) -> [MenuLine] {
        var held: [BackupPortionName] = []
        var why = ""
        if case .waiting(let portions, let words) = step { (held, why) = (portions, words) }
        var made: [MenuLine] = []
        let untried = held.filter { owed[$0]?.failure == nil }
        if !untried.isEmpty {
            made.append(MenuLine(.item, "A backup of \(BackupPortionName.said(untried)) is owed: \(why)"))
        }
        for group in failed() {
            guard let one = owed[group[0]], let ending = one.failure else { continue }
            made.append(MenuLine(.item, "A backup of \(BackupPortionName.said(group)) is owed, since the last one did not finish"))
            // One found under way is said while the glance still shows it.
            if ending != .underWay { made += ending.lines }
            made.append(MenuLine(.item, nextWords(one, held: held.contains(group[0]) ? why : nil,
                                                  database: group == [.database], calendar: calendar)))
        }
        return made
    }

    /// The portions whose last try failed, those that stand alike together.
    private func failed() -> [[BackupPortionName]] {
        let all = BackupPortionName.allCases.filter { owed[$0]?.failure != nil && !isRunning($0) }
        if all.count == 2, let first = owed[all[0]], let second = owed[all[1]],
           first.failure == second.failure, first.next == second.next {
            return [all]
        }
        return all.map { [$0] }
    }

    private func nextWords(_ one: BackupOwed, held why: String?, database: Bool, calendar: Calendar) -> String {
        if let why { return "Next try once this clears: \(why)" }
        switch one.next {
        case .now:
            return "Next try at the next status reading"
        case .held:
            return "Not tried again by itself until something changes. Once it is settled, use Back up now"
        case .at(let when):
            let clock = DateFormatter()
            clock.locale = Locale(identifier: "en_US_POSIX")
            clock.timeZone = calendar.timeZone
            clock.dateFormat = "HH:mm"
            var said = "Next try after \(clock.string(from: when))"
            if one.failure?.retry == .driveBack { said += ", or once the library drive is back" }
            if database { said += ", or when rekordbox next quits" }
            return said
        }
    }
}
