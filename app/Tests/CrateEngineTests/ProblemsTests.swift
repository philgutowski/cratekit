import Foundation
import XCTest

@testable import CrateEngine

/// U1081: every problem the verdict counts is listed with its one step and
/// the engine's message, Copy details carries them all, and Sync says which
/// approvals hold it.
final class ProblemsTests: XCTestCase {
    static let day = 86_400.0

    private func failGlance() throws -> Glance {
        guard case .reading(let glance) = StatusOutcome(
            CrateRunner.read(try Fixtures.data("status_fail"), status: 0, stderr: "")) else {
            XCTFail("status_fail did not read as a glance")
            throw GlanceError.missing("status_fail")
        }
        return glance
    }

    func testTheVerdictsCountIsTheListAndEachHasAStepAndItsMessage() throws {
        let glance = try failGlance()
        let state = StatusState.initial.recording(.reading(glance), at: StatusFixtureTests.heldNow)
        let made = MenuSummary.of(state, now: StatusFixtureTests.heldNow)
        let problems = Problems.of(state)
        XCTAssertEqual(problems.count, 4, "\(problems)")
        XCTAssertTrue(made.verdict.hasPrefix("Needs you: 4 problems"), made.verdict)
        XCTAssertEqual(made.needsYou.first, MenuAction("Show 4 problems...", .window(.needsYou)))
        XCTAssertEqual(problems.map(\.step), [.checkClock, .refresh, .refresh, .refresh])
        XCTAssertEqual(problems[0].what, "A backup is recorded ahead of now")
        XCTAssertTrue(problems.contains { $0.message == "RuntimeError: the process table could not be read" })
        XCTAssertTrue(problems.contains { $0.message.hasPrefix("Run run-fixture-damaged: ") })
        for problem in problems { XCTAssertFalse(problem.message.isEmpty, problem.what) }

        let needs = try XCTUnwrap(DetailSections.of(state).first { $0.section == .needsYou })
        XCTAssertTrue(needs.lines.contains(MenuLine(.heading, "4 problems:")))
        for problem in problems {
            XCTAssertTrue(needs.lines.contains(MenuLine(.problem, problem.what)), problem.what)
            XCTAssertTrue(needs.lines.contains(MenuLine(.item, "Next: \(problem.step.title)")))
            XCTAssertTrue(needs.lines.contains(MenuLine(.detail, problem.message)), problem.message)
        }
        // Each stays in its own section too.
        let library = try XCTUnwrap(DetailSections.of(state).first { $0.section == .library })
        XCTAssertTrue(library.lines.contains { $0.kind == .problem && $0.text.hasPrefix("rekordbox could not be checked") })
    }

    func testCopyDetailsCarriesTheVerdictEveryMessageAndTheReadTime() throws {
        let state = StatusState.initial.recording(.reading(try failGlance()), at: StatusFixtureTests.heldNow)
        let utc = TimeZone(identifier: "UTC")!
        let text = Problems.details(state, verdict: "Needs you: 4 problems", timeZone: utc)
        XCTAssertTrue(text.contains("Verdict: Needs you: 4 problems"))
        XCTAssertTrue(text.contains("Read at 2026-01-01 12:00"), text)
        for problem in Problems.of(state) { XCTAssertTrue(text.contains(problem.message), problem.message) }
        XCTAssertTrue(text.contains("Problems: 4"))
    }

    func testAFailedReadLeadsWithWhyAndRefresh() throws {
        let good = StatusState.initial.recording(.reading(try StatusTests.glance()), at: StatusTests.noon)
        let failed = good.recording(.failure(.launchFailed("no crate")), at: StatusTests.noon)
        let problems = Problems.of(failed)
        XCTAssertEqual(problems.map(\.what), ["Status could not be read"])
        XCTAssertEqual(problems.first?.step, .refresh)
        let needs = try XCTUnwrap(DetailSections.of(failed).first)
        XCTAssertEqual(needs.lines.prefix(4).map(\.text), [
            "1 problem:", "Status could not be read", "Next: Refresh", "crate could not be started: no crate",
        ])
        XCTAssertTrue(needs.lines.contains { $0.text.hasPrefix("Last good reading") }, "the last reading is kept")
        XCTAssertTrue(Problems.details(failed).contains("Failed at "))
    }

    func testAWordFromANewerCrateAsksForAnUpdate() throws {
        let made = Problems.of(try StatusTests.glance(["attention": "\"meltdown\""]))
        XCTAssertEqual(made.map(\.step), [.updateApp])
        XCTAssertEqual(Problems.of(try StatusTests.glance()), [])
        XCTAssertEqual(Problems.of(try StatusTests.glance(["attention": "\"fail\""])).count, 1,
                       "a fail the list cannot place is still one problem")
    }

    // MARK: Sync says what holds it

    private func gates(_ entries: [(String, Double, Bool)]) throws -> StatusState {
        let made = entries.enumerated().map { index, entry in
            MenuSummaryTests.gate("id-run-\(index)", verb: "intake.land", gate: "intake.land.native",
                                  title: entry.0, ago: entry.1, old: entry.2)
        }
        return MenuSummaryTests.state(try StatusTests.glance([
            "attention": "\"gate\"", "gates": "[" + made.joined(separator: ", ") + "]",
        ]))
    }

    func testSyncNamesTheApprovalThatHoldsIt() throws {
        let one = try gates([("Landing approval", 3_600, false)])
        let made = MenuSummary.of(one, now: StatusTests.noon)
        XCTAssertEqual(made.sync, "Sync: waiting for Landing approval")
        XCTAssertFalse(made.syncEnabled)
        XCTAssertEqual(SyncAvailability.of(one).reason,
                       "Sync waits: Landing approval is waiting; opening or dismissing it frees Sync")

        let three = try gates([("Landing approval", 3_600, false), ("Delete review", 7_200, false),
                               ("Module change", 9_000, false)])
        XCTAssertEqual(MenuSummary.of(three, now: StatusTests.noon).sync, "Sync: waiting for 3 approvals")

        let older = try gates((1...4).map { ("Landing approval", Double($0) * 10 * Self.day, true) })
        let held = MenuSummary.of(older, now: StatusTests.noon)
        XCTAssertEqual(held.sync, "Sync: held by 4 older approvals")
        XCTAssertEqual(held.older.count, 4, "the count the Older submenu shows")
        XCTAssertEqual(held.verdict, "All good", "unchanged, out of this card's scope")
        XCTAssertEqual(SyncAvailability.of(older).reason,
                       "Sync waits: 4 older approvals under Older approvals hold it; opening or dismissing them frees Sync")
        for state in [one, three, older] {
            XCTAssertLessThanOrEqual(MenuSummary.of(state, now: StatusTests.noon).sync.count, MenuSummary.titleLimit)
        }
        XCTAssertEqual(MenuSummary.of(MenuSummaryTests.state(try StatusTests.glance()), now: StatusTests.noon).sync,
                       "Sync now")
    }
}
