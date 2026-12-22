import Foundation
import XCTest

@testable import CrateEngine

/// The night pass's schedule in the window and the menu (U1074), over the
/// fixtures `crate schedule show` wrote and over envelopes written here.
final class ScheduleTests: XCTestCase {
    /// An executable file named crate, as show's rule asks of the agent's.
    static let agentCrate: String = {
        let folder = FileManager.default.temporaryDirectory
            .appendingPathComponent("schedule-tests-\(ProcessInfo.processInfo.processIdentifier)", isDirectory: true)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let path = folder.appendingPathComponent("crate").path
        FileManager.default.createFile(atPath: path, contents: Data("#!/bin/sh\n".utf8),
                                       attributes: [.posixPermissions: 0o755])
        return path
    }()

    static func show(installed: Bool = true, at: String? = "13:30", crate: String? = ScheduleTests.agentCrate,
                     loaded: String = "loaded", next: String = "today at 13:30",
                     nextRun: String? = "2026-01-01T13:30:00+00:00",
                     environment: String = "{}") -> String {
        func quoted(_ text: String?) -> String { text.map { "\"\($0)\"" } ?? "null" }
        return """
        {"checks": [], "summary": {"schedule": {"label": "cratekit.sync-night", "plist": "/p",
          "installed": \(installed), "unreadable": null, "at": \(quoted(at)), "crate": \(quoted(crate)),
          "argv": [], "runs_the_night": true, "problems": [], "environment": \(environment),
          "loaded": "\(loaded)", "last": "", "next": "\(next)", "next_run": \(quoted(nextRun))}}}
        """
    }

    static func refusal(_ reason: String) -> String {
        """
        {"reason": "\(reason)", "code": 2, "message": "the words", "remediation": {"remedy": null,
         "steps": ["the step"], "doc": null}, "scope": "run", "retryable": false,
         "origin": ["cli", "schedule"], "detail": {}}
        """
    }

    static func result(_ data: String, cause: String = "null", status: Int32 = 0) -> VerbResult {
        SwipeTests.result(data, cause: cause, status: status)
    }

    /// A controller over answers given per verb, the shows in turn.
    final class Answers: @unchecked Sendable {
        var shows: [VerbResult]
        var change: VerbResult
        init(shows: [VerbResult], change: VerbResult = ScheduleTests.result("{}")) {
            self.shows = shows
            self.change = change
        }
        func answer(_ call: VerbCall) -> VerbResult {
            if call.arguments == ["schedule", "show"] {
                return shows.count > 1 ? shows.removeFirst() : shows[0]
            }
            return change
        }
    }

    static func controller(_ answers: Answers, last: String? = nil) -> ScheduleController {
        ScheduleController(run: { _, call, _ in answers.answer(call) }, appCrate: { "/app/crate" }, lastTime: last)
    }

    func reading(_ name: String) throws -> ScheduleReading {
        let result = CrateRunner.read(try Fixtures.data(name), status: 0, stderr: "")
        return try XCTUnwrap(ScheduleReading.loaded(result).value, "\(name) did not read: \(ScheduleReading.loaded(result))")
    }

    // MARK: each state the verb reads

    func testEachFixtureReadsItsLineAndControls() throws {
        let on = try reading("schedule_on")
        XCTAssertEqual(ScheduleMenu.line(.value(on)), "Night pass: next run today at 13:30")
        XCTAssertTrue(on.installed)
        XCTAssertEqual(on.at, "13:30")
        XCTAssertTrue(ScheduleMenu.lines({ var s = ScheduleState(); s.reading = .value(on); return s }())
            .contains(MenuLine(.item, "Schedule: runs at 13:30 each day, launchd: loaded")))

        let notLoaded = try reading("schedule_not_loaded")
        XCTAssertEqual(notLoaded.loaded, "not loaded")
        XCTAssertNil(notLoaded.nextRun)
        XCTAssertEqual(ScheduleMenu.line(.value(notLoaded)), "Night pass: \(notLoaded.next)")

        let off = try reading("schedule_off")
        XCTAssertFalse(off.installed)
        XCTAssertEqual(ScheduleMenu.line(.value(off)), "Night pass: off")

        // The unusable agent refuses, and its reading is still shown, problems and all.
        let unusable = try reading("schedule_unusable")
        XCTAssertFalse(unusable.problems.isEmpty)
        XCTAssertNil(unusable.nextRun)
        let lines = ScheduleMenu.lines({ var s = ScheduleState(); s.reading = .value(unusable); return s }())
        XCTAssertTrue(lines.contains { $0.kind == .problem })
    }

    // MARK: the night's retry (U1186, R-2741)

    private func lines(_ reading: ScheduleReading) -> [MenuLine] {
        ScheduleMenu.lines({ var s = ScheduleState(); s.reading = .value(reading); return s }())
    }

    func testARetryPendingIsShownWithItsHour() throws {
        let retry = try reading("schedule_retry")
        XCTAssertEqual(retry.retry, .pending("retry 1 of 3 of the night of 2026-01-01 at 10:00, 3 tries left, waiting for the internet"))
        XCTAssertTrue(lines(retry).contains(
            MenuLine(.item, "Night retry pending: retry 1 of 3 of the night of 2026-01-01 at 10:00, 3 tries left, waiting for the internet")),
            "\(lines(retry))")
    }

    func testNoRetryPendingShowsNoRetryLine() throws {
        let on = try reading("schedule_on")
        XCTAssertEqual(on.retry, .none)
        XCTAssertFalse(lines(on).contains { $0.text.hasPrefix("Night retry") }, "\(lines(on))")
    }

    func testARetryThatCannotBeReadIsSaidNotShownNeverNone() throws {
        // A show with no retry key, as a crate before U1140 prints it.
        let old = try XCTUnwrap(ScheduleReading.loaded(Self.result(Self.show())).value)
        XCTAssertEqual(old.retry, .notShown)
        XCTAssertTrue(lines(old).contains(MenuLine(.item, "Night retry: not shown by this crate")), "\(lines(old))")
        XCTAssertEqual(NightRetry(.number(3)), .notShown)
        // Words the verb said of a retry it could not read are a problem, shown as said.
        let unread = NightRetry(.string("the night's retry cannot be read: bad json"))
        XCTAssertEqual(unread.line, MenuLine(.problem, "Night retry: the night's retry cannot be read: bad json"))
    }

    func testAShowThatCouldNotRunIsSaidNotRead() {
        XCTAssertEqual(ScheduleMenu.line(ScheduleReading.loaded(.launchFailed("no"))),
                       "Night pass: schedule could not be read")
    }

    // MARK: the time

    func testATimeIsTheFormInstallTakes() {
        XCTAssertEqual(ScheduleVerbs.time("13:30"), "13:30")
        XCTAssertEqual(ScheduleVerbs.time("7:05"), "07:05")
        XCTAssertEqual(ScheduleVerbs.time("00:00"), "00:00")
        XCTAssertEqual(ScheduleVerbs.time("23:59"), "23:59")
        for refused in ["25:00", "24:00", "12:60", "7.30", "", "730", "7:5", "123:00", "ab:cd", "-1:00", "12:3x"] {
            XCTAssertNil(ScheduleVerbs.time(refused), refused)
        }
    }

    func testAnInvalidTimeRunsNoVerb() async {
        for refused in ["25:00", "7.30", ""] {
            let answers = Answers(shows: [Self.result(Self.show())])
            let controller = Self.controller(answers)
            let state = await controller.save(refused)
            let calls = await controller.calls
            XCTAssertEqual(calls, [], refused)
            XCTAssertNotNil(state.problem, refused)
        }
    }

    // MARK: Save, Off and On

    func testSaveRunsInstallWithTheAgentsCrate() async {
        let answers = Answers(shows: [Self.result(Self.show(at: "03:17", next: "tomorrow at 03:17")),
                                      Self.result(Self.show())])
        let controller = Self.controller(answers)
        let state = await controller.save("13:30")
        let calls = await controller.calls
        XCTAssertEqual(calls, [
            ScheduleCall(crate: "/app/crate", arguments: ["schedule", "show"]),
            ScheduleCall(crate: Self.agentCrate, arguments: ["schedule", "install", "--at", "13:30"]),
            ScheduleCall(crate: "/app/crate", arguments: ["schedule", "show"]),
        ])
        XCTAssertNil(state.problem)
        XCTAssertEqual(state.said, "Installed at 13:30 with \(Self.agentCrate), launchd: loaded, next run today at 13:30")
    }

    func testWithNothingInstalledTheAppsCrateInstallsAndIsNamed() async {
        let answers = Answers(shows: [Self.result(Self.show(installed: false, at: nil, crate: nil, loaded: "not loaded",
                                                             next: "off", nextRun: nil)),
                                      Self.result(Self.show(at: "06:00", crate: "/app/crate", next: "tomorrow at 06:00"))])
        let controller = Self.controller(answers)
        let state = await controller.save("6:00")
        let calls = await controller.calls
        XCTAssertEqual(calls[1], ScheduleCall(crate: "/app/crate", arguments: ["schedule", "install", "--at", "06:00"]))
        XCTAssertEqual(state.said?.contains("with /app/crate"), true)
    }

    func testTheReadBackSaysWhatLaunchdHoldsNotTheRequest() async {
        let answers = Answers(shows: [Self.result(Self.show()),
                                      Self.result(Self.show(at: "03:17", next: "tomorrow at 03:17"))])
        let state = await Self.controller(answers).save("13:30")
        XCTAssertEqual(state.said, "Installed at 03:17 (asked for 13:30) with \(Self.agentCrate), launchd: loaded, next run tomorrow at 03:17")
    }

    func testOffRunsRemoveAndReadsBackOff() async {
        let answers = Answers(shows: [Self.result(Self.show()),
                                      Self.result(Self.show(installed: false, at: nil, crate: nil, loaded: "not loaded",
                                                            next: "off", nextRun: nil))])
        let controller = Self.controller(answers)
        let state = await controller.off()
        let calls = await controller.calls
        XCTAssertEqual(calls.map(\.arguments), [["schedule", "show"], ["schedule", "remove"], ["schedule", "show"]])
        XCTAssertEqual(calls[1].crate, Self.agentCrate)
        XCTAssertEqual(state.said, "Turned off: nothing is installed")
        XCTAssertEqual(ScheduleMenu.line(state.reading), "Night pass: off")
    }

    func testOnInstallsAtTheLastTimeOrTheDefault() async {
        let off = Self.result(Self.show(installed: false, at: nil, crate: nil, loaded: "not loaded", next: "off", nextRun: nil))
        let remembered = Self.controller(Answers(shows: [off]), last: "13:30")
        await remembered.on()
        let rememberedCalls = await remembered.calls
        XCTAssertEqual(rememberedCalls[1].arguments, ["schedule", "install", "--at", "13:30"])

        let fresh = Self.controller(Answers(shows: [off]))
        await fresh.on()
        let freshCalls = await fresh.calls
        XCTAssertEqual(freshCalls[1].arguments, ["schedule", "install", "--at", "03:17"])
    }

    func testAReadOfAnInstalledTimeIsRemembered() async {
        let controller = Self.controller(Answers(shows: [Self.result(Self.show(at: "18:00", next: "today at 18:00"))]))
        await controller.refresh()
        let last = await controller.lastTime
        XCTAssertEqual(last, "18:00")
    }

    // MARK: refusals

    func testEachRefusalIsSaidInPlainWords() async {
        let said: [String: String] = [
            "staging-held": "A pass holds the staging lock",
            "schedule-launchctl-failed": "launchd did not take the change",
            "schedule-agent-unwritten": "could not be written or removed",
            "schedule-agent-unusable": "is not the night pass's",
            "schedule-platform-unsupported": "only macOS has",
        ]
        for (reason, words) in said {
            let answers = Answers(shows: [Self.result(Self.show())],
                                  change: Self.result("{}", cause: Self.refusal(reason), status: 2))
            let state = await Self.controller(answers).save("13:30")
            XCTAssertEqual(state.problem?.contains(words), true, "\(reason): \(state.problem ?? "nil")")
            XCTAssertNil(state.said, reason)
        }
    }

    // MARK: review round one

    func testAShowThatFailedChangesNothing() async {
        let answers = Answers(shows: [.launchFailed("no")])
        let controller = Self.controller(answers, last: "13:30")
        for state in [await controller.save("13:30"), await controller.off(), await controller.on()] {
            XCTAssertEqual(state.problem?.contains("could not be read, so nothing changed"), true)
        }
        let calls = await controller.calls
        XCTAssertEqual(calls.map(\.arguments), Array(repeating: ["schedule", "show"], count: 3))
    }

    func testAnAgentProgramThatIsNotCrateIsNeverRunAsCrate() async {
        let answers = Answers(shows: [Self.result(Self.show(crate: "/bin/sh")), Self.result(Self.show())])
        let controller = Self.controller(answers)
        await controller.save("13:30")
        let calls = await controller.calls
        XCTAssertEqual(calls[1].crate, "/app/crate")
    }

    func testAChangeRunsUnderTheNamesTheAgentCarries() async {
        let carried = #"{"CRATEKIT_STATE_DIR": "/state", "CRATEKIT_CONFIG_DIR": "/config", "PATH": "/x"}"#
        let answers = Answers(shows: [Self.result(Self.show(environment: carried)), Self.result(Self.show())])
        let controller = Self.controller(answers)
        await controller.save("12:00")
        let calls = await controller.calls
        XCTAssertEqual(calls[1].carried["CRATEKIT_STATE_DIR"], "/state")
        XCTAssertEqual(calls[1].carried["CRATEKIT_CONFIG_DIR"], "/config")
        XCTAssertEqual(calls[0].carried, [:])
    }

    func testOnAfterOffInstallsWithTheCrateAndNamesTheAgentHad() async {
        let carried = #"{"CRATEKIT_STATE_DIR": "/state"}"#
        let off = Self.result(Self.show(installed: false, at: nil, crate: nil, loaded: "not loaded", next: "off", nextRun: nil))
        let answers = Answers(shows: [Self.result(Self.show(environment: carried)), off, off, off])
        let controller = Self.controller(answers)
        await controller.off()
        await controller.on()
        let calls = await controller.calls
        let install = calls.first { $0.arguments.contains("install") }
        XCTAssertEqual(install?.crate, Self.agentCrate)
        XCTAssertEqual(install?.arguments, ["schedule", "install", "--at", "13:30"])
        XCTAssertEqual(install?.carried["CRATEKIT_STATE_DIR"], "/state")
    }

    func testTheMinimalEnvironmentCarriesTheAgentsNamesButNeverItsPath() {
        let made = CrateEnvironment.minimal(
            for: URL(fileURLWithPath: "/opt/crate/bin/crate"), from: ["HOME": "/h"],
            carried: ["CRATEKIT_STATE_DIR": "/state", "PATH": "/elsewhere"])
        XCTAssertEqual(made["CRATEKIT_STATE_DIR"], "/state")
        XCTAssertEqual(made["PATH"], "/opt/crate/bin:" + CrateEnvironment.systemPath)
    }

    func testAShowOlderThanTheNextRunReadsAsUnknown() throws {
        let data = try JSONDecoder().decode(JSONValue.self, from: Data(#"{"summary": {"schedule": {"installed": true, "at": "03:17", "crate": null, "loaded": "loaded", "problems": []}}}"#.utf8))
        let reading = try ScheduleReading.decode(data)
        XCTAssertEqual(ScheduleMenu.line(.value(reading)), "Night pass: unknown")
    }

    // MARK: review round two

    func testOnAfterARelaunchInstallsWithTheKeptCrateAndNames() async {
        let off = Self.result(Self.show(installed: false, at: nil, crate: nil, loaded: "not loaded", next: "off", nextRun: nil))
        let relaunched = ScheduleController(
            run: { _, call, _ in Answers(shows: [off]).answer(call) }, appCrate: { "/app/crate" },
            lastTime: "13:30", lastCrate: Self.agentCrate, lastEnvironment: ["CRATEKIT_STATE_DIR": "/state"])
        await relaunched.on()
        let calls = await relaunched.calls
        XCTAssertEqual(calls[1].crate, Self.agentCrate)
        XCTAssertEqual(calls[1].carried, ["CRATEKIT_STATE_DIR": "/state"])
    }

    func testAForeignAgentWithACrateRememberedRunsTheRememberedCrate() async {
        let answers = Answers(shows: [Self.result(Self.show(crate: "/bin/sh"))])
        let controller = ScheduleController(
            run: { _, call, _ in answers.answer(call) }, appCrate: { "/app/crate" },
            lastTime: nil, lastCrate: Self.agentCrate)
        await controller.save("13:30")
        let calls = await controller.calls
        XCTAssertEqual(calls[1].crate, Self.agentCrate)
    }

    func testARelativeCarriedValueNeverReachesTheChild() {
        let made = CrateEnvironment.minimal(
            for: URL(fileURLWithPath: "/opt/crate/bin/crate"), from: [:],
            carried: ["CRATEKIT_LIBRARY_ROOT": "music", "CRATEKIT_STATE_DIR": "/state"])
        XCTAssertNil(made["CRATEKIT_LIBRARY_ROOT"])
        XCTAssertEqual(made["CRATEKIT_STATE_DIR"], "/state")
    }
}
