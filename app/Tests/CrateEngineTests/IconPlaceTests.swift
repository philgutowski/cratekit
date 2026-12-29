import Foundation
import XCTest

@testable import CrateEngine

/// Whether the menu bar icon can be seen, from frames alone (U1245, R-2477).
final class IconPlaceTests: XCTestCase {
    /// A laptop display with a camera notch from 663 to 849, 1512 wide.
    static let notched = IconScreen(
        frame: CGRect(x: 0, y: 0, width: 1512, height: 982),
        leftOfNotch: CGRect(x: 0, y: 950, width: 663, height: 32),
        rightOfNotch: CGRect(x: 849, y: 950, width: 663, height: 32))
    static let plain = IconScreen(frame: CGRect(x: 0, y: 0, width: 1512, height: 982))
    /// A second display to the right of the first, with no notch.
    static let second = IconScreen(frame: CGRect(x: 1512, y: 0, width: 1920, height: 1080))

    func icon(_ x: CGFloat, y: CGFloat = 954, width: CGFloat = 36) -> CGRect {
        CGRect(x: x, y: y, width: width, height: 24)
    }

    func read(_ icons: [CGRect], _ screens: [IconScreen]) -> IconPlace {
        IconPlace.read(icons: icons, screens: screens)
    }

    func testAnIconUnderTheNotchIsHidden() {
        // x 814 of 1512 is where the sitting that found R-2477 read it.
        XCTAssertEqual(read([icon(814)], [Self.notched]), .hidden)
        XCTAssertEqual(read([icon(663)], [Self.notched]), .hidden)
    }

    func testAnIconBesideTheNotchIsSeenOnEitherSide() {
        XCTAssertEqual(read([icon(849)], [Self.notched]), .seen)
        XCTAssertEqual(read([icon(1212)], [Self.notched]), .seen)
        XCTAssertEqual(read([icon(627)], [Self.notched]), .seen)
    }

    func testMostOfTheIconDecidesAtTheNotchsEdge() {
        XCTAssertEqual(read([icon(840)], [Self.notched]), .seen)
        XCTAssertEqual(read([icon(822)], [Self.notched]), .hidden)
    }

    func testAnIconOffTheDisplayIsHidden() {
        XCTAssertEqual(read([icon(-400)], [Self.plain]), .hidden)
        XCTAssertEqual(read([icon(1600)], [Self.plain]), .hidden)
        XCTAssertEqual(read([icon(900, y: -200)], [Self.plain]), .hidden)
    }

    func testADisplayWithNoNotchShowsTheSameColumn() {
        XCTAssertEqual(read([icon(814)], [Self.plain]), .seen)
    }

    func testASecondDisplayIsReadAgainstItsOwnFrame() {
        XCTAssertEqual(read([icon(1512 + 814)], [Self.notched, Self.second]), .seen)
        // A notched display that does not start at zero hides its own columns.
        let moved = IconScreen(
            frame: CGRect(x: -1512, y: 0, width: 1512, height: 982),
            leftOfNotch: CGRect(x: 0, y: 950, width: 663, height: 32),
            rightOfNotch: CGRect(x: 849, y: 950, width: 663, height: 32))
        XCTAssertEqual(read([icon(814 - 1512)], [moved, Self.plain]), .hidden)
        XCTAssertEqual(read([icon(814)], [moved, Self.plain]), .seen)
        XCTAssertEqual(read([icon(1212 - 1512)], [moved, Self.plain]), .seen)
    }

    func testADisplayAboveTheNotchedOneIsNotReadAsItsMenuBar() {
        let above = IconScreen(frame: CGRect(x: 0, y: 982, width: 1512, height: 982))
        XCTAssertEqual(read([icon(814, y: 1936)], [Self.notched, above]), .seen)
    }

    func testAMenuBarThatHidesItselfIsItsOwnDisplaysWhereTwoAreStacked() {
        let above = IconScreen(frame: CGRect(x: 0, y: 982, width: 1920, height: 1080))
        XCTAssertEqual(read([icon(814, y: 982)], [Self.notched, above]), .hidden)
        XCTAssertEqual(read([icon(814, y: 982)], [above, Self.notched]), .hidden)
        // The other way up, the lower display's bar shows the same column.
        let below = IconScreen(frame: CGRect(x: 0, y: -1080, width: 1920, height: 1080))
        XCTAssertEqual(read([icon(740, y: 0)], [Self.notched, below]), .seen)
    }

    func testAreasThatMeetOrStandAloneAreNoNotch() {
        let whole = CGRect(x: 0, y: 950, width: 1000, height: 32)
        let frame = Self.notched.frame
        XCTAssertEqual(read([icon(814)], [IconScreen(frame: frame, leftOfNotch: whole, rightOfNotch: whole)]), .seen)
        XCTAssertEqual(read([icon(814)], [IconScreen(frame: frame, leftOfNotch: whole)]), .seen)
    }

    func testOneIconSeenOnAnyMenuBarIsEnough() {
        XCTAssertEqual(read([icon(814), icon(1512 + 1500)], [Self.notched, Self.second]), .seen)
    }

    func testAMenuBarThatHidesItselfIsReadByItsColumn() {
        XCTAssertEqual(read([icon(1212, y: 982)], [Self.notched]), .seen)
        XCTAssertEqual(read([icon(814, y: 982)], [Self.notched]), .hidden)
    }

    func testAFrameThatCannotBeReadIsNeverHidden() {
        XCTAssertEqual(read([], [Self.notched]), .unknown)
        XCTAssertEqual(read([.zero], [Self.notched]), .unknown)
        XCTAssertEqual(read([icon(814, width: 0)], [Self.notched]), .unknown)
        XCTAssertEqual(read([CGRect(x: 814, y: 954, width: 36, height: 0)], [Self.notched]), .unknown)
        XCTAssertEqual(read([icon(814)], []), .unknown)
        XCTAssertEqual(read([.zero, icon(814)], [Self.notched]), .hidden)
    }

    /// Every step the watch gives for `places`, up to the one that ends it.
    func steps(_ places: [IconPlace]) -> [IconWatch.Step] {
        var watch = IconWatch()
        var made: [IconWatch.Step] = []
        for place in places {
            made.append(watch.take(place))
            if made.last != .again { break }
        }
        return made
    }

    func testTheWatchShowsOnlyAnIconHiddenThreeTimesInARow() {
        XCTAssertEqual(steps([.hidden, .hidden, .hidden]), [.again, .again, .show])
        XCTAssertEqual(
            steps([.hidden, .hidden, .seen, .hidden, .hidden, .unknown, .hidden, .hidden, .hidden]).filter { $0 == .again }.count, 8)
    }

    func testTheWatchStopsSilentlyOnAnIconSeenOrUnread() {
        XCTAssertEqual(IconWatch.interval, 5)
        let minute = Array(repeating: IconWatch.Step.again, count: 11) + [.stop]
        XCTAssertEqual(steps(Array(repeating: .seen, count: 20)), minute)
        XCTAssertEqual(steps(Array(repeating: .unknown, count: 20)), minute)
    }

    func testAnIconPushedUnderTheNotchLateInTheMinuteIsShown() {
        XCTAssertEqual(steps(Array(repeating: .seen, count: 9) + [.hidden, .hidden, .hidden]).last, .show)
    }

    func testTheWindowKeepsThePhonesWhileStatusIsNotRead() {
        XCTAssertEqual(DetailSections.of(.initial).map(\.section), [.needsYou, .phones])
    }

    func testTheHiddenLineSaysWhyAndTheRemedyInPlainWords() {
        XCTAssertTrue(PlainWords.isPlain(PlainWords.iconHidden))
        XCTAssertTrue(PlainWords.iconHidden.contains("no room"))
        XCTAssertTrue(PlainWords.iconHidden.contains("Quit an app"))
        XCTAssertFalse(PlainWords.iconHidden.contains("\n"))
    }
}
