import AppKit
import CrateEngine
import SwiftUI

/// The app's delegate (U1245, R-2477): opening the app while it runs opens
/// its window, and so does the first launch that finds its icon hidden. It
/// reads where the icon is and never moves it, or any other app's.
@MainActor
final class WindowOpener: NSObject, NSApplicationDelegate, ObservableObject {
    @Published private(set) var place = IconPlace.unknown
    /// Opens the Cratekit window, handed over by the menu bar label, since
    /// SwiftUI gives `openWindow` only to its views.
    private var open: (@MainActor () -> Void)?

    func hand(_ open: @escaping @MainActor () -> Void) { self.open = open }

    /// Whether a person was already told the icon is hidden, kept across launches.
    private var said: Bool {
        get { UserDefaults.standard.bool(forKey: IconWatch.saidKey) }
        set { UserDefaults.standard.set(newValue, forKey: IconWatch.saidKey) }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        guard !said else { return }
        Task { await watch() }
    }

    /// Finder, Spotlight and Launchpad send this to an app already running.
    func applicationShouldHandleReopen(_ sender: NSApplication, hasVisibleWindows: Bool) -> Bool {
        !show()
    }

    /// Read the icon's place again; the window calls it while it is open.
    func look() {
        let read = IconPlace.read(
            icons: Self.icons(),
            screens: NSScreen.screens.map {
                IconScreen(frame: $0.frame, leftOfNotch: $0.auxiliaryTopLeftArea, rightOfNotch: $0.auxiliaryTopRightArea)
            })
        if place != read { place = read }
    }

    private func watch() async {
        var watch = IconWatch()
        while true {
            try? await Task.sleep(nanoseconds: UInt64(IconWatch.interval * 1_000_000_000))
            look()
            switch watch.take(place) {
            case .again: continue
            case .stop: return
            case .show:
                // Already open, the window says it without being raised again.
                if !isOpen { _ = show() }
                try? await Task.sleep(nanoseconds: 1_000_000_000)
                said = isOpen
                return
            }
        }
    }

    /// False when there is no way to open the window yet.
    private func show() -> Bool {
        guard let open else { return false }
        look()
        open()
        if let window = Self.window, window.isMiniaturized { window.deminiaturize(nil) }
        NSApplication.shared.activate(ignoringOtherApps: true)
        return true
    }

    private static var window: NSWindow? {
        NSApplication.shared.windows.first { $0.title == "Cratekit" }
    }

    private var isOpen: Bool { Self.window?.isVisible ?? false }

    /// The frame of each window AppKit draws the menu bar icon in, none when
    /// macOS gives the app no such window.
    private static func icons() -> [CGRect] {
        NSApplication.shared.windows
            .filter { $0.className.contains("NSStatusBarWindow") }
            .map(\.frame)
    }
}
