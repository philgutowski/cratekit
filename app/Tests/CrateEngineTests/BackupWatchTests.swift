import Foundation
import XCTest

@testable import CrateEngine

/// The app's own backups (U1102): the database when rekordbox quits, the files
/// beside it when two days old, the files once a day from their time, and
/// nothing while the library is held or the apply goes first. At launch the
/// database only when it changed since its last good backup, and a portion that
/// failed tried again until a success (U1243).
final class BackupWatchTests: XCTestCase {
    private var calendar: Calendar {
        var made = Calendar(identifier: .gregorian)
        made.timeZone = TimeZone(identifier: "UTC")!
        return made
    }

    /// 2025-11-25 12:00 UTC.
    private let noon = StatusTests.noon

    /// A reading at `at` (noon unless given): each portion's age, and how long
    /// before noon the database last changed, two hours unless given, an hour
    /// before its backup. `older` is a crate that does not say when, and `backup`
    /// replaces the whole backup key.
    private func glance(
        rekordbox: String = "\"closed\"", jobs: String = "[]", filesAge: Int = 3600,
        databaseAge: Int = 3600, changedAgo: Int? = 7200, databaseState: String = "known",
        older: Bool = false, backup: String? = nil, at: Date? = nil
    ) throws -> Glance {
        let now = at ?? noon
        func made(_ age: Int) -> String {
            "\"age_seconds\": \(age), \"completed_at\": \"\(said(now.addingTimeInterval(-TimeInterval(age))))\""
        }
        let changed = changedAgo.map { "\"\(said(noon.addingTimeInterval(-TimeInterval($0))))\"" } ?? "null"
        let when = older ? "" : ", \"changed_at\": \(changed)"
        return try StatusTests.glance([
            "rekordbox": rekordbox,
            "jobs_running": jobs,
            "backup": backup ?? """
                {"files": {"state": "known", \(made(filesAge))},
                 "database": {"state": "\(databaseState)", \(made(databaseAge))\(when)}}
                """,
        ])
    }

    private func said(_ date: Date) -> String {
        ISO8601DateFormatter().string(from: date).replacingOccurrences(of: "Z", with: "+00:00")
    }

    /// What a drive that is away reads as.
    private let away = "{\"unreadable\": \"the volume is not there\"}"
    private let open = "\"open\""
    private let minute: TimeInterval = 60

    private let dropped = BackupEnding.failed("the internet dropped")
    private let driveGone = BackupEnding.refused(words: "The drive is away.", message: "no root", retry: .driveBack)
    private let unproven = BackupEnding.refused(words: "No library was found.", message: "unproven", retry: .settled)

    /// A watch past its launch over a database already backed up, whose quit
    /// at noon started a database backup that ended as `ending` a minute later.
    private func quit(ending: BackupEnding) throws -> BackupWatch {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
        watch.ended([.database: ending], now: noon.addingTimeInterval(minute))
        return watch
    }

    private func texts(_ watch: BackupWatch, _ step: BackupWatchStep = .none) -> [String] {
        watch.lines(after: step, calendar: calendar).map(\.text)
    }

    private func read(
        _ watch: inout BackupWatch, _ glance: Glance, holds: BackupHolds = BackupHolds(),
        applyDue: Bool = false, at: Date? = nil, filesAt: String = "05:47"
    ) -> BackupWatchStep {
        watch.read(glance, holds: holds, applyDue: applyDue, now: at ?? noon, filesAt: filesAt, calendar: calendar)
    }

    func testAQuitStartsTheDatabaseBackupOnce() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(rekordbox: "\"open\"")), .none)
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
        XCTAssertEqual(read(&watch, try glance()), .none, "a second reading started a second backup")
        watch.ended([.database: .backedUp([])], now: noon)
        XCTAssertEqual(read(&watch, try glance()), .none, "a backup that succeeded was owed again")
        // Seen open again, the next quit owes another.
        XCTAssertEqual(read(&watch, try glance(rekordbox: "\"open\"")), .none)
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testTheFilesRideAQuitWhenTwoDaysOld() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        let stale = try glance(filesAge: BackupWatch.filesFreshSeconds)
        XCTAssertEqual(read(&watch, stale), .start([.database, .files]))
    }

    func testTheSwipeApplyGoesFirstAndTheBackupStaysOwed() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        XCTAssertEqual(read(&watch, try glance(), applyDue: true), .waiting([.database], BackupAvailability.applyHeld))
        guard case .waiting = read(&watch, try glance(), holds: BackupHolds(applying: true)) else {
            return XCTFail("the backup started while the apply ran")
        }
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testAJobRunningHoldsTheBackupAndSaysSo() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        let busy = try glance(jobs: "[{\"job_id\": \"job-1\", \"verb\": \"sync.land\", \"state\": \"running\"}]")
        XCTAssertEqual(read(&watch, busy), .waiting([.database], "Waiting for a job to finish"))
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testAnUnreadableRekordboxStartsNothing() throws {
        var watch = BackupWatch()
        let unread = try glance(rekordbox: "{\"unreadable\": \"the scan failed\"}")
        if case .start = read(&watch, unread) { XCTFail("a backup started over an unread scan") }
    }

    func testTheFilesRunOnceADayFromTheirTimeWhileRekordboxIsOpen() throws {
        var watch = BackupWatch()
        // Opened, so the launch's quit is not owed; the files' last run is a day old.
        let open = try glance(rekordbox: "\"open\"", filesAge: 86_400)
        guard case .waiting([.files], _) = read(&watch, open) else {
            return XCTFail("the scheduled files ran beside an open rekordbox")
        }
        // At 13:47, the last slot is yesterday's, and files done since owe nothing.
        var later = BackupWatch()
        XCTAssertEqual(read(&later, try glance(rekordbox: "\"open\"", filesAge: 72_000), filesAt: "13:47"), .none,
                       "files done after yesterday's slot were owed again before today's")
    }

    func testTheScheduledFilesStartOnceForTheirSlot() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance())
        let old = try glance(filesAge: 86_400)
        XCTAssertEqual(read(&watch, old), .start([.files]))
        XCTAssertEqual(read(&watch, old), .none, "the same slot started the files twice")
        watch.ended([.files: .backedUp([])], now: noon)
        XCTAssertEqual(read(&watch, old), .none, "a reading from before the run ended owed the files again")
        // The next day's slot owes them again.
        let tomorrow = noon.addingTimeInterval(86_400)
        XCTAssertEqual(read(&watch, try glance(filesAge: 86_400, at: tomorrow), at: tomorrow), .start([.files]))
    }

    // MARK: the launch (U1243)

    func testALaunchOverADatabaseAlreadyBackedUpStartsNothing() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance()), .none)
        XCTAssertTrue(watch.owed.isEmpty)
        // A change after launch, a write of the app's own, is not a launch's to ask about.
        XCTAssertEqual(read(&watch, try glance(changedAgo: 60)), .none)
    }

    func testALaunchOverADatabaseChangedSinceItsBackupStartsOne() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(changedAgo: 3599)), .start([.database]))
        // In the same second, which came first is not known.
        var same = BackupWatch()
        XCTAssertEqual(read(&same, try glance(changedAgo: 3600)), .start([.database]))
    }

    func testALaunchThatCannotReadATimeOwesABackup() throws {
        let unread = [
            "no change time": try glance(changedAgo: nil),
            "an older crate": try glance(older: true),
            "never recorded": try glance(databaseState: "never-recorded"),
            "ahead of now": try glance(databaseState: "recorded-in-the-future"),
            "a state not known": try glance(databaseState: "guessed"),
            "an age before now": try glance(databaseAge: -60),
            "no record": try glance(backup: away),
        ]
        for (what, reading) in unread {
            var watch = BackupWatch()
            guard case .start(let portions) = read(&watch, reading) else {
                XCTFail("a launch with \(what) started nothing")
                continue
            }
            XCTAssertEqual(portions.first, .database, what)
        }
    }

    func testALaunchWithRekordboxOpenWaitsForItsQuit() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(rekordbox: open, changedAgo: 60)), .none)
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testALaunchAsksOnceTheScanCanSayRekordboxIsClosed() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(rekordbox: "\"unknown\"", changedAgo: 60)), .none)
        XCTAssertEqual(read(&watch, try glance(changedAgo: 60)), .start([.database]))
    }

    func testALaunchsDoubtEndsOnceBothTimesAreReadAndTheBackupIsLater() throws {
        // At login the drive is not there yet: the run fails, then it mounts.
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(backup: away)), .start([.database, .files]))
        watch.ended([.database: driveGone, .files: driveGone], now: noon)
        XCTAssertEqual(read(&watch, try glance()), .none, "a database already backed up was uploaded again")
        XCTAssertTrue(watch.owed.isEmpty)
        // Changed since its backup, it is no doubt but a backup owed.
        var changed = BackupWatch()
        _ = read(&changed, try glance(backup: away))
        changed.ended([.database: driveGone, .files: driveGone], now: noon)
        XCTAssertEqual(read(&changed, try glance(changedAgo: 60)), .start([.database]))
    }

    func testALaunchDuringABackupStartsNoSecondOnce() throws {
        // Begun two minutes before the app opened, it is dated by its start.
        let job = "[{\"job_id\": \"job-1\", \"verb\": \"backup.run\", \"state\": \"running\"}]"
        var watch = BackupWatch()
        let during = try glance(jobs: job, changedAgo: 600)
        XCTAssertEqual(read(&watch, during), .waiting([.database], BackupAvailability.backingUp))
        XCTAssertEqual(read(&watch, try glance(databaseAge: 120, changedAgo: 600)), .none)
        XCTAssertTrue(watch.owed.isEmpty)
    }

    // MARK: a run that failed (U1243)

    func testAFailedRunIsOwedAndWaitsLongerEachTime() throws {
        var watch = try quit(ending: dropped)
        var failedAt = noon.addingTimeInterval(minute)
        for wait in [5, 15, 60, 60] {
            let due = failedAt.addingTimeInterval(TimeInterval(wait) * minute)
            XCTAssertEqual(read(&watch, try glance(), at: due.addingTimeInterval(-1)), .none, "\(wait)")
            XCTAssertEqual(read(&watch, try glance(), at: due), .start([.database]), "\(wait)")
            watch.ended([.database: dropped], now: due)
            failedAt = due
        }
        XCTAssertEqual(read(&watch, try glance(), at: failedAt.addingTimeInterval(60 * minute)), .start([.database]))
        watch.ended([.database: .backedUp([])], now: failedAt)
        XCTAssertTrue(watch.owed.isEmpty, "a success did not clear it")
        XCTAssertEqual(texts(watch), [])
    }

    func testAFailedScheduledFilesRunIsTriedAgainTheSameDay() throws {
        var watch = BackupWatch()
        let old = try glance(filesAge: 86_400)
        XCTAssertEqual(read(&watch, old), .start([.files]))
        watch.ended([.files: dropped], now: noon)
        XCTAssertEqual(read(&watch, old), .none)
        XCTAssertEqual(read(&watch, old, at: noon.addingTimeInterval(5 * minute)), .start([.files]))
    }

    func testOnlyThePortionThatFailedIsOwed() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        let stale = try glance(filesAge: BackupWatch.filesFreshSeconds)
        XCTAssertEqual(read(&watch, stale), .start([.database, .files]))
        watch.ended([.database: .backedUp([]), .files: dropped], now: noon)
        XCTAssertEqual(Array(watch.owed.keys), [.files])
    }

    func testADriveThatComesBackEndsTheWaitAtOnce() throws {
        for ending in [driveGone, unproven] {
            var watch = try quit(ending: ending)
            let soon = noon.addingTimeInterval(2 * minute)
            XCTAssertEqual(read(&watch, try glance(), at: soon), .none)
            XCTAssertEqual(read(&watch, try glance(backup: away), at: soon), .none)
            XCTAssertEqual(read(&watch, try glance(), at: soon), .start([.database]))
        }
        // The internet does not come back with the drive.
        var other = try quit(ending: dropped)
        let soon = noon.addingTimeInterval(2 * minute)
        _ = read(&other, try glance(backup: away), at: soon)
        XCTAssertEqual(read(&other, try glance(), at: soon), .none)
    }

    func testADriveBackWhileTheRunWasFailingIsTriedAtOnce() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        guard case .start = read(&watch, try glance(backup: away)) else { return XCTFail("the quit owed nothing") }
        let back = noon.addingTimeInterval(10)
        _ = read(&watch, try glance(), at: back)
        watch.ended([.database: driveGone, .files: .backedUp([])], now: back)
        XCTAssertEqual(read(&watch, try glance(), at: back), .start([.database]))
        // Still refused with the drive there, it waits its turn.
        watch.ended([.database: driveGone], now: back)
        XCTAssertEqual(read(&watch, try glance(), at: back), .none)
    }

    func testARefusalARetryCannotSettleIsSaidAndNotTriedAgain() throws {
        var watch = try quit(ending: unproven)
        // Until the day's files time, a change that asks again.
        for hours in [1.0, 5, 17] {
            let at = noon.addingTimeInterval(hours * 3600)
            let reading = try glance(databaseAge: Int(hours * 3600) + 3600, at: at)
            XCTAssertEqual(read(&watch, reading, at: at), .none, "\(hours)")
        }
        XCTAssertEqual(texts(watch), [
            "A backup of the database is owed, since the last one did not finish",
            "Not backed up: No library was found.", "unproven",
            "Not tried again by itself until something changes. Once it is settled, use Back up now",
        ])
        let nextDay = noon.addingTimeInterval(18 * 3600)
        let morning = try glance(filesAge: 60, databaseAge: 19 * 3600, at: nextDay)
        XCTAssertEqual(read(&watch, morning, at: nextDay), .start([.database]))
    }

    func testAQuitEndsAnyWait() throws {
        for ending in [dropped, unproven] {
            var watch = try quit(ending: ending)
            let soon = noon.addingTimeInterval(2 * minute)
            _ = read(&watch, try glance(rekordbox: open), at: soon)
            XCTAssertEqual(read(&watch, try glance(), at: soon), .start([.database]))
        }
    }

    func testAQuitStartsTheWaitsAgainFromTheFirst() throws {
        var watch = try quit(ending: dropped)
        let second = noon.addingTimeInterval(6 * minute)
        XCTAssertEqual(read(&watch, try glance(), at: second), .start([.database]))
        watch.ended([.database: dropped], now: second)
        _ = read(&watch, try glance(rekordbox: open), at: second)
        XCTAssertEqual(read(&watch, try glance(), at: second), .start([.database]))
        watch.ended([.database: dropped], now: second)
        XCTAssertEqual(read(&watch, try glance(), at: second.addingTimeInterval(5 * minute)), .start([.database]))
    }

    func testAQuitWithTheDriveAwayKeepsTheDaysFilesOwed() throws {
        // The files of 05:47 owed, then a quit that cannot read their age: a
        // backup from yesterday settles the quit's ask and not the day's.
        var watch = BackupWatch()
        let busy = BackupHolds(syncRunning: true)
        _ = read(&watch, try glance(rekordbox: open, filesAge: 86_400), holds: busy)
        _ = read(&watch, try glance(backup: away), holds: busy)
        XCTAssertEqual(read(&watch, try glance(filesAge: 86_400)), .start([.database, .files]))
    }

    func testAClockSetBackNeitherRepeatsASuccessNorPutsOffARetry() throws {
        let back = noon.addingTimeInterval(-3600)
        let reading = try glance(filesAge: 60, databaseAge: 3600, at: back)
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        _ = read(&watch, try glance(), holds: BackupHolds(syncRunning: true))
        XCTAssertEqual(read(&watch, reading, at: back), .start([.database]))
        watch.ended([.database: .backedUp([])], now: back)
        XCTAssertEqual(read(&watch, reading, at: back), .none, "a success was asked for again")
        var failed = try quit(ending: dropped)
        XCTAssertEqual(read(&failed, reading, at: back), .start([.database]))
    }

    func testARunStoppedByRekordboxOpeningIsOwedAtTheNextQuit() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
        // Opened and quit again before the stopped run has said so.
        let soon = noon.addingTimeInterval(30)
        XCTAssertEqual(read(&watch, try glance(rekordbox: open), at: soon), .none)
        XCTAssertEqual(read(&watch, try glance(), at: soon), .waiting([.database], BackupAvailability.backingUp))
        watch.ended([.database: .refused(words: "rekordbox is running.", message: "stopped")], now: soon)
        XCTAssertEqual(read(&watch, try glance(), at: soon), .start([.database]))
        // The second run answers the second quit, and is not asked for twice.
        XCTAssertEqual(read(&watch, try glance(), at: soon), .none)
        watch.ended([.database: .backedUp([])], now: soon)
        XCTAssertEqual(read(&watch, try glance(), at: soon), .none)
        XCTAssertNil(watch.owed[.database])
    }

    func testARetryNeverStartsWhileRekordboxRunsOrAnotherRunGoes() throws {
        var watch = try quit(ending: dropped)
        let due = noon.addingTimeInterval(10 * minute)
        let job = "[{\"job_id\": \"job-1\", \"verb\": \"backup.run\", \"state\": \"running\"}]"
        let holding: [(Glance, BackupHolds, Bool)] = [
            (try glance(jobs: job), BackupHolds(), false),
            (try glance(rekordbox: "\"unknown\""), BackupHolds(), false),
            (try glance(), BackupHolds(backingUp: true), false),
            (try glance(), BackupHolds(syncRunning: true), false),
            (try glance(), BackupHolds(), true),
        ]
        for (reading, holds, applyDue) in holding {
            guard case .waiting([.database], _) = read(&watch, reading, holds: holds, applyDue: applyDue, at: due) else {
                return XCTFail("a retry was not held")
            }
        }
        let held = read(&watch, try glance(rekordbox: open), at: due)
        XCTAssertEqual(held, .waiting([.database], "Quit rekordbox to back up"))
        XCTAssertEqual(texts(watch, held).last, "Next try once this clears: Quit rekordbox to back up")
        XCTAssertEqual(read(&watch, try glance(), at: due), .start([.database]))
    }

    func testTheScheduledFilesAndARetryNeverStartTwoRuns() throws {
        var watch = try quit(ending: dropped)
        // The next day's files time comes while the database waits: one run of both.
        let nextDay = noon.addingTimeInterval(86_400)
        let old = try glance(filesAge: 86_400, databaseAge: 90_000, at: nextDay)
        XCTAssertEqual(read(&watch, old, at: nextDay), .start([.database, .files]))
        XCTAssertEqual(read(&watch, old, at: nextDay), .none, "a second run started beside the first")
        // And one a person started holds both off, whatever the glance says yet.
        var clicked = try quit(ending: dropped)
        clicked.started(BackupPortionName.allCases, at: nextDay)
        XCTAssertEqual(read(&clicked, try glance(databaseAge: 90_000, at: nextDay), at: nextDay), .none)
    }

    func testABackUpNowThatFailsIsTriedAgainAndOneThatSucceedsClearsAll() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance()), .none)
        watch.started(BackupPortionName.allCases, at: noon)
        watch.ended([.database: dropped, .files: dropped], now: noon)
        XCTAssertEqual(texts(watch), [
            "A backup of the files and the database is owed, since the last one did not finish",
            "Not backed up: the internet dropped", "Next try after 12:05",
        ])
        let due = noon.addingTimeInterval(5 * minute)
        XCTAssertEqual(read(&watch, try glance(), at: due), .start([.database, .files]))
        watch.ended([.database: dropped, .files: dropped], now: due)
        watch.started(BackupPortionName.allCases, at: due)
        watch.ended([.database: .backedUp([]), .files: .backedUp([])], now: due)
        XCTAssertTrue(watch.owed.isEmpty)
    }

    func testABackupMadeElsewhereSinceSettlesIt() throws {
        var watch = try quit(ending: dropped)
        let due = noon.addingTimeInterval(30 * minute)
        // Completed before the quit, it settles nothing; after it, it does.
        XCTAssertEqual(read(&watch, try glance(databaseAge: 31 * 60, at: due), at: noon.addingTimeInterval(2 * minute)), .none)
        XCTAssertFalse(watch.owed.isEmpty)
        XCTAssertEqual(read(&watch, try glance(databaseAge: 60, at: due), at: due), .none)
        XCTAssertTrue(watch.owed.isEmpty)
    }

    func testARunThatNeverBeganStaysOwed() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(changedAgo: 60)), .start([.database]))
        watch.abandoned()
        XCTAssertEqual(read(&watch, try glance(changedAgo: 60)), .start([.database]))
    }

    func testADriveEjectedAfterTheDaysFilesOwesThemNothing() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance()), .none)
        XCTAssertEqual(read(&watch, try glance(backup: away)), .none, "files read as done were owed again")
    }

    // MARK: what the Library section says (U1243)

    func testTheLinesSayWhichPortionWhyAndWhen() throws {
        XCTAssertEqual(texts(try quit(ending: dropped)), [
            "A backup of the database is owed, since the last one did not finish",
            "Not backed up: the internet dropped",
            "Next try after 12:06, or when rekordbox next quits",
        ])
        var files = BackupWatch()
        _ = read(&files, try glance(filesAge: 86_400))
        files.ended([.files: driveGone], now: noon)
        XCTAssertEqual(texts(files), [
            "A backup of the files is owed, since the last one did not finish",
            "Not backed up: The drive is away.", "no root",
            "Next try after 12:05, or once the library drive is back",
        ])
    }

    func testAPortionNotYetTriedSaysWhatItWaitsFor() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance(rekordbox: open))
        let step = read(&watch, try glance(), holds: BackupHolds(syncRunning: true))
        XCTAssertEqual(texts(watch, step), ["A backup of the database is owed: Waiting for the sync pass to finish"])
        // Running, it is said by the running line alone.
        let started = read(&watch, try glance())
        XCTAssertEqual(started, .start([.database]))
        XCTAssertEqual(texts(watch, started), [])
    }

    func testTheLastSlotIsTodaysOnceItsTimeHasCome() {
        let slot = BackupSchedule.lastSlot("05:47", now: noon, calendar: calendar)
        XCTAssertEqual(slot, calendar.date(bySettingHour: 5, minute: 47, second: 0, of: noon))
        let before = BackupSchedule.lastSlot("13:47", now: noon, calendar: calendar)
        XCTAssertEqual(before, calendar.date(byAdding: .day, value: -1, to: calendar.date(
            bySettingHour: 13, minute: 47, second: 0, of: noon)!))
        XCTAssertNil(BackupSchedule.lastSlot("25:00", now: noon, calendar: calendar))
    }

    func testAPortionAloneIsQueuedByName() {
        XCTAssertEqual(BackupCall.queue(only: .database).arguments, ["backup", "run", "--only", "database"])
        XCTAssertEqual(BackupPortionName.said([.database]), "the database")
        XCTAssertEqual(BackupPortionName.said([]), "the files and the database")
    }

    func testTheLastRunsFiguresEndTheLibraryLine() throws {
        let read = try StatusTests.glance(["backup": """
            {"files": {"state": "known", "age_seconds": 3600, "completed_at": "2025-11-25T11:00:00+00:00",
                       "last_run": {"seconds": 7260, "sent": 12, "sent_bytes": 3400000000}},
             "database": {"state": "known", "age_seconds": 3600, "completed_at": "2025-11-25T11:00:00+00:00",
                          "last_run": {"seconds": null, "sent": null, "sent_bytes": null}}}
            """])
        guard case .value(let ages) = read.backup else { return XCTFail("the ages did not read") }
        XCTAssertEqual(ages.files.lastRun, BackupFigures(seconds: 7260, sent: 12, sentBytes: 3_400_000_000))
        XCTAssertNil(ages.database.lastRun, "no figures recorded read as figures")
        let line = StatusMenu.portionLine("Files backup", ages.files).text
        XCTAssertTrue(line.hasSuffix("; took 2h 1m, sent 12 files (3.4 GB)"), line)
        XCTAssertFalse(StatusMenu.portionLine("Database backup", ages.database).text.contains(";"))
    }
}
