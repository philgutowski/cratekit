import Foundation
import XCTest

@testable import CrateEngine

/// U1080: every blocker holding a phone's waiting answers, read live by the
/// engine, named in the menu's one swipe action and the window's lines.
final class SwipeBlockersTests: XCTestCase {
    static func glance(reason: String, waiting: Int = 3, blockers: String?) throws -> Glance {
        let list = blockers.map { ", \"blockers\": \($0)" } ?? ""
        return try StatusTests.glance([
            "attention": "\"swipes-waiting\"",
            "swipe": """
                {"waiting": {"phone-1": \(waiting)}, "last_apply": null, "reason": "\(reason)"\(list)}
                """,
        ])
    }

    static func swipeTitles(_ glance: Glance) -> [String] {
        MenuSummaryTests.summary(glance).needsYou.map(\.title).filter { $0.contains("swipe") }
    }

    static let rekordbox = "{\"code\": \"rekordbox_open\", \"known\": true}"
    static let backup = "{\"code\": \"backup_stale\", \"known\": true}"

    func testTheBlockersAreDecodedAndAnOlderEngineReadsAsNone() throws {
        let read = try Self.glance(reason: "backup_stale", blockers: "[\(Self.rekordbox), \(Self.backup)]")
        guard case .value(let facts) = read.swipe else { return XCTFail("swipe unreadable") }
        XCTAssertEqual(facts.blockers, [
            SwipeBlocker(code: "rekordbox_open", known: true), SwipeBlocker(code: "backup_stale", known: true),
        ])
        guard case .value(let old) = try Self.glance(reason: "backup_stale", blockers: nil).swipe else {
            return XCTFail("swipe unreadable")
        }
        XCTAssertNil(old.blockers)
    }

    func testOverTheRemovalLimitTheWindowSaysHowManyAndTheMenuOffersTheReview() throws {
        // U1235: the count and the limit the last run waited on, off the glance.
        let said: [(String, SwipeOverLimit?, String)] = [
            ("{\"remove\": 73, \"limit\": 50}", SwipeOverLimit(remove: 73, limit: 50),
             "They wait for your review: they would remove 73 tracks, over the limit of 50 without you"),
            ("{\"remove\": 1, \"limit\": 0}", SwipeOverLimit(remove: 1, limit: 0),
             "They wait for your review: they would remove 1 track, over the limit of 0 without you"),
            ("{\"remove\": null, \"limit\": 50}", SwipeOverLimit(remove: nil, limit: 50),
             "They wait for your review: how many tracks they would remove could not be read"),
            ("null", nil, "They wait for your review"),
        ]
        for (over, decoded, line) in said {
            let read = try StatusTests.glance([
                "swipe": """
                    {"waiting": {"phone-1": 80}, "last_apply": null, "reason": "needs_person", "blockers": [],
                     "over_limit": \(over)}
                    """,
            ])
            guard case .value(let facts) = read.swipe else { return XCTFail("swipe unreadable") }
            XCTAssertEqual(facts.overLimit, decoded, over)
            XCTAssertTrue(StatusMenu.swipeLines(read.swipe).contains(MenuLine(.item, line)), over)
        }
        guard case .value(let old) = try Self.glance(reason: "needs_person", blockers: nil).swipe else {
            return XCTFail("swipe unreadable")
        }
        XCTAssertNil(old.overLimit, "an older engine says none")
    }

    func testTheAppsRunHeldOverTheLimitIsSaidAsLeftForReview() {
        let ran = SwipeApplyOutcome.ran(outcome: "waiting", reason: "over-removal-limit", message: "held")
        XCTAssertEqual(ran.lines.first, MenuLine(
            .item, "When rekordbox quit, the waiting swipes were left for your review: they remove more tracks than the limit"))
    }

    func testRekordboxOpenAndAStaleBackupGiveOneTitleNamingBoth() throws {
        let read = try Self.glance(reason: "backup_stale", blockers: "[\(Self.rekordbox), \(Self.backup)]")
        XCTAssertEqual(Self.swipeTitles(read), ["Quit rekordbox and back up to apply 3 swipes..."])
        let lines = StatusMenu.swipeLines(read.swipe)
        XCTAssertTrue(lines.contains(MenuLine(
            .item, "In the way now: rekordbox is open; a backup is five days old or of unknown age")), "\(lines)")
    }

    func testOnlyTheBackupStaleKeepsTodaysTitle() throws {
        let read = try Self.glance(reason: "backup_stale", blockers: "[\(Self.backup)]")
        XCTAssertEqual(Self.swipeTitles(read), ["Back up to apply 3 swipes..."])
    }

    func testABlockerThatCouldNotBeReadIsNamedNeverClear() throws {
        let read = try Self.glance(reason: "none", blockers: "[{\"code\": \"backup_stale\", \"known\": false}]")
        XCTAssertEqual(Self.swipeTitles(read), ["Check backups to apply 3 swipes..."])
        XCTAssertTrue(StatusMenu.swipeLines(read.swipe).contains(
            MenuLine(.item, "In the way now: the backup ages could not be read")))
    }

    func testTheVolumeAwayLeavesTheUnreadAgesToTheWindow() throws {
        let read = try Self.glance(reason: "needs_person", blockers: """
            [{"code": "backup_stale", "known": false}, {"code": "volume_away", "known": true}]
            """)
        XCTAssertEqual(Self.swipeTitles(read), ["Connect the volume to apply 3 swipes..."])
        XCTAssertTrue(StatusMenu.swipeLines(read.swipe).contains(MenuLine(
            .item, "In the way now: the backup ages could not be read; the library volume is away")))
    }

    func testNothingInTheWayOffersTheReviewOverAStaleReason() throws {
        let read = try Self.glance(reason: "rekordbox_open", blockers: "[]")
        XCTAssertEqual(Self.swipeTitles(read), ["Review 3 swipes..."])
        XCTAssertTrue(StatusMenu.swipeLines(read.swipe).contains(
            MenuLine(.item, "Rekordbox, the backups and the volume: clear now")))
    }

    func testAnOlderEngineKeepsTheReasonsTitle() throws {
        XCTAssertEqual(Self.swipeTitles(try Self.glance(reason: "rekordbox_open", blockers: nil)),
                       ["Quit rekordbox to apply 3 swipes..."])
    }

    func testABlockerThisAppDoesNotKnowAsksToSeeWhy() throws {
        let read = try Self.glance(reason: "needs_person", blockers: "[{\"code\": \"lid_closed\", \"known\": true}]")
        XCTAssertEqual(Self.swipeTitles(read), ["See why 3 swipes wait..."])
    }
}
