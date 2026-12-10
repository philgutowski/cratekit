import Foundation
import XCTest

@testable import CrateEngine

/// The app's own backups (U1102): the database when rekordbox quits, the files
/// beside it when two days old, the files once a day from their time, and
/// nothing while the library is held or the apply goes first.
final class BackupWatchTests: XCTestCase {
    private var calendar: Calendar {
        var made = Calendar(identifier: .gregorian)
        made.timeZone = TimeZone(identifier: "UTC")!
        return made
    }

    /// 2025-11-25 12:00 UTC.
    private let noon = StatusTests.noon

    private func glance(
        rekordbox: String = "\"closed\"", jobs: String = "[]", filesAge: Int = 3600
    ) throws -> Glance {
        try StatusTests.glance([
            "rekordbox": rekordbox,
            "jobs_running": jobs,
            "backup": """
                {"files": {"state": "known", "age_seconds": \(filesAge), "completed_at": "2025-11-25T11:00:00+00:00"},
                 "database": {"state": "known", "age_seconds": 3600, "completed_at": "2025-11-25T11:00:00+00:00"}}
                """,
        ])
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
        // Seen open again, the next quit owes another.
        XCTAssertEqual(read(&watch, try glance(rekordbox: "\"open\"")), .none)
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testTheFilesRideAQuitWhenTwoDaysOld() throws {
        var watch = BackupWatch()
        let stale = try glance(filesAge: BackupWatch.filesFreshSeconds)
        XCTAssertEqual(read(&watch, stale), .start([.database, .files]))
    }

    func testTheSwipeApplyGoesFirstAndTheBackupStaysOwed() throws {
        var watch = BackupWatch()
        XCTAssertEqual(read(&watch, try glance(), applyDue: true), .waiting([.database], BackupAvailability.applyHeld))
        guard case .waiting = read(&watch, try glance(), holds: BackupHolds(applying: true)) else {
            return XCTFail("the backup started while the apply ran")
        }
        XCTAssertEqual(read(&watch, try glance()), .start([.database]))
    }

    func testAJobRunningHoldsTheBackupAndSaysSo() throws {
        var watch = BackupWatch()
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
        XCTAssertEqual(read(&watch, try glance(rekordbox: "\"open\"", filesAge: 72_000), filesAt: "13:47"), .none,
                       "files done after yesterday's slot were owed again before today's")
    }

    func testTheScheduledFilesStartOnceForTheirSlot() throws {
        var watch = BackupWatch()
        _ = read(&watch, try glance())  // the launch's database
        let old = try glance(filesAge: 86_400)
        XCTAssertEqual(read(&watch, old), .start([.files]))
        XCTAssertEqual(read(&watch, old), .none, "the same slot started the files twice")
        // The next day's slot owes them again.
        let tomorrow = noon.addingTimeInterval(86_400)
        XCTAssertEqual(read(&watch, try glance(filesAge: 86_400), at: tomorrow), .start([.files]))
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
