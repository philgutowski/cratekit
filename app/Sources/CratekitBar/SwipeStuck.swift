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

    private var watch = SwipeWatch()
    private let notices = StuckNotices()

    /// The menu's line for the app's own apply, if it has run one.
    var lines: [MenuLine] {
        if applying { return [MenuLine(.item, "rekordbox quit: the app is applying the waiting answers")] }
        return outcome.map { [$0.line] } ?? []
    }

    /// Act on a reading that succeeded. `busy` holds an apply back while the
    /// app's own sync pass runs; `status` is read again when an apply ends.
    func read(_ glance: Glance, busy: Bool, status: StatusModel) {
        for step in watch.read(glance, busy: busy || applying) {
            switch step {
            case .notify(let notice):
                notices.post(notice)
            case .clear(let reason):
                notices.clear(reason)
            case .apply:
                apply(status)
            }
        }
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
        guard let center else { return }
        let content = UNMutableNotificationContent()
        content.title = notice.title
        content.body = notice.body
        let request = UNNotificationRequest(identifier: notice.identifier, content: content, trigger: nil)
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
        guard let center else { return }
        let identifier = SwipeNotice.identifier(reason)
        center.removePendingNotificationRequests(withIdentifiers: [identifier])
        center.removeDeliveredNotifications(withIdentifiers: [identifier])
    }
}
