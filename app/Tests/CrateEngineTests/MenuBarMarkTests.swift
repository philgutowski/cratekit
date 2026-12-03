import AppKit
import XCTest

@testable import CrateEngine

/// The menu bar's mark (U1067): the record from `app/Art`, read from a
/// bundle's resources as bundle.sh places them, with each tone's badge.
final class MenuBarMarkTests: XCTestCase {
    static let art = URL(fileURLWithPath: #filePath)
        .deletingLastPathComponent().deletingLastPathComponent().deletingLastPathComponent()
        .appendingPathComponent("Art")

    /// A bundle laid out as bundle.sh lays out the app, holding the mark.
    func makeBundle(withMark: Bool = true) throws -> Bundle {
        let root = FileManager.default.temporaryDirectory
            .appendingPathComponent("MenuBarMark-\(UUID().uuidString).bundle")
        let resources = root.appendingPathComponent("Contents/Resources")
        try FileManager.default.createDirectory(at: resources, withIntermediateDirectories: true)
        addTeardownBlock { try? FileManager.default.removeItem(at: root) }
        let info = ["CFBundleIdentifier": "org.cratekit.test.mark", "CFBundlePackageType": "BNDL"]
        try PropertyListSerialization.data(fromPropertyList: info, format: .xml, options: 0)
            .write(to: root.appendingPathComponent("Contents/Info.plist"))
        if withMark {
            for name in ["MenuBarMark.png", "MenuBarMark" + "@2x.png"] {
                try FileManager.default.copyItem(
                    at: Self.art.appendingPathComponent(name), to: resources.appendingPathComponent(name))
            }
        }
        return try XCTUnwrap(Bundle(url: root))
    }

    func testTheDiscLoadsFromTheBundlesResourcesAt1xAnd2x() throws {
        let disc = try XCTUnwrap(MenuBarMark.disc(in: try makeBundle()))
        XCTAssertEqual(disc.size, NSSize(width: 18, height: 18))
        let widths = Set(disc.representations.map(\.pixelsWide))
        XCTAssertEqual(widths, [18, 36])
    }

    func testEveryToneDrawsATemplateWithItsBadge() throws {
        let bundle = try makeBundle()
        for tone in MenuSummary.Tone.allCases {
            let made = try XCTUnwrap(MenuBarMark.image(badge: MenuSummary.badge(tone), in: bundle), "\(tone)")
            XCTAssertTrue(made.isTemplate, "\(tone)")
            XCTAssertEqual(made.size, MenuBarMark.size)
            XCTAssertNotNil(made.cgImage(forProposedRect: nil, context: nil, hints: nil), "\(tone) does not draw")
        }
    }

    func testEveryToneHasItsOwnBadgeTheSystemDraws() {
        let names = MenuSummary.Tone.allCases.map(MenuSummary.badge)
        XCTAssertEqual(Set(names).count, MenuSummary.Tone.allCases.count, "two tones share a badge")
        for name in names {
            XCTAssertNotNil(NSImage(systemSymbolName: name, accessibilityDescription: nil), "\(name) is no symbol")
        }
    }

    func testNoMarkInTheBundleFallsBackToTheSymbol() throws {
        let bundle = try makeBundle(withMark: false)
        XCTAssertNil(MenuBarMark.disc(in: bundle))
        XCTAssertNil(MenuBarMark.image(badge: "checkmark.circle.fill", in: bundle))
    }

    func testTheLabelStillSaysTheStateInWords() throws {
        let made = MenuSummary.of(.initial)
        XCTAssertEqual(made.tone, .reading)
        XCTAssertEqual(made.label, "Cratekit: Reading status")
        XCTAssertEqual(made.symbolName, MenuSummary.badge(.reading))
    }
}
