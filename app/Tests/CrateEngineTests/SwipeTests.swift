import CoreImage
import Foundation
import XCTest

@testable import CrateEngine

/// The swipe row, the Phones submenu and pairing (U1011), over envelopes
/// written here and over the fixtures the real verbs wrote.
final class SwipeTests: XCTestCase {
    static func envelope(_ data: String, verb: String = "swipe.phones", cause: String = "null",
                         exitCode: Int = 0) -> Data {
        Data("""
            {"envelope": 1, "schema": "review_set/1", "verb": "\(verb)", "run_id": "run-x",
             "outcome": "ok", "exit_code": \(exitCode), "started": "2026-01-01T00:00:00+00:00",
             "ended": "2026-01-01T00:00:00+00:00", "pending_human_action": null, "cause": \(cause),
             "warnings": [], "resumable": false, "data": \(data)}
            """.utf8)
    }

    static func result(_ data: String, cause: String = "null", status: Int32 = 0) -> VerbResult {
        CrateRunner.read(envelope(data, cause: cause, exitCode: Int(status)), status: status, stderr: "")
    }

    static func service(installed: Bool, loaded: String, answering: Bool, problems: String = "[]",
                        address: String = "\"https://mac.tailnet.ts.net\"", said: String = "") -> String {
        """
        {"checks": [], "summary": {"login_item": {"label": "cratekit.swipe-serve", "plist": "/p",
          "installed": \(installed), "argv": [], "port": 8473, "problems": \(problems),
          "loaded": "\(loaded)", "answering": \(answering)},
          "tailscale": {"address": \(address), "said": "\(said)"}}}
        """
    }

    static func phone(_ id: String, _ label: String, cap: String = "remove", revoked: String = "null",
                      synced: String = "null", held: String? = nil) -> String {
        let holding = held.map { ", \"held\": " + $0 } ?? ""
        return """
        {"phone": "\(id)", "label": "\(label)", "cap": "\(cap)", "paired_at": "2026-01-01T00:00:00Z",
         "revoked_at": \(revoked), "last_synced": \(synced)\(holding)}
        """
    }

    static func phones(_ items: [String]) -> String {
        "{\"queue\": \"swipe\", \"items\": [\(items.joined(separator: ", "))], \"unresolved\": 0}"
    }

    static let refusal = """
        {"reason": "swipe-phone-unknown", "code": 2, "message": "no phone p9 was ever paired",
         "remediation": {"remedy": null, "steps": ["read crate swipe phones for the ids"], "doc": null},
         "scope": "run", "retryable": false, "origin": ["swipe", "phones"], "detail": {}}
        """

    // MARK: the swipe row

    func testTheRowReadsNotInstalledStoppedAndAnswering() {
        let cases: [(String, ServiceState, [ServiceAction], String)] = [
            (Self.service(installed: false, loaded: "not loaded", answering: false), .notInstalled, [.install],
             "Swipe service: no login item installed"),
            (Self.service(installed: true, loaded: "not loaded", answering: false), .stopped, [.restart],
             "Swipe service: installed, not answering on port 8473 (launchd: not loaded)"),
            (Self.service(installed: true, loaded: "loaded", answering: true), .answering, [.restart],
             "Swipe service: answering on port 8473"),
        ]
        for (data, state, actions, line) in cases {
            let loaded = ServiceReading.loaded(Self.result(data))
            XCTAssertEqual(loaded.value?.state, state, line)
            XCTAssertEqual(ServiceMenu.actions(loaded), actions, line)
            let lines = ServiceMenu.lines(loaded)
            XCTAssertEqual(lines.first?.text, line)
            XCTAssertEqual(lines.last, MenuLine(.item, "Phones reach it at https://mac.tailnet.ts.net"))
        }
    }

    func testAPlistNotTheLoginItemOffersInstallAndSaysWhy() {
        let loaded = ServiceReading.loaded(Self.result(Self.service(
            installed: true, loaded: "loaded", answering: true, problems: "[\"it is not kept running from login\"]")))
        XCTAssertEqual(ServiceMenu.actions(loaded), [.install, .restart])
        XCTAssertTrue(ServiceMenu.lines(loaded).contains(MenuLine(.problem, "Login item: it is not kept running from login")))
    }

    func testNoTailscaleAddressSaysWhy() {
        let loaded = ServiceReading.loaded(Self.result(Self.service(
            installed: true, loaded: "loaded", answering: true, address: "null", said: "tailscale is not installed")))
        XCTAssertEqual(ServiceMenu.lines(loaded).last, MenuLine(.problem, "No Tailscale address: tailscale is not installed"))
    }

    func testAMalformedRowIsAProblemNotAQuietRow() {
        let loaded = ServiceReading.loaded(Self.result("{\"checks\": [], \"summary\": {\"login_item\": {}}}"))
        guard case .problem(let message) = loaded else { return XCTFail("read \(loaded)") }
        XCTAssertTrue(message.contains("printed what this app cannot read"), message)
    }

    // MARK: the phones

    func testRevokedPhonesAreLeftOutAndEachLineSaysSyncedAndWaiting() throws {
        let loaded = PhoneList.loaded(Self.result(Self.phones([
            Self.phone("p1", "Pixel", synced: "\"2026-01-02T00:00:00Z\""),
            Self.phone("p2", "Old", revoked: "\"2026-01-03T00:00:00Z\""),
            Self.phone("p3", "iPad", cap: "mark"),
        ])))
        let phones = try XCTUnwrap(loaded.value)
        XCTAssertEqual(phones.map(\.phone), ["p1", "p3"])
        XCTAssertEqual(phones.map(\.neverRemoves), [false, true])
        let facts = Readable.value(SwipeFacts(waiting: ["p1": 3], lastApply: nil, reason: .none))
        let now = ISO8601DateFormatter().date(from: "2026-01-04T00:00:00Z")!
        XCTAssertEqual(PhoneList.line(phones[0], waiting: facts, now: now), "Pixel: last synced 2 days ago, 3 swipes waiting")
        XCTAssertEqual(PhoneList.line(phones[1], waiting: facts, now: now), "iPad: never synced, 0 swipes waiting")
        XCTAssertEqual(PhoneList.line(phones[1], waiting: .unreadable("locked"), now: now), "iPad: never synced, swipes waiting could not be read")
        XCTAssertEqual(PhoneList.line(phones[1], waiting: nil, now: now), "iPad: never synced, swipes waiting not read yet")
    }

    func testEachPhoneLineSaysTheTracksItHolds() throws {
        // U1058: a phone's paired name, its answers waiting and the tracks it holds unanswered.
        let loaded = PhoneList.loaded(Self.result(Self.phones([
            Self.phone("p1", "Second phone", held: "12"),
            Self.phone("p2", "Spare", held: "1"),
            Self.phone("p3", "Older engine"),
        ])))
        let phones = try XCTUnwrap(loaded.value)
        XCTAssertEqual(phones.map(\.held), [12, 1, nil])
        let facts = Readable.value(SwipeFacts(waiting: ["p1": 2], lastApply: nil, reason: .none))
        XCTAssertEqual(PhoneList.line(phones[0], waiting: facts), "Second phone: never synced, 2 swipes waiting, 12 tracks not yet swiped")
        XCTAssertEqual(PhoneList.line(phones[1], waiting: facts), "Spare: never synced, 0 swipes waiting, 1 track not yet swiped")
        XCTAssertEqual(PhoneList.line(phones[2], waiting: facts), "Older engine: never synced, 0 swipes waiting")
        let wrong = PhoneList.loaded(Self.result(Self.phones([Self.phone("p1", "Bad", held: "\"many\"")])))
        XCTAssertNil(wrong.value)
    }

    /// A fake crate whose answers are queued per verb, recording every call.
    final class FakeCrate: @unchecked Sendable {
        private let lock = NSLock()
        private var answers: [[String]: [VerbResult]] = [:]

        func answer(_ arguments: [String], _ results: VerbResult...) {
            lock.lock()
            defer { lock.unlock() }
            answers[arguments, default: []].append(contentsOf: results)
        }

        func run(_ call: VerbCall) -> VerbResult {
            lock.lock()
            defer { lock.unlock() }
            guard var queued = answers[call.arguments], !queued.isEmpty else {
                return .launchFailed("no answer queued for \(call.arguments)")
            }
            let next = queued.removeFirst()
            answers[call.arguments] = queued
            return next
        }
    }

    /// A paired phone as the list decodes it.
    static func paired(_ id: String, _ label: String) -> PairedPhone {
        PairedPhone(phone: id, label: label, cap: "remove", pairedAt: "2026-01-01T00:00:00+00:00",
                    revokedAt: nil, lastSynced: nil)
    }

    func panel(_ fake: FakeCrate) -> SwipePanel {
        SwipePanel(run: { call in fake.run(call) })
    }

    func testRevokeRunsTheVerbAndThePhoneLeavesTheList() async throws {
        let fake = FakeCrate()
        fake.answer(SwipeVerbs.service.arguments, Self.result(Self.service(installed: true, loaded: "loaded", answering: true)))
        fake.answer(SwipeVerbs.phones.arguments, Self.result(Self.phones([Self.phone("p1", "Pixel"), Self.phone("p2", "iPad")])))
        fake.answer(["swipe", "phones", "--revoke", "p1"], Self.result(Self.phones([
            Self.phone("p1", "Pixel", revoked: "\"2026-01-03T00:00:00Z\""), Self.phone("p2", "iPad")])))
        let swipe = panel(fake)
        let before = await swipe.refresh()
        XCTAssertEqual(before.phones.value?.map(\.phone), ["p1", "p2"])
        let after = await swipe.revoke(Self.paired("p1", "Pixel"), waiting: nil) { _ in true }
        XCTAssertEqual(after.phones.value?.map(\.phone), ["p2"])
        XCTAssertNil(after.actionProblem)
        let calls = await swipe.calls
        XCTAssertEqual(calls.last?.arguments, ["swipe", "phones", "--revoke", "p1"])
    }

    func testNeverRemovesRoundTrips() async throws {
        let fake = FakeCrate()
        fake.answer(["swipe", "phones", "--cap", "p1", "mark"], Self.result(Self.phones([Self.phone("p1", "Pixel", cap: "mark")])))
        fake.answer(["swipe", "phones", "--cap", "p1", "remove"], Self.result(Self.phones([Self.phone("p1", "Pixel", cap: "remove")])))
        let swipe = panel(fake)
        let on = await swipe.setNeverRemoves("p1", true)
        XCTAssertEqual(on.phones.value?.first?.neverRemoves, true)
        let off = await swipe.setNeverRemoves("p1", false)
        XCTAssertEqual(off.phones.value?.first?.neverRemoves, false)
    }

    func testARefusingVerbShowsItsCauseAndKeepsTheList() async throws {
        let fake = FakeCrate()
        fake.answer(SwipeVerbs.service.arguments, Self.result(Self.service(installed: true, loaded: "loaded", answering: true)))
        fake.answer(SwipeVerbs.phones.arguments, Self.result(Self.phones([Self.phone("p1", "Pixel")])))
        fake.answer(["swipe", "phones", "--revoke", "p9"], Self.result("{}", cause: Self.refusal, status: 2))
        let swipe = panel(fake)
        await swipe.refresh()
        let after = await swipe.revoke(Self.paired("p9", "Gone"), waiting: nil) { _ in true }
        XCTAssertEqual(after.actionProblem,
                       "crate swipe phones --revoke refused (swipe-phone-unknown): no phone p9 was ever paired; "
                           + "read crate swipe phones for the ids")
        XCTAssertEqual(after.phones.value?.map(\.phone), ["p1"])
    }

    func testARefusedReadIsShownWithItsCause() {
        let loaded = PhoneList.loaded(Self.result("{}", cause: Self.refusal, status: 2))
        XCTAssertEqual(loaded, .problem(
            "crate swipe phones refused (swipe-phone-unknown): no phone p9 was ever paired; read crate swipe phones for the ids"))
        XCTAssertEqual(ServiceMenu.lines(ServiceReading.loaded(.setup(.unset))).first?.kind, .problem)
    }

    func testRestartUninstallsThenInstallsAndAFailedUninstallInstallsNothing() async {
        let fake = FakeCrate()
        let ok = Self.result("{\"checks\": [], \"summary\": {}}")
        fake.answer(SwipeVerbs.uninstall.arguments, ok, Self.result("{}", cause: Self.refusal, status: 2))
        fake.answer(SwipeVerbs.install(port: 9000).arguments, ok)
        let on9000 = Self.service(installed: true, loaded: "loaded", answering: true)
            .replacingOccurrences(of: "8473", with: "9000")
        fake.answer(SwipeVerbs.service.arguments, Self.result(on9000), Self.result(on9000), Self.result(on9000))
        let swipe = panel(fake)
        await swipe.refreshService()
        let first = await swipe.restart()
        XCTAssertNil(first.actionProblem)
        XCTAssertEqual(first.service.value?.state, .answering)
        let second = await swipe.restart()
        XCTAssertNotNil(second.actionProblem)
        let calls = await swipe.calls.map(\.arguments)
        // Restart keeps the port the service was read on, never crate's default.
        XCTAssertEqual(calls, [
            SwipeVerbs.service.arguments,
            SwipeVerbs.uninstall.arguments, ["swipe", "serve", "--install", "--port", "9000"],
            SwipeVerbs.service.arguments,
            SwipeVerbs.uninstall.arguments, SwipeVerbs.service.arguments,
        ])
    }

    /// R-2297: launchd settles a bootout late, so the uninstall refuses while
    /// the item is already going; a read of not loaded means install anyway.
    func testARestartWhoseUninstallRefusedButLaunchdThenReadsNotLoadedInstallsAnyway() async {
        let fake = FakeCrate()
        let up = Self.service(installed: true, loaded: "loaded", answering: true)
        let settled = Self.service(installed: true, loaded: "not loaded", answering: false)
        fake.answer(SwipeVerbs.service.arguments, Self.result(up), Self.result(settled), Self.result(up))
        fake.answer(SwipeVerbs.uninstall.arguments, Self.result("{}", cause: Self.refusal, status: 2))
        fake.answer(SwipeVerbs.install(port: 8473).arguments, Self.result("{\"checks\": [], \"summary\": {}}"))
        let swipe = panel(fake)
        await swipe.refreshService()
        let after = await swipe.restart()
        XCTAssertNil(after.actionProblem, "a bootout that settled late is not a refusal")
        XCTAssertEqual(after.service.value?.loaded, "loaded")
        XCTAssertFalse(after.serviceDown)
        XCTAssertEqual(ServiceMenu.actions(after.service, down: after.serviceDown), [.restart])
        let calls = await swipe.calls.map(\.arguments)
        XCTAssertEqual(calls, [
            SwipeVerbs.service.arguments, SwipeVerbs.uninstall.arguments, SwipeVerbs.service.arguments,
            SwipeVerbs.install(port: 8473).arguments, SwipeVerbs.service.arguments,
        ])
    }

    /// R-2297: a Restart that ends with the service not answering says it is
    /// down and offers Install, and says so until a read finds it up.
    func testARestartWhoseInstallFailsReadsTheServiceDownWithInstallOffered() async {
        let fake = FakeCrate()
        let up = Self.service(installed: true, loaded: "loaded", answering: true)
        let down = Self.service(installed: true, loaded: "not loaded", answering: false)
        fake.answer(SwipeVerbs.service.arguments, Self.result(up), Self.result(down), Self.result(down), Self.result(up))
        fake.answer(SwipeVerbs.uninstall.arguments, Self.result("{\"checks\": [], \"summary\": {}}"))
        fake.answer(SwipeVerbs.install(port: 8473).arguments, Self.result("{}", cause: Self.refusal, status: 2))
        let swipe = panel(fake)
        await swipe.refreshService()
        let after = await swipe.restart()
        XCTAssertNotNil(after.actionProblem)
        XCTAssertTrue(after.serviceDown)
        XCTAssertEqual(ServiceMenu.lines(after.service, down: after.serviceDown).first,
                       MenuLine(.problem, "Swipe service is down"))
        XCTAssertEqual(ServiceMenu.actions(after.service, down: after.serviceDown), [.install, .restart])
        let still = await swipe.refreshService()
        XCTAssertTrue(still.serviceDown, "a read that still finds it down kept the line")
        let back = await swipe.refreshService()
        XCTAssertFalse(back.serviceDown)
        XCTAssertEqual(ServiceMenu.lines(back.service, down: back.serviceDown).first?.text,
                       "Swipe service: answering on port 8473")
    }

    /// Loaded and not yet answering is not up, so a Restart reads it down.
    func testARestartReadLoadedButSilentIsDown() async {
        let fake = FakeCrate()
        let ok = Self.result("{\"checks\": [], \"summary\": {}}")
        fake.answer(SwipeVerbs.service.arguments,
                    Self.result(Self.service(installed: true, loaded: "loaded", answering: false)))
        fake.answer(SwipeVerbs.uninstall.arguments, ok)
        fake.answer(SwipeVerbs.install(port: nil).arguments, ok)
        let after = await panel(fake).restart()
        XCTAssertNil(after.actionProblem)
        XCTAssertTrue(after.serviceDown)
    }

    /// An answering service launchd could not be read for, or a reading that
    /// failed, is never called down: absence is not read as evidence.
    func testARestartReadUnknownButAnsweringOrUnreadIsNotDown() async {
        let fake = FakeCrate()
        let ok = Self.result("{\"checks\": [], \"summary\": {}}")
        fake.answer(SwipeVerbs.service.arguments,
                    Self.result(Self.service(installed: true, loaded: "unknown", answering: true)),
                    Self.result("{}", cause: Self.refusal, status: 2))
        fake.answer(SwipeVerbs.uninstall.arguments, ok, ok)
        fake.answer(SwipeVerbs.install(port: nil).arguments, ok)
        fake.answer(SwipeVerbs.install(port: 8473).arguments, ok)
        let swipe = panel(fake)
        let unknown = await swipe.restart()
        XCTAssertFalse(unknown.serviceDown)
        let unread = await swipe.restart()
        XCTAssertFalse(unread.serviceDown)
        XCTAssertEqual(ServiceMenu.lines(unread.service, down: unread.serviceDown).first?.kind, .problem)
    }

    func testAReadStartedBeforeARevokeNeverBringsTheRevokedPhoneBack() async throws {
        let fake = FakeCrate()
        let gate = DispatchSemaphore(value: 0)
        let slow = SwipePanel(run: { call in
            if call.arguments == SwipeVerbs.phones.arguments { gate.wait() }
            return fake.run(call)
        })
        fake.answer(SwipeVerbs.service.arguments, Self.result(Self.service(installed: true, loaded: "loaded", answering: true)))
        fake.answer(SwipeVerbs.phones.arguments, Self.result(Self.phones([Self.phone("p1", "Pixel"), Self.phone("p2", "iPad")])))
        fake.answer(["swipe", "phones", "--revoke", "p1"], Self.result(Self.phones([
            Self.phone("p1", "Pixel", revoked: "\"2026-01-03T00:00:00Z\""), Self.phone("p2", "iPad")])))
        let reading = Task { await slow.refresh() }
        while !(await slow.calls.contains(SwipeVerbs.phones)) { await Task.yield() }
        let revoked = await slow.revoke(Self.paired("p1", "Pixel"), waiting: nil) { _ in true }
        XCTAssertEqual(revoked.phones.value?.map(\.phone), ["p2"])
        gate.signal()
        let after = await reading.value
        XCTAssertEqual(after.phones.value?.map(\.phone), ["p2"], "the older read brought the revoked phone back")
    }

    func testAReinstallAfterARestartWhoseInstallFailedKeepsTheLoginItemsPort() async {
        let fake = FakeCrate()
        let on9000 = Self.service(installed: true, loaded: "loaded", answering: true)
            .replacingOccurrences(of: "8473", with: "9000")
        let gone = Self.service(installed: false, loaded: "not loaded", answering: false)
        fake.answer(SwipeVerbs.service.arguments, Self.result(on9000), Self.result(gone), Self.result(on9000))
        fake.answer(SwipeVerbs.uninstall.arguments, Self.result("{\"checks\": [], \"summary\": {}}"))
        fake.answer(SwipeVerbs.install(port: 9000).arguments,
                    Self.result("{}", cause: Self.refusal, status: 2), Self.result("{\"checks\": [], \"summary\": {}}"))
        let swipe = panel(fake)
        await swipe.refreshService()
        let failed = await swipe.restart()
        XCTAssertNotNil(failed.actionProblem)
        XCTAssertEqual(ServiceMenu.actions(failed.service), [.install])
        let again = await swipe.install()
        XCTAssertNil(again.actionProblem, "the reinstall left the login item's port")
        XCTAssertEqual(again.service.value?.port, 9000)
    }

    // MARK: pairing

    func testTheQRCodeEncodesTheCodeTheVerbReturned() async throws {
        let fake = FakeCrate()
        fake.answer(["swipe", "pair", "--cap", "mark"], Self.result(
            "{\"checks\": [], \"summary\": {\"code\": \"40217736\", \"expires\": \"2026-01-01T00:05:00Z\", \"cap\": \"mark\"}}"))
        let state = await panel(fake).pair(.mark)
        let code = try XCTUnwrap(state.pairing?.value)
        XCTAssertEqual(code.shown, "4021 7736")
        XCTAssertEqual(code.payload, "40217736")
        XCTAssertEqual(try Self.scanned(code.payload), "40217736")
    }

    func testAPairingCodeThatIsNotEightDigitsIsAProblem() {
        let loaded = PairingCode.loaded(Self.result(
            "{\"checks\": [], \"summary\": {\"code\": \"4021\", \"expires\": \"x\", \"cap\": \"mark\"}}"))
        XCTAssertEqual(loaded, .problem("crate swipe pair printed what this app cannot read: the code is not eight digits"))
    }

    /// What a QR detector reads off the image drawn for `payload`.
    static func scanned(_ payload: String) throws -> String? {
        let image = try XCTUnwrap(PairingQR.image(payload))
        let detector = try XCTUnwrap(CIDetector(
            ofType: CIDetectorTypeQRCode, context: nil, options: [CIDetectorAccuracy: CIDetectorAccuracyHigh]))
        let features = detector.features(in: CIImage(cgImage: image)).compactMap { $0 as? CIQRCodeFeature }
        return features.first?.messageString
    }

    // MARK: the fixtures the real verbs wrote

    func testTheRealVerbsFixturesDecode() throws {
        let service = ServiceReading.loaded(CrateRunner.read(try Fixtures.data("swipe_installed"), status: 0, stderr: ""))
        XCTAssertEqual(service.value?.state, .answering)
        XCTAssertEqual(service.value?.address, "https://fixture-mac.example.ts.net")
        let phones = PhoneList.loaded(CrateRunner.read(try Fixtures.data("swipe_phones"), status: 0, stderr: ""))
        XCTAssertEqual(phones.value?.map(\.label), ["Fixture phone"])
        XCTAssertNotNil(phones.value?.first?.lastSynced)
        XCTAssertEqual(phones.value?.first?.held, 1)
        let pairing = PairingCode.loaded(CrateRunner.read(try Fixtures.data("swipe_pair"), status: 0, stderr: ""))
        XCTAssertEqual(pairing.value?.cap, "mark")
        XCTAssertEqual(try Self.scanned(try XCTUnwrap(pairing.value).payload), pairing.value?.code)
    }
}
