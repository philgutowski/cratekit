import Foundation
import XCTest

@testable import CrateEngine

/// The paired playlists' gates and the pass that leaves them waiting (U1089),
/// over envelopes tests/test_app_pair_fixtures.py writes from the real verbs.
final class PairGateTests: XCTestCase {
    private func result(_ name: String) throws -> VerbResult {
        let data = try Fixtures.data(name)
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        return CrateRunner.read(data, status: Int32(code), stderr: "")
    }

    private func screen(_ name: String) throws -> GateScreen {
        guard case .envelope(let envelope, _, _) = try result(name) else {
            throw GateScreen.ReadError.malformed("\(name) is not an envelope")
        }
        return try GateScreen.read(envelope)
    }

    /// Crate answering each call with the next fixture, every call kept.
    private final class Fake: @unchecked Sendable {
        private let lock = NSLock()
        private var queue: [VerbResult]
        private var calls: [VerbCall] = []

        init(_ queue: [VerbResult]) { self.queue = queue }

        func run(_ call: VerbCall) -> VerbResult {
            lock.lock()
            defer { lock.unlock() }
            calls.append(call)
            return queue.isEmpty ? .launchFailed("no fixture left") : queue.removeFirst()
        }

        var seen: [VerbCall] {
            lock.lock()
            defer { lock.unlock() }
            return calls
        }
    }

    private func opened(_ fixture: String, then: [String]) async throws -> (GateSession, Fake) {
        let fake = Fake(try ([fixture] + then).map(result))
        let made = GateSession(run: { call, _ in fake.run(call) })
        let phase = await made.open("run-fixture")?.value
        guard case .showing = phase else {
            XCTFail("\(fixture) was not shown: \(String(describing: phase))")
            return (made, fake)
        }
        return (made, fake)
    }

    // MARK: the screens

    func testTheRekordboxPairGateSaysEachTwinsTracksAddedTakenOffAndQueued() throws {
        let read = try screen("run_show_pair_rekordbox")
        XCTAssertEqual(read.name, GateScreen.pairRekordboxGate)
        let summary = try XCTUnwrap(read.summary)
        XCTAssertEqual(summary.headline.first,
            "1 playlist pair changes in rekordbox: 1 track added, 1 track the library lacks queued for download.")
        XCTAssertEqual(summary.tracks, [
            "My Sunset, paired with Sunset Warmup: Title t3, by Artist t3 added;"
                + " Title t-missing, by Artist t-missing queued for download",
        ])
        // Shown before the pass rehearsed it: no Approve, and the window says why (R-2595).
        XCTAssertEqual(read.verdict, .noRehearsal)
        XCTAssertEqual(summary.verdict, "No rehearsal of this plan was kept.")
        XCTAssertEqual(summary.blocked, GateSummary.pairNotApplied)
        XCTAssertEqual(read.offeredOptions, ["skip"])
        XCTAssertNil(read.defaultOption)
        XCTAssertTrue(read.unavailable("apply")?.contains("rekordbox playlist changes only over a rehearsal") == true)
        XCTAssertNil(read.unavailable("skip"))
        // Nothing kept, so no kept line.
        XCTAssertFalse(summary.headline.contains { $0.contains("kept,") }, "\(summary.headline)")
        XCTAssertEqual(read.confirmation("apply")?.title, "Approve these rekordbox playlist changes?")
    }

    func testARehearsedPairGateWithKeptRowsCountsThemAndListsEachUnderItsPlaylist() throws {
        let read = try screen("run_show_pair_rekordbox_kept")
        XCTAssertEqual(read.verdict, .equal)
        let summary = try XCTUnwrap(read.summary)
        XCTAssertEqual(summary.headline, [
            "1 playlist pair changes in rekordbox: 1 track taken off.",
            "2 rows kept, relinked to a new release: the account no longer lists their tracks, so they are not taken off.",
            "1 row kept, withdrawn by the service: the account no longer lists its track, so it is not taken off.",
        ])
        XCTAssertEqual(summary.tracks, [
            "Opener, paired with GIG READY Opener: Title t4 taken off; a track kept, relinked to a new release;"
                + " another track kept, relinked to a new release; Title t3 kept, withdrawn by the service",
        ])
        XCTAssertEqual(summary.verdict, "The rehearsal is equal to this plan.")
        XCTAssertNil(summary.blocked)
        XCTAssertNil(read.unavailable("apply"))
        XCTAssertEqual(read.offeredOptions, ["skip", "apply"])
        XCTAssertEqual(read.defaultOption, "apply")
        // The verdict is said first, never again among the facts.
        XCTAssertFalse(read.facts.contains {
            if case .list(let key, _) = $0 { return key == GateScreen.verdictFact }
            return false
        })
    }

    /// The kept fixture with `old` replaced by `new`, which must occur.
    private func kept(replacing old: String, with new: String) throws -> GateScreen {
        let text = try XCTUnwrap(String(data: Fixtures.data("run_show_pair_rekordbox_kept"), encoding: .utf8))
        XCTAssertTrue(text.contains(old), "the fixture holds no \(old)")
        let data = Data(text.replacingOccurrences(of: old, with: new).utf8)
        guard case .envelope(let envelope, _, _) = CrateRunner.read(data, status: 2, stderr: "") else {
            throw GateScreen.ReadError.malformed("not an envelope")
        }
        return try GateScreen.read(envelope)
    }

    func testAPairGateApprovesOnlyOverAnEqualRehearsalOrOneNotRequired() throws {
        let equal = "\"verdict\": \"equal\""
        for (word, allowed) in [("skipped", true), ("failed", false), ("none", false),
                                ("differs-in-writes", false), ("differs-in-paths", false)] {
            let read = try kept(replacing: equal, with: "\"verdict\": \"\(word)\"")
            XCTAssertEqual(read.unavailable("apply") == nil, allowed, word)
            XCTAssertEqual(read.summary?.blocked == nil, allowed, word)
            XCTAssertEqual(read.offeredOptions.contains("apply"), allowed, word)
            XCTAssertNil(read.unavailable("skip"), word)
        }
        // A screen that lost its verdict reads as unknown, never as equal.
        let lost = try kept(replacing: "\"rehearsal_verdict\":", with: "\"rehearsal_verdict_gone\":")
        XCTAssertEqual(lost.verdict, .unrecognised("not shown"))
        XCTAssertNotNil(lost.unavailable("apply"))
        XCTAssertEqual(lost.summary?.blocked, GateSummary.pairNotApplied)
    }

    func testAKeptCountOffACutItemsListIsSaidAsNotShownNeverAsNone() throws {
        let shown: [String: JSONValue] = try JSONDecoder().decode(JSONValue.self, from: Data("""
            {"pairs to sync": [{"pair": "a", "account": "Warmup", "twin": "Warmup twin",
              "rekordbox_adds": 0, "rekordbox_removes": 1, "account_adds": 0, "account_removes": 0,
              "acquire": 0, "on_hold": 0, "writes": true}],
             "kept, withdrawn by the service": ["'Warmup': B - b (t2), withdrawn"],
             "items": [{"pair": "a", "side": "rekordbox", "action": "remove", "artist": "A", "title": "a"}]}
            """.utf8)).objectValue ?? [:]
        let cut: JSONValue = .object(["lists": .object(["items": .object(["kept": .number(1), "left_out": .number(3)])])])
        let summary = GateSummary.pairs(shown, cut: cut, rekordbox: true, verdict: .equal)
        XCTAssertTrue(summary.headline.contains(
            "How many rows are kept, withdrawn by the service is not shown here; Details has the plan."), "\(summary.headline)")
        XCTAssertFalse(summary.headline.contains { $0.contains("relinked") }, "\(summary.headline)")
    }

    func testTheAccountPairGateSaysTheAccountSideOnly() throws {
        let read = try screen("run_show_pair_account")
        XCTAssertEqual(read.name, GateScreen.pairAccountGate)
        let summary = try XCTUnwrap(read.summary)
        XCTAssertEqual(summary.headline.first, "1 playlist pair changes on the account: 1 track taken off.")
        XCTAssertEqual(summary.tracks, ["Sunset Warmup, paired with My Sunset: Title t2, by Artist t2 taken off"])
        // The account half carries no rehearsal, so nothing is read or blocked by one.
        XCTAssertNil(read.verdict)
        XCTAssertNil(summary.verdict)
        XCTAssertNil(summary.blocked)
        XCTAssertNil(read.unavailable("apply"))
    }

    // MARK: an order alone (U1224)

    func testAnOrderMadeOnTidalSaysHowManyRekordboxTracksMoveNeverNoTrackChanges() throws {
        let summary = try XCTUnwrap(try screen("run_show_pair_order_rekordbox").summary)
        XCTAssertEqual(summary.headline.first, "1 playlist pair changes in rekordbox: 2 tracks moved to another place.")
        XCTAssertEqual(summary.tracks, ["My Sunset, paired with Sunset Warmup: 2 tracks moved to another place"])
    }

    func testAnOrderMadeInRekordboxSaysHowManyAccountTracksMove() throws {
        let read = try screen("run_show_pair_order_account")
        XCTAssertEqual(read.name, GateScreen.pairAccountGate)
        let summary = try XCTUnwrap(read.summary)
        XCTAssertEqual(summary.headline.first, "1 playlist pair changes on the account: 1 track moved to another place.")
        XCTAssertEqual(summary.tracks, ["Sunset Warmup, paired with My Sunset: 1 track moved to another place"])
    }

    // MARK: a rename (U1238)

    func testATwinRenamedAsOnTheAccountIsSaidWithItsNewNameNeverNoTrackChanges() throws {
        let summary = try XCTUnwrap(try screen("run_show_pair_rename_rekordbox").summary)
        XCTAssertEqual(summary.headline.first, "1 playlist pair changes in rekordbox: 1 playlist renamed.")
        XCTAssertEqual(summary.tracks, ["My Sunset, paired with Sunset Warmup: renamed to Sunset Warmup"])
    }

    /// One pair's screen as an older crate wrote it, with no count of moved tracks.
    private func older(_ items: String, cut: JSONValue? = nil, rekordbox: Bool = true) throws -> GateSummary {
        let shown = try JSONDecoder().decode(JSONValue.self, from: Data("""
            {"pairs to sync": [{"pair": "a", "account": "Warmup", "twin": "Warmup twin",
              "rekordbox_adds": 0, "rekordbox_removes": 0, "account_adds": 0, "account_removes": 0,
              "acquire": 0, "on_hold": 0, "writes": true}], "items": \(items)}
            """.utf8)).objectValue ?? [:]
        return GateSummary.pairs(shown, cut: cut, rekordbox: rekordbox)
    }

    func testAnOlderPlanWithAnOrderAndNoCountSaysTheOrderChanges() throws {
        let order = #"[{"pair": "a", "side": "rekordbox", "action": "order", "tracks": 9}]"#
        let summary = try older(order)
        XCTAssertEqual(summary.headline, ["1 playlist pair changes in rekordbox: the order of 1 playlist changed."])
        XCTAssertEqual(summary.tracks, [
            "Warmup twin, paired with Warmup: its order changed, by how many tracks is not shown here",
        ])
        // The other side's gate, whose order stands, says nothing moved there.
        let other = try older(order, rekordbox: false)
        XCTAssertEqual(other.headline,
            ["No track changes on the account; approving records 1 playlist pair as synced on this side."])
        XCTAssertEqual(other.tracks, ["Warmup, paired with Warmup twin: no track changes on this side"])
    }

    func testAnOlderPlanCutShortSaysTheOrderIsNotShownNeverNoTrackChanges() throws {
        let cut: JSONValue = .object(["lists": .object(["items": .object(["kept": .number(0), "left_out": .number(3)])])])
        let summary = try older("[]", cut: cut)
        XCTAssertEqual(summary.headline,
            ["Whether a track changes place in rekordbox is not shown here; Details says how to see the whole plan."])
        XCTAssertEqual(summary.tracks.first,
            "Warmup twin, paired with Warmup: whether its order changes is not shown here")
    }

    func testAScreenWithoutThePairsFactSaysItIsNotShownNeverNothing() {
        let summary = GateSummary.pairs([:], cut: nil, rekordbox: true)
        XCTAssertTrue(summary.headline.first?.contains("not shown here") == true, "\(summary.headline)")
        XCTAssertTrue(summary.tracks.isEmpty)
    }

    func testAHoldIsSaidAndNeverCountedAsQueued() throws {
        let shown: [String: JSONValue] = try JSONDecoder().decode(JSONValue.self, from: Data("""
            {"pairs to sync": [{"pair": "a", "account": "Warmup", "twin": "Warmup twin",
              "rekordbox_adds": 0, "rekordbox_removes": 0, "account_adds": 0, "account_removes": 0,
              "acquire": 0, "on_hold": 3, "writes": true}],
             "left out": ["b: its account read lags"], "items": []}
            """.utf8)).objectValue ?? [:]
        let summary = GateSummary.pairs(shown, cut: nil, rekordbox: true)
        XCTAssertTrue(summary.headline.contains(
            "3 tracks the library lacks stay held for your choice and are not queued."), "\(summary.headline)")
        XCTAssertTrue(summary.headline.contains("1 pair is left for the next sync; Details says why."))
        XCTAssertEqual(summary.tracks, ["Warmup twin, paired with Warmup: 3 tracks held for your choice"])
    }

    // MARK: the answer

    func testAnApproveCarriesTheCeilingTheScreenNamesTheDigestAndTheAppActor() async throws {
        let (made, fake) = try await opened(
            "run_show_pair_rekordbox_kept", then: ["decide_pair_next_gate", "run_show_pair_account"])
        let shown = try XCTUnwrap(made.phase.shownScreen)
        XCTAssertEqual(shown.callArguments, ["--calls", "500"])
        guard case .sent(let task) = made.answer("apply", confirmedOn: shown) else {
            return XCTFail("apply was not sent")
        }
        let after = await task.value
        let decide = try XCTUnwrap(fake.seen.first { $0.arguments.contains("decide") })
        XCTAssertEqual(decide.arguments, [
            "--calls", "500", "--progress", "json", "run", "decide", shown.runId, GateScreen.pairRekordboxGate,
            "apply", "--actor", "app", "--expect-digest", try XCTUnwrap(shown.digest), "--continue",
        ])
        // THE RUN'S NEXT APPROVAL IS SHOWN NEXT, so the pair sync is finished in this window.
        guard case .showing(let next, let note) = after else { return XCTFail("the next gate was not shown: \(after)") }
        XCTAssertEqual(next.name, GateScreen.pairAccountGate)
        XCTAssertEqual(note?.said, "Your answer was recorded. This run asks one more approval, shown here.")
        XCTAssertEqual(made.answersSent.count, 1)
        // The second gate is answerable from here, bound to its own digest.
        XCTAssertNil(next.unavailable("apply"))
    }

    func testAPlanThatMovedSinceItWasShownReloadsAndAnswersNothing() async throws {
        let (made, fake) = try await opened(
            "run_show_pair_rekordbox_kept", then: ["decide_moved", "run_show_pair_rekordbox_kept"])
        guard case .sent(let task) = made.answer("apply", confirmedOn: made.phase.shownScreen) else {
            return XCTFail("not sent")
        }
        guard case .showing(let again, let note) = await task.value else { return XCTFail("not shown again") }
        XCTAssertEqual(again.name, GateScreen.pairRekordboxGate)
        XCTAssertTrue(note?.said.contains("plan changed") == true)
        XCTAssertEqual(fake.seen.filter { $0.arguments.contains("decide") }.count, 1)
        XCTAssertEqual(made.answersSent.count, 1)
    }

    func testACeilingFactThatIsNotAWholeCountPassesNothing() {
        XCTAssertEqual(GateScreen.callArguments(nil), [])
        XCTAssertEqual(GateScreen.callArguments(.object(["calls": .number(0)])), [])
        XCTAssertEqual(GateScreen.callArguments(.object(["calls": .number(2.5)])), [])
        XCTAssertEqual(
            GateScreen.callArguments(.object(["calls": .number(900), "calls_per_hour": .number(1000)])),
            ["--calls", "900", "--calls-per-hour", "1000"])
    }

    // MARK: the pass

    func testAPassWithNothingNewAndPairsWaitingSaysThePairs() throws {
        let ending = SyncEnding(try result("sync_land_pairs"))
        guard case .nothingToLand(_, _, let pairs) = ending else { return XCTFail("\(ending)") }
        let found = try XCTUnwrap(pairs)
        XCTAssertEqual(found.state, SyncPairs.waitingState)
        XCTAssertEqual(found.waiting, 2)
        XCTAssertEqual(found.run, "run-pairs")
        XCTAssertEqual(found.gate, GateScreen.pairRekordboxGate)
        XCTAssertEqual(found.held, ["Peak twin: 2"])
        // The pass's own warning (sync all's unasked favourites) is counted after the pairs.
        XCTAssertEqual(ending.said.sentence,
            "Nothing new landed. 2 playlist pairs wait for your approval. The pass reported 1 warning; Details has each.")
        XCTAssertEqual(ending.said.step, found.step)
        XCTAssertEqual(ending.lastWords, "nothing new, playlist pairs waiting")
        let notice = SyncWatch.notice(ending)
        XCTAssertEqual(notice.title, "Cratekit: sync finished, playlist pairs wait for your approval")
        XCTAssertEqual(notice.body, "2 playlist pairs wait for your approval. Nothing new landed; Details has the warnings.")
    }

    func testAPassThatPlannedNoPairsSaysNoneAsBefore() throws {
        let ending = SyncEnding(try result("sync_land_nothing"))
        XCTAssertNil(ending.pairs)
        XCTAssertEqual(ending.said.sentence, "The sync found nothing new.")
    }

    func testPairsAlreadyTheSameListWaitForNothing() {
        let same = SyncPairs(state: SyncPairs.sameState, waiting: 0, run: nil, gate: nil)
        XCTAssertFalse(same.waitsForYou)
        XCTAssertNil(same.sentence)
        let ending = SyncEnding.nothingToLand(step: "missing", pairs: same)
        XCTAssertEqual(ending.said.sentence, "The sync found nothing new.")
        XCTAssertEqual(SyncWatch.notice(ending).title, "Cratekit: sync finished, nothing new")
    }

    func testALandingNoticeNamesThePairsWaitingBesideIt() {
        let pairs = SyncPairs(state: SyncPairs.waitingState, waiting: 1, run: "run-p", gate: GateScreen.pairRekordboxGate)
        let ending = SyncEnding.atGate(gate: "intake.land.native", run: "land-run", rehearsal: "equal", steps: [], pairs: pairs)
        XCTAssertTrue(ending.said.sentence.hasSuffix("1 playlist pair waits for your approval."), ending.said.sentence)
        XCTAssertTrue(SyncWatch.notice(ending).body.hasSuffix("1 playlist pair waits for your approval."))
    }

    // MARK: a pair run answered in part (U1107)

    private func answered(openable: Bool?) -> SyncPairs? {
        var pairs: [String: JSONValue] = [
            "state": .string(SyncPairs.answeredState), "waiting": .null, "run": .string("run-p"),
            "gate": .string(GateScreen.pairRekordboxGate),
            "clears": .string("crate run decide run-p sync.pair.rekordbox skip"),
            "message": .string("pair run run-p waits at sync.pair.rekordbox, answered in part"),
        ]
        if let openable { pairs["openable"] = .bool(openable) }
        return SyncPairs.of(.object(["pairs": .object(pairs)]))
    }

    func testARunAnsweredInPartWithAGateOpenIsAnApprovalToOpen() throws {
        let pairs = try XCTUnwrap(answered(openable: true))
        XCTAssertTrue(pairs.waitsForYou)
        XCTAssertNil(pairs.stuck)
        XCTAssertEqual(pairs.sentence, "Playlist pairs wait for your approval.")
        XCTAssertNotNil(pairs.step)
        let ending = SyncEnding.nothingToLand(step: "missing", pairs: pairs)
        XCTAssertEqual(SyncWatch.notice(ending).title, "Cratekit: sync finished, playlist pairs wait for your approval")
    }

    func testARunAnsweredInPartWithNoGateOpenSaysWhatIsStuckAndTheCommandNotAnApproval() throws {
        for openable in [false, nil] as [Bool?] {
            let pairs = try XCTUnwrap(answered(openable: openable))
            XCTAssertFalse(pairs.waitsForYou)
            XCTAssertNil(pairs.step)
            let sentence = try XCTUnwrap(pairs.sentence)
            XCTAssertFalse(sentence.contains("wait for your approval"), sentence)
            XCTAssertTrue(sentence.hasPrefix("Playlist pairs are stuck: pair run run-p waits at sync.pair.rekordbox"))
            XCTAssertTrue(sentence.contains("Run crate run decide run-p sync.pair.rekordbox skip to clear it"))
            let ending = SyncEnding.nothingToLand(step: "missing", pairs: pairs)
            XCTAssertEqual(ending.said.sentence, "Nothing new landed. " + sentence)
            XCTAssertNil(ending.said.step)
            let notice = SyncWatch.notice(ending)
            XCTAssertEqual(notice.title, "Cratekit: sync finished, playlist pairs are stuck")
            XCTAssertEqual(notice.body, ending.said.sentence)
            XCTAssertEqual(ending.lastWords, "nothing new, playlist pairs stuck")
        }
    }
}
