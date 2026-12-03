import AppKit

/// The menu bar's mark (U1067): the CK record from `app/Art`, always shown,
/// with the state as a small badge in its bottom right corner. Rendered by
/// `scripts/app_art.py`; `bundle.sh` puts the PNGs in the app's resources.
public enum MenuBarMark {
    /// `MenuBarMark.png` and `MenuBarMark@2x.png`, which a bundle reads as one image.
    public static let resourceName = "MenuBarMark"
    /// The disc's size in points, the menu bar's height for an icon.
    public static let discSize: CGFloat = 18
    /// The badge's diameter, and the clear ring cut around it.
    static let badgeSize: CGFloat = 8
    static let ringWidth: CGFloat = 1
    /// Wider than the disc, so the badge stands over its rim and clear of the K.
    public static let size = NSSize(width: 24, height: 18)

    /// The disc alone, nil when the bundle has no mark (`swift run`, a test).
    public static func disc(in bundle: Bundle = .main) -> NSImage? {
        bundle.image(forResource: resourceName)
    }

    /// The disc with `badge`, an SF Symbol name, in its corner, as a template
    /// image macOS tints for the menu bar; nil when there is no disc or no
    /// such symbol.
    public static func image(badge: String, in bundle: Bundle = .main) -> NSImage? {
        guard let disc = disc(in: bundle),
              let symbol = NSImage(systemSymbolName: badge, accessibilityDescription: nil)?
                  .withSymbolConfiguration(.init(pointSize: badgeSize, weight: .bold))
        else { return nil }
        let made = NSImage(size: size, flipped: false) { _ in
            disc.draw(in: NSRect(x: 0, y: 0, width: Self.discSize, height: Self.discSize))
            let badgeRect = NSRect(x: Self.size.width - Self.badgeSize, y: 0, width: Self.badgeSize, height: Self.badgeSize)
            // A clear ring so the badge never runs into the rim.
            NSColor.black.setFill()
            NSBezierPath(ovalIn: badgeRect.insetBy(dx: -Self.ringWidth, dy: -Self.ringWidth)).fill(using: .destinationOut)
            symbol.draw(in: Self.fitted(symbol.size, in: badgeRect))
            return true
        }
        made.isTemplate = true
        return made
    }

    /// `content` scaled to fit `box`, centred, keeping its aspect.
    static func fitted(_ content: NSSize, in box: NSRect) -> NSRect {
        guard content.width > 0, content.height > 0 else { return box }
        let scale = min(box.width / content.width, box.height / content.height)
        let width = content.width * scale
        let height = content.height * scale
        return NSRect(x: box.midX - width / 2, y: box.midY - height / 2, width: width, height: height)
    }
}

private extension NSBezierPath {
    func fill(using operation: NSCompositingOperation) {
        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current?.compositingOperation = operation
        fill()
        NSGraphicsContext.restoreGraphicsState()
    }
}
