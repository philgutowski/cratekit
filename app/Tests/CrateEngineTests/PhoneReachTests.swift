import XCTest
@testable import CrateEngine

/// U1079: a phone that has not reached the Mac in over a day is named, with how
/// long, and when Tailscale shows a phone offline, the step that brings it back.
final class PhoneReachTests: XCTestCase {
    /// `tailscale status --json` in the shape of Tailscale's `ipnstate.Status`,
    /// made by hand with placeholder names: the Mac, one iPhone offline, one
    /// iPad online and a laptop offline.
    static let status = """
        {
          "Version": "1.76.6",
          "BackendState": "Running",
          "Self": {"HostName": "studio-mac", "OS": "macOS", "Online": true},
          "Peer": {
            "nodekey:aa": {"HostName": "pocket-phone", "DNSName": "pocket-phone.example.ts.net.",
                           "OS": "iOS", "TailscaleIPs": ["100.64.0.2"], "Online": false,
                           "LastSeen": "2026-01-01T08:00:00Z"},
            "nodekey:bb": {"HostName": "tablet", "OS": "iOS", "Online": true},
            "nodekey:cc": {"HostName": "laptop", "OS": "linux", "Online": false}
          }
        }
        """

    static let noon = MenuSummaryTests.noon

    static func at(_ secondsBefore: TimeInterval) -> String {
        ISO8601DateFormatter().string(from: noon.addingTimeInterval(-secondsBefore))
    }

    static func facts(synced: TimeInterval?, tailnet: [TailnetPeer]?,
                      answering: Bool = true) -> PhoneFacts {
        PhoneFacts(
            service: .value(ServiceReading(
                installed: true, loaded: "loaded", answering: answering, port: 8765, problems: [],
                address: "https://mac.example.ts.net", addressSaid: "")),
            phones: .value([PairedPhone(
                phone: "phone-7c1e9a", label: "Test phone", cap: "remove",
                pairedAt: "2026-01-01T00:00:00+00:00", revokedAt: nil,
                lastSynced: synced.map(at))]),
            tailnet: tailnet)
    }

    func phonesLine(_ facts: PhoneFacts) throws -> String {
        MenuSummaryTests.summary(try MenuSummaryTests.screenshotGlance(), phones: facts).phones
    }

    // MARK: the status reader

    func testTheStatusReadsEachPeerByName() throws {
        let peers = try XCTUnwrap(TailscaleStatus.peers(Data(Self.status.utf8)))
        XCTAssertEqual(peers, [
            TailnetPeer(name: "pocket-phone", os: "iOS", online: false),
            TailnetPeer(name: "tablet", os: "iOS", online: true),
            TailnetPeer(name: "laptop", os: "linux", online: false),
        ])
        XCTAssertEqual(PhoneReach.offline(peers), ["pocket-phone"])
    }

    /// U1084: the shape read at sitting 122 for an iPhone off the tailnet, with
    /// placeholder names. An iPhone reports `HostName` as `localhost`.
    static let iphones = """
        {
          "BackendState": "Running",
          "Peer": {
            "nodekey:aa": {"HostName": "localhost", "DNSName": "iphone-15-plus.example.ts.net.",
                           "OS": "iOS", "Online": false, "Active": true},
            "nodekey:bb": {"HostName": "localhost", "DNSName": "spare-iphone.example.ts.net.",
                           "OS": "iOS", "Online": false},
            "nodekey:cc": {"HostName": "localhost", "OS": "iOS", "Online": false},
            "nodekey:dd": {"HostName": "LOCALHOST", "DNSName": "", "OS": "iOS", "Online": true},
            "nodekey:ee": {"HostName": "studio-pc", "DNSName": "", "OS": "windows", "Online": false},
            "nodekey:ff": {"HostName": "localhost", "DNSName": "localhost.example.ts.net.",
                           "OS": "linux", "Online": false},
            "nodekey:gg": {"HostName": "Owners-iPhone", "DNSName": "work-phone.example.ts.net.",
                           "OS": "iOS", "Online": true}
          }
        }
        """

    func testAnIPhoneOffTheTailnetIsNamedByItsDNSLabelNeverLocalhost() throws {
        let peers = try XCTUnwrap(TailscaleStatus.peers(Data(Self.iphones.utf8)))
        XCTAssertEqual(peers, [
            TailnetPeer(name: "iphone-15-plus", os: "iOS", online: false),
            TailnetPeer(name: "spare-iphone", os: "iOS", online: false),
            TailnetPeer(name: "a phone", os: "iOS", online: false),
            TailnetPeer(name: "a phone", os: "iOS", online: true),
            TailnetPeer(name: "studio-pc", os: "windows", online: false),
            TailnetPeer(name: "a device", os: "linux", online: false),
            TailnetPeer(name: "work-phone", os: "iOS", online: true),
        ])
        XCTAssertEqual(PhoneReach.offline(peers), ["iphone-15-plus", "spare-iphone", "a phone"])
        let facts = Self.facts(synced: 2 * 86_400, tailnet: Array(peers.prefix(2)))
        XCTAssertEqual(PhoneReach.sentences(facts, now: Self.noon), [
            "Test phone has not reached the Mac in 2 days. iphone-15-plus and spare-iphone are off Tailscale: "
                + "open the Tailscale app on the phone and tap Connect, then open Sift.",
        ])
        let named = Self.facts(synced: 2 * 86_400, tailnet: [peers[0], peers[2]])
        XCTAssertEqual(PhoneReach.sentences(named, now: Self.noon), [
            "Test phone has not reached the Mac in 2 days. iphone-15-plus and a phone are off Tailscale: "
                + "open the Tailscale app on the phone and tap Connect, then open Sift.",
        ])
        let alone = Self.facts(synced: 2 * 86_400, tailnet: [peers[2]])
        XCTAssertEqual(PhoneReach.sentences(alone, now: Self.noon), [
            "Test phone has not reached the Mac in 2 days. A phone is off Tailscale: "
                + "open the Tailscale app on the phone and tap Connect, then open Sift.",
        ])
    }

    func testTheDNSLabelIsTheFirstLabelWithoutTheTrailingDot() {
        XCTAssertEqual(TailscaleStatus.name(dns: "iphone-15-plus.example.ts.net.", host: "localhost", os: "iOS"),
                       "iphone-15-plus")
        XCTAssertEqual(TailscaleStatus.name(dns: "iphone-15-plus.", host: "localhost", os: "iOS"), "iphone-15-plus")
        XCTAssertEqual(TailscaleStatus.name(dns: "iphone-15-plus", host: "localhost", os: "iOS"), "iphone-15-plus")
        XCTAssertEqual(TailscaleStatus.name(dns: nil, host: "pocket-phone", os: "iOS"), "pocket-phone")
        XCTAssertEqual(TailscaleStatus.name(dns: ".example.ts.net.", host: "pocket-phone", os: "iOS"), "pocket-phone")
        XCTAssertEqual(TailscaleStatus.name(dns: nil, host: "", os: "iOS"), "a phone")
        // A device's own name that begins like the unnamed phone keeps its case.
        XCTAssertEqual(PhoneReach.opening(["a phone box"]), "a phone box")
        XCTAssertEqual(PhoneReach.opening(["a phone", "a phone"]), "A phone and a phone")
    }

    func testAStatusThatCannotBeReadIsNilNeverAFailure() {
        XCTAssertNil(TailscaleStatus.peers(Data("not json".utf8)))
        XCTAssertNil(TailscaleStatus.peers(Data("[]".utf8)))
        XCTAssertNil(TailscaleStatus.peers(Data(#"{"BackendState": "Running", "Peer": {"k": {"OS": "iOS"}}}"#.utf8)))
        // The Mac's own Tailscale stopped: its peers' state is stale, so none is read.
        let stopped = Self.status.replacingOccurrences(of: "\"Running\"", with: "\"Stopped\"")
        XCTAssertNil(TailscaleStatus.peers(Data(stopped.utf8)))
    }

    func testATailnetWithNoPeersReadsAsNone() {
        XCTAssertEqual(TailscaleStatus.peers(Data(#"{"BackendState": "Running", "Peer": null}"#.utf8)), [])
    }

    func testTailscaleNotInstalledReadsAsNil() async {
        let missing = await TailscaleStatus.read(binary: "/nonexistent/Tailscale.app/Contents/MacOS/Tailscale")
        XCTAssertNil(missing)
    }

    // MARK: the Phones line and the window

    func testAPhoneSyncedAnHourAgoLeavesThePhonesLineAsItWas() throws {
        let peers = TailscaleStatus.peers(Data(Self.status.utf8))
        let facts = Self.facts(synced: 3_600, tailnet: peers)
        XCTAssertEqual(try phonesLine(facts), "Phones: service on, 1 paired")
        XCTAssertEqual(PhoneReach.sentences(facts, now: Self.noon), [])
    }

    func testAPhoneAwayFourDaysWithItsPeerOfflineSaysHowToReconnect() throws {
        let facts = Self.facts(synced: 4 * 86_400 + 600, tailnet: TailscaleStatus.peers(Data(Self.status.utf8)))
        XCTAssertEqual(try phonesLine(facts), "Phones: 4 days since Test phone synced")
        XCTAssertEqual(PhoneReach.sentences(facts, now: Self.noon), [
            "Test phone has not reached the Mac in 4 days. pocket-phone is off Tailscale: "
                + "open the Tailscale app on the phone and tap Connect, then open Sift.",
        ])
    }

    func testTailscaleUnreadableGivesTheAgeAlone() throws {
        let facts = Self.facts(synced: 4 * 86_400, tailnet: nil)
        XCTAssertEqual(try phonesLine(facts), "Phones: 4 days since Test phone synced")
        XCTAssertEqual(PhoneReach.sentences(facts, now: Self.noon), ["Test phone has not reached the Mac in 4 days."])
    }

    func testTwoPhonesOfflineAreEachNamedAndNoneGuessed() {
        let peers = [TailnetPeer(name: "pocket-phone", os: "iOS", online: false),
                     TailnetPeer(name: "spare-phone", os: "iOS", online: false),
                     TailnetPeer(name: "laptop", os: "macOS", online: false)]
        let facts = Self.facts(synced: 2 * 86_400, tailnet: peers)
        XCTAssertEqual(PhoneReach.sentences(facts, now: Self.noon), [
            "Test phone has not reached the Mac in 2 days. pocket-phone and spare-phone are off Tailscale: "
                + "open the Tailscale app on the phone and tap Connect, then open Sift.",
        ])
    }

    func testAPhoneNeverSyncedOrJustOverADayIsReadByTheDayMark() {
        XCTAssertEqual(PhoneReach.sentences(Self.facts(synced: nil, tailnet: []), now: Self.noon), [])
        XCTAssertEqual(PhoneReach.sentences(Self.facts(synced: 86_400, tailnet: []), now: Self.noon), [])
        XCTAssertEqual(PhoneReach.sentences(Self.facts(synced: 86_401, tailnet: []), now: Self.noon),
                       ["Test phone has not reached the Mac in 1 day."])
    }

    func testAServiceDownOrNeedingAReinstallKeepsItsOwnLine() throws {
        let down = Self.facts(synced: 4 * 86_400, tailnet: nil, answering: false)
        XCTAssertFalse(try phonesLine(down).contains("since"))
        let reinstall = PhoneFacts(
            service: .value(ServiceReading(
                installed: true, loaded: "loaded", answering: true, port: 8765, problems: ["the port differs"],
                address: nil, addressSaid: "")),
            phones: down.phones, tailnet: nil)
        XCTAssertEqual(try phonesLine(reinstall), "Phones: service on, needs a reinstall, 1 paired")
    }

    func testALongLabelIsClippedNeverTheAge() throws {
        let facts = PhoneFacts(
            service: Self.facts(synced: nil, tailnet: nil).service,
            phones: .value([PairedPhone(
                phone: "phone-7c1e9a", label: "A phone with a forty character long name", cap: "remove",
                pairedAt: "2026-01-01T00:00:00+00:00", revokedAt: nil, lastSynced: Self.at(4 * 86_400))]),
            tailnet: nil)
        let line = try phonesLine(facts)
        XCTAssertTrue(line.hasPrefix("Phones: 4 days since A phone"), line)
    }
}
