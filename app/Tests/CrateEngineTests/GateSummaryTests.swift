import Foundation
import XCTest

@testable import CrateEngine

/// The gate window's plain summary (U1064): the landing and the swipe apply
/// read as a few lines, every fact kept under Details, and nothing about
/// what is answered or sent changed by it.
final class GateSummaryTests: XCTestCase {
    private func envelope(_ data: Data) throws -> Envelope {
        let code = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["exit_code"]?.numberValue)
        guard case .envelope(let made, _, _) = CrateRunner.read(data, status: Int32(code), stderr: "") else {
            throw GateScreen.ReadError.malformed("not an envelope")
        }
        return made
    }

    private func screen(_ name: String) throws -> GateScreen {
        try GateScreen.read(envelope(Fixtures.data(name)))
    }

    /// A fixture with one piece of its text replaced, which must occur.
    private func screen(_ name: String, replacing old: String, with new: String) throws -> GateScreen {
        let text = try XCTUnwrap(String(data: Fixtures.data(name), encoding: .utf8))
        XCTAssertTrue(text.contains(old), "\(name) holds no \(old)")
        return try GateScreen.read(envelope(Data(text.replacingOccurrences(of: old, with: new).utf8)))
    }

    // MARK: the landing

    func testALandingOfTwoScoredAddsNamesEachTrackAndItsVocalTag() throws {
        let made = try XCTUnwrap(screen("run_show_landing_tags").summary)
        XCTAssertEqual(made.headline, [
            "3 tracks are added to the collection, in the playlist 2026-09-29_favourites under INBOX.",
            "The files move into the folder 09_29_26 favourites.",
        ])
        XCTAssertTrue(made.tracks.contains("01A - 124 - Midnight, by Probe, gets the vocal tag"), "\(made.tracks)")
        XCTAssertTrue(made.tracks.contains("01A - 124 - One, by Probe"), "\(made.tracks)")
        XCTAssertEqual(made.verdict, "The rehearsal is equal to this plan.")
        XCTAssertNil(made.blocked)
    }

    func testALandingRowWithDriftGetsTheDynTagInWords() throws {
        let made = try XCTUnwrap(screen("run_show_landing_tags").summary)
        XCTAssertTrue(
            made.tracks.contains("01A - 124 - Drift, by Probe, gets the dyn tag, since its tempo moves"),
            "\(made.tracks)")
        XCTAssertEqual(made.tracks.count, 3)
    }

    func testALandingWithNoVocalTagSaysSoAndKeepsWhy() throws {
        let shown = try screen("run_show_landing_equal")
        let made = try XCTUnwrap(shown.summary)
        XCTAssertEqual(made.headline.first, "1 track is added to the collection, in the playlist 2026-09-29_favourites under INBOX.")
        XCTAssertTrue(made.headline.contains("No track gets the vocal tag; Details says why."))
        XCTAssertEqual(made.tracks, ["01A - 124 - One, by Probe"])
        XCTAssertTrue(shown.detailLines.contains { $0.hasPrefix("vox My Tag: none, the library has no vocal calibration") })
    }

    func testAWritesLandingSaysSoAndOffersNoApply() throws {
        let shown = try screen("run_show_landing_writes")
        let made = try XCTUnwrap(shown.summary)
        XCTAssertEqual(made.verdict, "The rehearsal differs from this plan in what is written.")
        XCTAssertNotNil(made.blocked)
        XCTAssertEqual(shown.offeredOptions, ["abort"])
        XCTAssertNil(shown.defaultOption)
        XCTAssertNotNil(shown.unavailable("apply"), "the engine's own guard is unchanged")
    }

    func testAnUnknownVerdictWordOffersNoApply() throws {
        let shown = try screen(
            "run_show_landing_equal", replacing: "\"verdict\": \"equal\"", with: "\"verdict\": \"sideways\"")
        let made = try XCTUnwrap(shown.summary)
        XCTAssertEqual(made.verdict, "The rehearsal's verdict is sideways, which this app does not know.")
        XCTAssertNotNil(made.blocked)
        XCTAssertEqual(shown.offeredOptions, ["abort"])
        XCTAssertNil(shown.defaultOption)
    }

    func testEachLandingVerdictOffersApplyExactlyWhereTheEngineLetsTheAppApply() throws {
        for (name, applies) in [
            ("run_show_landing_equal", true), ("run_show_landing_paths", true),
            ("run_show_landing_writes", false), ("run_show_landing_none", false),
            ("run_show_landing_skipped", true),
        ] {
            let shown = try screen(name)
            XCTAssertEqual(shown.offeredOptions, applies ? ["abort", "apply"] : ["abort"], name)
            XCTAssertEqual(shown.defaultOption, applies ? "apply" : nil, name)
            XCTAssertEqual(shown.summary?.blocked == nil, applies, name)
        }
    }

    // MARK: the answer is unchanged

    func testTheSummaryLeavesWhatIsAnsweredAndSentAsItWas() throws {
        for name in GateTests.screens + ["run_show_landing_tags"] {
            let shown = try screen(name)
            for option in shown.options {
                // Offered exactly when answerable on a summarised gate, and on a
                // gate the app never applies (U1186); every option stays on any
                // other, disabled where it cannot be answered.
                let offered = shown.offeredOptions.contains(option)
                let filtered = shown.summary != nil || shown.neverApplied != nil
                XCTAssertEqual(offered, !filtered || shown.unavailable(option) == nil, "\(name) \(option)")
            }
            XCTAssertEqual(Set(shown.offeredOptions).isSubset(of: Set(shown.options)), true, name)
        }
        let equal = try screen("run_show_landing_equal")
        XCTAssertEqual(equal.digest, "digest-fixture-1")
        // The confirm says the act and what happens; the gate, run and digest stay in Details (U1083).
        XCTAssertEqual(
            equal.confirmation("apply"),
            GateConfirmation(
                title: "Approve this landing?",
                message: try XCTUnwrap(equal.summary?.headline.first) + " This changes the rekordbox library.",
                button: "Approve"))
        XCTAssertNil(equal.unavailable("apply"))
    }

    // MARK: the fallback and Details

    func testAGateWithNoMappingFallsBackToItsFacts() throws {
        let shown = try screen("run_show_other_verb")
        XCTAssertNil(shown.summary)
        XCTAssertEqual(shown.offeredOptions.sorted(), shown.options.sorted())
        XCTAssertNil(try screen("run_show_missing").summary, "a screen not kept is not summarised")
        // A landing whose screen was not kept is never read as nothing added.
        let lost = try screen(
            "run_show_landing_equal", replacing: "\"screen_missing\": null",
            with: "\"screen_missing\": {\"reason\": \"no screen was kept\", \"command\": \"crate run show id-fixture-1\"}")
        XCTAssertNil(lost.summary)
        XCTAssertNotNil(lost.unavailable("apply"))
    }

    func testDetailsHoldEveryFactTheFixtureCarries() throws {
        for name in GateTests.screens + ["run_show_landing_tags"] {
            let data = try Fixtures.data(name)
            let gate = try XCTUnwrap(JSONDecoder().decode(JSONValue.self, from: data)["data"]?["summary"]?["gate"])
            let shown = try screen(name)
            let details = shown.detailLines
            for (key, value) in gate["shown"]?.objectValue ?? [:] {
                if key == GateScreen.verdictFact {
                    XCTAssertTrue(details.contains(try XCTUnwrap(shown.verdict).words), name)
                    continue
                }
                XCTAssertTrue(details.contains { $0.hasPrefix("\(key):") }, "\(name) lost \(key)")
                for item in value.arrayValue ?? [] {
                    XCTAssertTrue(details.contains("  " + GateScreen.text(item)), "\(name) lost an item of \(key)")
                }
            }
            if let digest = shown.digest { XCTAssertTrue(details.contains("digest: \(digest)"), name) }
            XCTAssertTrue(details.contains { $0.contains(shown.runId) }, name)
        }
    }

    // MARK: the swipe apply

    /// The swipe apply gate as `apply_cli.facts` and `shown_plan` put it, with
    /// three energy answers, one already at its band, and a kept one.
    static let swipeShown = """
        {"offered": [], "to finish": [], "favourites": [], "genres": [], "vocals": [],
         "energy bands": ["A - One: /x/1 (medium: energy 4 to 4, marked set by hand, leaves House / Funky House / Disco / Med, joins Deep House / Med)",
                          "B - Two: /x/2 (high: energy 3 to 7, marked set by hand, leaves House / Low, joins House / High)",
                          "C - Three: /x/3 (low: energy 6 to 2, marked set by hand, leaves Disco / Med, joins Disco / Low)"],
         "kept": ["D - Four: /x/4 (held)"], "digest": "sha256:abc", "count": 4,
         "items": [
          {"action": "energy", "artist": "A", "title": "One", "chosen": "medium",
           "change": "energy 4 to 4, marked set by hand, leaves House / Funky House / Disco / Med, joins Deep House / Med"},
          {"action": "energy", "artist": "B", "title": "Two", "chosen": "high",
           "change": "energy 3 to 7, marked set by hand, leaves House / Low, joins House / High"},
          {"action": "energy", "artist": "C", "title": "Three", "chosen": "low",
           "change": "energy 6 to 2, marked set by hand, leaves Disco / Med, joins Disco / Low"},
          {"action": "kept", "artist": "D", "title": "Four"}]}
        """

    private func swipe(_ shown: String, cut: String = "null") throws -> GateScreen {
        let data = """
            {"checks": [], "summary": {"run_id": "id-fixture-1", "verb": "swipe.apply",
             "open_gate": "\(GateScreen.swipeApplyGate)", "gate": {
              "name": "\(GateScreen.swipeApplyGate)", "options": ["apply", "abort"], "kind": "open",
              "prompt": "Apply these answers?", "explicit": true, "writes_database": true,
              "digest": "digest-fixture-1", "screen_missing": null, "cut": \(cut), "shown": \(shown)}}}
            """
        return try GateScreen.read(envelope(SwipeTests.envelope(data, verb: "run.show")))
    }

    func testTheSwipeApplySaysWhatHappensAndEachTrackInWords() throws {
        let shown = try swipe(Self.swipeShown)
        let made = try XCTUnwrap(shown.summary)
        XCTAssertEqual(made.headline, [
            "3 tracks take the energy band you chose; 1 already at it is only marked as set by hand;"
                + " each moves to the folder its genre now names.",
        ])
        XCTAssertEqual(made.tracks, [
            "One, by A: medium energy, already at it, marked as set by hand, moves from"
                + " House / Funky House / Disco / Med to Deep House / Med",
            "Two, by B: high energy, moves from House / Low to House / High",
            "Three, by C: low energy, moves from Disco / Med to Disco / Low",
        ])
        XCTAssertNil(made.verdict)
        XCTAssertEqual(shown.offeredOptions, ["abort", "apply"])
        XCTAssertEqual(shown.defaultOption, "apply")
        XCTAssertTrue(shown.detailLines.contains("kept:"))
        XCTAssertTrue(shown.detailLines.contains("energy: 3"), "the counts stay under Details")
    }

    func testTheSwipeApplyDropsItsZerosAndSaysACutList() throws {
        let cut = "{\"limit\": 2, \"lists\": {\"items\": {\"kept\": 4, \"left_out\": 31}}}"
        let made = try XCTUnwrap(try swipe(Self.swipeShown, cut: cut).summary)
        XCTAssertFalse(made.headline.joined().contains("0 "), "\(made.headline)")
        XCTAssertEqual(made.tracks.last, "and 31 more tracks, which this screen left out")
        let nothing = try XCTUnwrap(try swipe(
            "{\"offered\": [], \"to finish\": [], \"favourites\": [], \"genres\": [], \"vocals\": [],"
                + " \"energy bands\": [], \"digest\": \"sha256:abc\", \"count\": 0, \"items\": []}").summary)
        XCTAssertEqual(nothing.headline, ["This apply changes no track; it settles the swipes waiting."])
    }

    func testEachSwipeKindIsSaidInWords() throws {
        let items = """
            [{"action": "offered", "artist": "A", "title": "One"},
             {"action": "favourite", "artist": "B", "title": "Two", "month": "2026-11"},
             {"action": "genre", "artist": "C", "title": "Three", "chosen": "Deep House"},
             {"action": "vocals", "artist": "D", "title": "Four"},
             {"action": "vocals", "artist": null, "title": "Six"},
             {"action": "vocals", "artist": "G", "title": "Seven"},
             {"action": "marked", "artist": "E", "title": "Five"}]
            """
        let made = try XCTUnwrap(try swipe(
            "{\"offered\": [\"A - One: /x/1\"], \"to finish\": [], \"favourites\": [\"B - Two: /x/2\"],"
                + " \"genres\": [\"C - Three: /x/3\"], \"vocals\": [\"D - Four: /x/4 (no: takes off vox, male vox)\","
                + " \" - Six: /x/6 (yes: vox)\"],"
                + " \"energy bands\": [], \"digest\": \"sha256:abc\", \"count\": 5, \"items\": \(items)}").summary)
        XCTAssertEqual(made.headline, [
            "1 disliked track leaves the collection, its file moved to the volume's Trash.",
            "1 track becomes a favourite.",
            "1 track takes the genre you chose.",
            "2 tracks take the vocals answer you chose.",
            "1 dislike is only marked; nothing is removed for it.",
        ])
        XCTAssertEqual(made.tracks, [
            "One, by A: leaves the collection, its file to the Trash",
            "Two, by B: becomes a favourite, in 2026-11",
            "Three, by C: takes the genre Deep House",
            "Four, by D: is marked as having no vocals",
            "Six: is marked as having vocals",
            "Seven, by G: takes the vocals answer you chose",
            "Five, by E: is marked disliked and stays in the collection",
        ])
    }

    func testACutListSaysNoCountOfWhatItMayHaveLeftOut() throws {
        let cut = "{\"limit\": 2, \"lists\": {\"items\": {\"kept\": 1, \"left_out\": 2}}}"
        let landing = try XCTUnwrap(try screen(
            "run_show_landing_equal", replacing: "\"cut\": null", with: "\"cut\": \(cut)").summary)
        XCTAssertFalse(landing.headline.contains { $0.hasPrefix("No track gets the vocal tag") }, "\(landing.headline)")
        XCTAssertEqual(landing.tracks.last, "and 2 more rows, which this screen left out")
        let swipe = try XCTUnwrap(try swipe(Self.swipeShown, cut: cut).summary)
        XCTAssertFalse(swipe.headline.joined().contains("already at it"), "\(swipe.headline)")
    }

    func testALandingWhoseCountIsNotShownNeverReadsAsNothing() throws {
        let made = try XCTUnwrap(try screen(
            "run_show_landing_equal", replacing: "\"adds\": 1,", with: "").summary)
        XCTAssertEqual(made.headline, ["What this landing adds is not shown here; Details says how to see the whole plan."])
    }

    func testDetailsKeepTheCutThePromptAndWhatTheGateIs() throws {
        let shown = try screen("run_show_cut")
        let details = shown.detailLines
        for line in shown.cut { XCTAssertTrue(details.contains(line), line) }
        XCTAssertTrue(details.contains { $0.contains("kept this screen short") })
        if let prompt = shown.prompt { XCTAssertTrue(details.contains(prompt)) }
        XCTAssertTrue(details.contains("writes the rekordbox database"))
        XCTAssertTrue(details.contains { $0.hasPrefix("explicit") || $0 == "not explicit" })
        let missing = try screen("run_show_missing")
        XCTAssertTrue(missing.detailLines.contains { $0.hasPrefix("No screen can be shown: ") })
    }

    // MARK: the result

    /// The applied message of Phillip's pass, 35 energy bands and every other count zero.
    static let applied = "0 disliked track(s) out of the collection, 0 of them on this pass, 0 row(s) in all"
        + " and 0 playlist membership(s) renumbered, each read back; 0 file(s) moved to the Trash and"
        + " 0 version(s) tombstoned; 0 swiped up track(s) made favourites; 0 genre(s) chosen applied,"
        + " 0 file(s) and 0 row(s) written; 35 energy band(s) chosen applied, 35 band membership(s)"
        + " left and 57 joined; 0 answer(s) kept or of no effect, each with its reason; 0 vocals"
        + " answer(s) applied, 0 vocal My Tag(s) added and 0 taken off; 0 dislike(s) marked,"
        + " 0 membership(s) added to Liked or Disliked and 0 taken out"

    func testTheApplyResultSaysWhatHappenedAndDropsTheZeros() throws {
        XCTAssertEqual(GateResult.plain(applied: Self.applied), [
            "35 energy band(s) chosen applied, 35 band membership(s) left and 57 joined.",
        ])
        XCTAssertEqual(
            GateResult.plain(applied: Self.applied + ". A restore of session s-1 brings the rows back"),
            ["35 energy band(s) chosen applied, 35 band membership(s) left and 57 joined.",
             "A restore can take it back; Details names the session."])
        let zeros = Self.applied.replacingOccurrences(of: "35", with: "0").replacingOccurrences(of: "57", with: "0")
        XCTAssertEqual(GateResult.plain(applied: zeros), ["Nothing in the library was changed."])
    }

    func testOnlyTheSwipeAppliedWarningHasAPlainResult() throws {
        let text = String(data: SwipeTests.envelope("{}", verb: "swipe.apply"), encoding: .utf8)!
        let warned = text.replacingOccurrences(
            of: "\"warnings\": []",
            with: "\"warnings\": [{\"code\": \"\(GateResult.swipeApplied)\", \"message\": \"\(Self.applied)\"}]")
        XCTAssertEqual(GateResult.plain(try envelope(Data(warned.utf8))).count, 1)
        // What did not happen stays in view, in full.
        let stayed = text.replacingOccurrences(
            of: "\"warnings\": []",
            with: "\"warnings\": [{\"code\": \"\(GateResult.swipeApplied)\", \"message\": \"\(Self.applied)\"},"
                + " {\"code\": \"swipe-apply-files-stayed\", \"message\": \"track 1.flac: stays where it is\"}]")
        XCTAssertEqual(GateResult.plain(try envelope(Data(stayed.utf8))), [
            "35 energy band(s) chosen applied, 35 band membership(s) left and 57 joined.",
            "track 1.flac: stays where it is",
        ])
        XCTAssertEqual(GateResult.plain(try envelope(Fixtures.data("ack_minted"))), [])
    }
}
