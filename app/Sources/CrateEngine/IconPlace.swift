import Foundation

/// One display, as the icon's place is read against it (U1245).
public struct IconScreen: Equatable, Sendable {
    public let frame: CGRect
    /// The menu bar's areas beside the camera notch, nil on a display with none.
    public let leftOfNotch: CGRect?
    public let rightOfNotch: CGRect?

    public init(frame: CGRect, leftOfNotch: CGRect? = nil, rightOfNotch: CGRect? = nil) {
        self.frame = frame
        self.leftOfNotch = leftOfNotch
        self.rightOfNotch = rightOfNotch
    }

    /// The columns the notch covers. Each area starts at its own edge of the
    /// display, so the widths alone place it, whichever origin they carry.
    var notch: ClosedRange<CGFloat>? {
        guard let left = leftOfNotch, let right = rightOfNotch else { return nil }
        let from = frame.minX + left.width
        let to = frame.maxX - right.width
        return from < to ? from...to : nil
    }

    /// Whether a menu bar icon centred at `point` is this display's: on it, or
    /// straight above it, where a menu bar that hides itself waits.
    func holds(_ point: CGPoint) -> Bool {
        frame.minX <= point.x && point.x < frame.maxX && point.y >= frame.minY
    }
}

/// Whether macOS shows the menu bar icon (U1245, R-2477). A full menu bar
/// puts an icon under the camera notch or off the display, drawn nowhere.
public enum IconPlace: Equatable, Sendable {
    case seen
    case hidden
    /// No frame could be read, which is never taken for hidden.
    case unknown

    /// Read every frame the icon has, one per menu bar. One seen is enough.
    public static func read(icons: [CGRect], screens: [IconScreen]) -> IconPlace {
        let placed = icons.filter { $0.width > 0 && $0.height > 0 }
        guard !placed.isEmpty, !screens.isEmpty else { return .unknown }
        return placed.contains { shown($0, on: screens) } ? .seen : .hidden
    }

    private static func shown(_ icon: CGRect, on screens: [IconScreen]) -> Bool {
        let middle = CGPoint(x: icon.midX, y: icon.midY)
        // The display it is on comes before one it only stands above.
        guard let screen = screens.first(where: { $0.frame.contains(middle) })
            ?? screens.first(where: { $0.holds(middle) }) else { return false }
        return !(screen.notch?.contains(middle.x) ?? false)
    }
}

/// The launch's look at the icon: other apps' icons still arrive at login, so
/// only one hidden `agree` times in a row opens the window (U1245).
public struct IconWatch: Equatable, Sendable {
    public enum Step: Equatable, Sendable {
        /// Look again after `interval`.
        case again
        /// Open the window and say why.
        case show
        /// Say nothing and stop looking.
        case stop
    }

    /// Seconds between looks.
    public static let interval: TimeInterval = 5
    static let agree = 3
    static let looks = 12
    /// The defaults key set once a launch has said it, so no later one does.
    public static let saidKey = "iconHiddenSaid"

    private var taken = 0
    private var hiddenInARow = 0

    public init() {}

    public mutating func take(_ place: IconPlace) -> Step {
        taken += 1
        hiddenInARow = place == .hidden ? hiddenInARow + 1 : 0
        if hiddenInARow >= Self.agree { return .show }
        return taken >= Self.looks ? .stop : .again
    }
}
