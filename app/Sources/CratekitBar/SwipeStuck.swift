import AppKit
import CrateEngine
import Foundation
import UserNotifications

/// A phone's answers stuck on the Mac (U1012): a notification only while
/// they wait on rekordbox open or a backup stale, once per reason, and the
/// waiting apply run once when rekordbox quits. `SwipeWatch` decides; this
/// posts, clears and runs the one verb.
@MainActor
final class SwipeStuckModel: ObservableObject {
    /// Whether the app's own apply is running.
    @Published private(set) var applying = false
    /// What the app's last apply came to, nil before the first.
    @Published private(set) var outcome: SwipeApplyOutcome?
    /// Whether a person's review is bringing the plan to its gate (U1078).
    @Published private(set) var reviewing = false
    /// What the last review came to, nil before one or once it opened a gate.
    @Published private(set) var reviewed: SwipeReviewOutcome?

    private var watch = SwipeWatch()
    private let notices = StuckNotices()
    /// The runs this app's own review brought to their gate and opened, which
    /// the sync watch never notifies as news (U1082).
    private(set) var opened: Set<String> = []

    /// The menu's line for the app's own apply, if it has run one, and a
    /// review under way or refused.
    var lines: [MenuLine] {
        var made: [MenuLine]
        if applying {
            made = [MenuLine(.item, "rekordbox quit, so the Mac app is applying the waiting swipes")]
        } else {
            made = outcome?.lines ?? []
        }
        if reviewing {
            made.append(MenuLine(.item, "Preparing the review: it is rehearsed on a copy of the library, and nothing is changed yet"))
        } else if let line = reviewed?.line {
            made.append(line)
        }
        return made
    }

    /// Why the review is held now, nil when a click may start one.
    func reviewHeld(syncRunning: Bool, backingUp: Bool = false) -> String? {
        SwipeReviewOutcome.held(
            applying: applying, reviewing: reviewing, syncRunning: syncRunning, backingUp: backingUp)
    }

    /// Bring the waiting answers' plan to its gate and open the gate window on
    /// that run (U1078). A click while held starts nothing; a refusal is kept
    /// for the menu and the window to say, and no gate window opens.
    func review(syncRunning: Bool, backingUp: Bool = false, status: StatusModel, open: @escaping (String) -> Void) {
        guard reviewHeld(syncRunning: syncRunning, backingUp: backingUp) == nil else { return }
        reviewing = true
        reviewed = nil
        Task {
            let result = await GateSession.liveRun(SwipeReviewCall.call) { _ in }
            let found = SwipeReviewOutcome(result)
            reviewing = false
            if case .atGate(let run) = found {
                opened.insert(run)
                open(run)
            } else {
                reviewed = found
                alert(found)
            }
            await status.refresh()
        }
    }

    /// A refusal said where the person clicked: the menu closes on a click,
    /// so an alert carries it there too.
    private func alert(_ found: SwipeReviewOutcome) {
        guard case .refused(let words) = found else { return }
        NSApplication.shared.activate(ignoringOtherApps: true)
        let alert = NSAlert()
        alert.messageText = "The swipes were not reviewed"
        alert.informativeText = words
        alert.runModal()
    }

    /// Act on a reading that succeeded. `busy` holds an apply back while the
    /// app's own sync pass runs; `status` is read again when an apply ends.
    /// Whether this reading started the apply, which the backup owed by the
    /// same quit waits behind (U1102).
    @discardableResult
    func read(_ glance: Glance, busy: Bool, status: StatusModel) -> Bool {
        var started = false
        for step in watch.read(glance, busy: busy || applying || reviewing) {
            switch step {
            case .notify(let notice):
                notices.post(notice)
            case .clear(let reason):
                notices.clear(reason)
            case .apply:
                started = true
                apply(status)
            }
        }
        return started
    }

    private func apply(_ status: StatusModel) {
        applying = true
        Task {
            // In a process group of its own and with no timeout, as a pass
            // runs: the app quitting never cuts a write off.
            let result = await GateSession.liveRun(SwipeApplyCall.call) { _ in }
            outcome = SwipeApplyOutcome(result)
            applying = false
            await status.refresh()
        }
    }
}

/// Posts and removes the stuck notifications. The notification centre needs
/// the app's bundle, so an unbundled `swift run` posts nothing.
@MainActor
final class StuckNotices {
    private var asked = false

    private var center: UNUserNotificationCenter? {
        Bundle.main.bundleIdentifier == nil || Bundle.main.bundleURL.pathExtension != "app"
            ? nil : UNUserNotificationCenter.current()
    }

    func post(_ notice: SwipeNotice) {
        post(identifier: notice.identifier, title: notice.title, body: notice.body)
    }

    /// Post one notice, replacing any with the same identifier (U1082).
    func post(identifier: String, title: String, body: String) {
        guard let center else { return }
        let content = UNMutableNotificationContent()
        content.title = title
        content.body = body
        let request = UNNotificationRequest(identifier: identifier, content: content, trigger: nil)
        if asked {
            center.add(request)
            return
        }
        asked = true
        center.requestAuthorization(options: [.alert]) { granted, _ in
            if granted { center.add(request) }
        }
    }

    func clear(_ reason: SwipeReason) {
        clear(identifier: SwipeNotice.identifier(reason))
    }

    func clear(identifier: String) {
        guard let center else { return }
        center.removePendingNotificationRequests(withIdentifiers: [identifier])
        center.removeDeliveredNotifications(withIdentifiers: [identifier])
    }
}
