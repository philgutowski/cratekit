import Foundation
import XCTest

@testable import CrateEngine

/// "Review N swipes..." (U1078): the action brings the apply to its gate only
/// while the glance shows nothing that would refuse it, opens a review
/// already at its gate rather than starting a second, and says every refusal.
final class SwipeReviewTests: XCTestCase {
    static let day = 86_400

    static func glance(
        reason: String = "needs_person", waiting: Int = 4, rekordbox: String = "closed",
        files: String = "{\"state\": \"known\", \"age_seconds\": 90000, \"completed_at\": \"2026-01-01T00:00:00+00:00\"}",
        database: String = "{\"state\": \"known\", \"age_seconds\": 3600, \"completed_at\": \"2026-01-01T00:00:00+00:00\"}",
        gates: String = "[]"
    ) throws -> Glance {
        try StatusTests.glance([
            "attention": "\"swipes-waiting\"",
            "rekordbox": "\"\(rekordbox)\"",
            "backup": "{\"files\": \(files), \"database\": \(database)}",
            "gates": gates,
            "swipe": "{\"waiting\": {\"phone-7c1e9a\": \(waiting)}, \"last_apply\": null, \"reason\": \"\(reason)\"}",
        ])
    }

    static func summary(_ glance: Glance) -> MenuSummary {
        MenuSummaryTests.summary(glance)
    }

    func testWaitingOnAPersonWithRekordboxClosedAndFreshBackupsIsTheReview() throws {
        let made = Self.summary(try Self.glance())
        XCTAssertEqual(made.needsYou.first, MenuAction("Review 4 swipes...", .swipeReview))
        XCTAssertEqual(made.swipe, MenuAction("Review 4 swipes...", .swipeReview))
        XCTAssertTrue(try XCTUnwrap(made.swipe).acts(in: .phones), "the Phones section's review is a button")
    }

    func testRekordboxOpenNamesTheQuitAndStartsNoRun() throws {
        let made = Self.summary(try Self.glance(rekordbox: "open"))
        XCTAssertEqual(made.swipe, MenuAction("Quit rekordbox to apply 4 swipes...", .window(.phones)))
        XCTAssertFalse(made.needsYou.contains { $0.target == .swipeReview })
        XCTAssertFalse(try XCTUnwrap(made.swipe).acts(in: .phones), "a scroll to itself is text there")
        let unknown = Self.summary(try Self.glance(rekordbox: "unknown"))
        XCTAssertEqual(unknown.swipe?.target, .window(.phones))
    }

    func testAStaleOrUnknownBackupNamesTheBackupAndStartsNoRun() throws {
        let stale = "{\"state\": \"known\", \"age_seconds\": \(6 * Self.day), \"completed_at\": \"2026-01-01T00:00:00+00:00\"}"
        let made = Self.summary(try Self.glance(database: stale))
        XCTAssertEqual(made.swipe, MenuAction("Back up to apply 4 swipes...", .window(.library)),
                       "U1081: the backup alone holds them, so Library, where the button is")
        let edge = "{\"state\": \"known\", \"age_seconds\": \(5 * Self.day), \"completed_at\": \"2026-01-01T00:00:00+00:00\"}"
        XCTAssertEqual(Self.summary(try Self.glance(files: edge)).swipe?.target, .window(.library),
                       "five days old is not under five days")
        let unknown = "{\"state\": \"never-recorded\", \"age_seconds\": null, \"completed_at\": null}"
        XCTAssertEqual(Self.summary(try Self.glance(files: unknown)).swipe?.title, "Back up to apply 4 swipes...")
        XCTAssertFalse(Self.summary(try Self.glance(files: unknown)).needsYou.contains { $0.target == .swipeReview })
    }

    func testTheEnginesOwnReasonsKeepTheirTitles() throws {
        XCTAssertEqual(Self.summary(try Self.glance(reason: "rekordbox_open")).swipe?.title,
                       "Quit rekordbox to apply 4 swipes...")
        XCTAssertEqual(Self.summary(try Self.glance(reason: "backup_stale")).swipe?.title,
                       "Back up to apply 4 swipes...")
        XCTAssertNil(Self.summary(try Self.glance(reason: "none")).swipe)
        XCTAssertNil(Self.summary(try Self.glance(waiting: 0)).swipe)
    }

    func testAReviewAlreadyAtItsGateIsOpenedNotRunAgain() throws {
        let waiting = MenuSummaryTests.gate(
            "id-run-5e6f7a8b9c", verb: "swipe.apply", gate: GateScreen.swipeApplyGate,
            title: "Swipe apply", ago: 600, old: false)
        let made = Self.summary(try Self.glance(gates: "[\(waiting)]"))
        XCTAssertEqual(made.swipe?.target, .gate(runId: "id-run-5e6f7a8b9c"))
        let old = MenuSummaryTests.gate(
            "id-run-0a0b0c0d0e", verb: "swipe.apply", gate: GateScreen.swipeApplyGate,
            title: "Swipe apply", ago: 20 * 86_400, old: true)
        XCTAssertEqual(Self.summary(try Self.glance(gates: "[\(old)]")).swipe?.target, .swipeReview,
                       "an old gate is the Older submenu's, never reopened as a fresh review")
        let pastTheAcknowledgment = MenuSummaryTests.gate(
            "id-run-1a2b3c4d5e", verb: "swipe.apply", gate: GateScreen.swipeApplyGate,
            title: "Swipe apply", ago: 13 * 3_600, old: false)
        XCTAssertEqual(
            Self.summary(try Self.glance(gates: "[\(pastTheAcknowledgment)]")).swipe?.target, .swipeReview,
            "a review waiting past the acknowledgment's twelve hours would only refuse its Apply")
    }

    func testAWindowActionScrollsOnEveryClick() {
        var scroll = DetailScroll()
        scroll.go(.phones)
        let first = scroll
        scroll.go(.phones)
        XCTAssertNotEqual(first, scroll, "a second click on the same section must change what the window follows")
        XCTAssertEqual(scroll.section, .phones)
        XCTAssertFalse(MenuAction("Show the problem...", .window(.needsYou)).acts(in: .needsYou))
        XCTAssertTrue(MenuAction("Show the problem...", .window(.needsYou)).acts(in: .phones))
    }

    // The outcome

    func testTheReviewAtItsGateNamesTheRun() {
        let found = SwipeReviewOutcome(SwipeTests.result(
            "{\"checks\": [], \"summary\": {\"run_id\": \"id-run-1\", \"outcome\": \"at gate\", \"reason\": \"\", \"message\": \"\", \"gate\": \"swipe.apply.confirm\"}}"))
        XCTAssertEqual(found, .atGate(runId: "id-run-1"))
        XCTAssertNil(found.line, "a review at its gate opens the gate window and says nothing else")
    }

    func testEveryRefusalIsSaidAndOpensNoGate() {
        func outcome(_ outcome: String, _ reason: String = "", run: String = "") -> SwipeReviewOutcome {
            SwipeReviewOutcome(SwipeTests.result(
                "{\"checks\": [], \"summary\": {\"run_id\": \"\(run)\", \"outcome\": \"\(outcome)\", \"reason\": \"\(reason)\", \"message\": \"m\"}}"))
        }
        for (reason, words) in SwipeReviewCall.said {
            XCTAssertEqual(outcome("waiting", reason), .refused(words + " m"), reason)
        }
        let plan = SwipeReviewOutcome(SwipeTests.result(
            "{\"checks\": [], \"summary\": {\"run_id\": \"\", \"outcome\": \"waiting\", \"reason\": \"plan-refused\", \"message\": \"the keep folder WIP is not at the root\"}}"))
        guard case .refused(let planned) = plan else { return XCTFail("a refused plan read as a gate") }
        XCTAssertTrue(planned.hasSuffix("the keep folder WIP is not at the root"), "the engine's reason is kept: \(planned)")
        guard case .refused(let nothing) = outcome("nothing to apply") else { return XCTFail("nothing read as a gate") }
        XCTAssertEqual(nothing, "Nothing waits that a review can apply. m", "the engine's named answers are kept")
        XCTAssertEqual(
            SwipeReviewOutcome(SwipeTests.result(
                "{\"checks\": [], \"summary\": {\"run_id\": \"\", \"outcome\": \"nothing to apply\", \"reason\": \"\", \"message\": \"\"}}")),
            .refused("Nothing waits to be applied now; a phone's Approve or the app may have applied it."))
        guard case .refused = outcome("at gate") else { return XCTFail("a gate with no run read as one") }
        guard case .refused = SwipeReviewOutcome(.launchFailed("no crate")) else { return XCTFail("a launch failure read as a gate") }
        let refused = SwipeReviewOutcome(SwipeTests.result(
            "{}", cause: ScheduleTests.refusal("module-off"), status: 2))
        guard case .refused(let words) = refused else { return XCTFail("a cause read as a gate") }
        XCTAssertTrue(words.contains("the words"), words)
        XCTAssertEqual(refused.line?.kind, .problem)
    }

    func testTheButtonIsHeldWhileAReviewTheAppsApplyOrAPassRuns() {
        XCTAssertNil(SwipeReviewOutcome.held(applying: false, reviewing: false, syncRunning: false))
        XCTAssertNotNil(SwipeReviewOutcome.held(applying: false, reviewing: true, syncRunning: false))
        XCTAssertNotNil(SwipeReviewOutcome.held(applying: true, reviewing: false, syncRunning: false))
        XCTAssertNotNil(SwipeReviewOutcome.held(applying: false, reviewing: false, syncRunning: true))
    }
}
