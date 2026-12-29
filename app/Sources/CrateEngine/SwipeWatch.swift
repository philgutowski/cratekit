import Foundation

extension SwipeReason {
    /// The code as `crate status` spells it.
    public var code: String {
        switch self {
        case .none: return "none"
        case .rekordboxOpen: return "rekordbox_open"
        case .backupStale: return "backup_stale"
        case .needsPerson: return "needs_person"
        case .unrecognised(let word): return word
        }
    }
}

/// One notification the app posts while a phone's answers are stuck (U1012).
public struct SwipeNotice: Equatable, Sendable {
    /// The reason it is for, which is also its identifier, so clearing the
    /// reason removes exactly this notification.
    public let reason: SwipeReason
    public let title: String
    public let body: String

    public var identifier: String { Self.identifier(reason) }

    /// The identifier of `reason`'s notification.
    public static func identifier(_ reason: SwipeReason) -> String { "cratekit.swipe-stuck.\(reason.code)" }
}

/// What one reading of the glance asks of the app.
public enum SwipeWatchStep: Equatable, Sendable {
    case notify(SwipeNotice)
    /// The reason no longer holds the answers: remove its notification.
    case clear(SwipeReason)
    /// Rekordbox has quit while answers wait on it alone: run the waiting
    /// apply once, under the unattended rule (U994).
    case apply
}

/// Watches the glance's swipe facts for answers stuck on the Mac (U1012).
///
/// It notifies only when answers wait and the reason is one a person settles
/// at the Mac, rekordbox open or a backup stale, once per reason until that
/// reason clears; an apply that ran is never a notification. It asks for one
/// apply when rekordbox reads closed and the answers wait on rekordbox alone,
/// armed at launch and again each time rekordbox is seen open, so a quit
/// starts one run and a run that waits again is not retried every minute.
/// Nothing here writes; the engine's verb decides everything else.
public struct SwipeWatch: Equatable, Sendable {
    /// The reasons that notify.
    public static let stuckReasons: Set<SwipeReason> = [.rekordboxOpen, .backupStale]

    /// The reasons notified and not yet cleared.
    public private(set) var notified: Set<SwipeReason> = []
    /// Whether rekordbox closing may start an apply.
    public private(set) var armed = true

    public init() {}

    /// The steps `glance`, a reading that succeeded, asks for. `busy` is true
    /// while the app's own sync pass runs, which holds an apply back.
    public mutating func read(_ glance: Glance, busy: Bool) -> [SwipeWatchStep] {
        // A source that could not be read says nothing: no reason is cleared,
        // none notified and no apply started over it.
        guard case .value(let facts) = glance.swipe else { return [] }
        let waiting = facts.waiting.values.reduce(0, +)
        let stuck: SwipeReason? =
            waiting > 0 && Self.stuckReasons.contains(facts.reason) ? facts.reason : nil

        var steps: [SwipeWatchStep] = []
        for reason in notified.sorted(by: { $0.code < $1.code }) where reason != stuck {
            notified.remove(reason)
            steps.append(.clear(reason))
        }
        if let stuck, !notified.contains(stuck) {
            notified.insert(stuck)
            steps.append(.notify(Self.notice(stuck, waiting: waiting)))
        }

        switch glance.rekordbox {
        case .value(.open):
            armed = true
        case .value(.closed):
            if armed, stuck == .rekordboxOpen, !busy, Self.noJobRuns(glance) {
                armed = false
                steps.append(.apply)
            }
        default:
            break
        }
        return steps
    }

    /// Whether the glance read its jobs and found none running; a jobs source
    /// that could not be read holds the apply back.
    static func noJobRuns(_ glance: Glance) -> Bool {
        if case .value(let jobs) = glance.jobsRunning { return jobs.isEmpty }
        return false
    }

    static func notice(_ reason: SwipeReason, waiting: Int) -> SwipeNotice {
        let title = waiting == 1 ? "Cratekit: 1 swipe is waiting" : "Cratekit: \(waiting) swipes are waiting"
        let body: String
        switch reason {
        case .rekordboxOpen:
            body = "rekordbox or its agent is running on the Mac. Quit both and the Mac app applies them,"
                + " or the phone's next sync does."
        case .backupStale:
            body = "A backup is five days old or its age is unknown. They apply at the phone's next sync"
                + " after a backup."
        default:
            body = "They wait on the Mac; the Cratekit window says why."
        }
        return SwipeNotice(reason: reason, title: title, body: body)
    }
}

/// The waiting apply the app starts when rekordbox quits (U1012): one
/// unattended run under the engine's own rule, kept in the answers store as
/// a phone's sync keeps one.
public enum SwipeApplyCall {
    /// No timeout: the run is rehearsed and written by crate, never cut off
    /// by the app, and it runs in a process group of its own.
    public static let call = VerbCall(["swipe", "serve", "--apply-waiting"], timeout: .infinity)
}

/// What the app's own apply came to, as a line for the menu.
public enum SwipeApplyOutcome: Equatable, Sendable {
    /// The run's outcome, reason and message, as the engine kept them.
    case ran(outcome: String, reason: String, message: String)
    case failed(String)

    /// The engine's reason for a run held over the removal limit (U1235), `auto_apply.OVER_LIMIT`.
    static let overLimit = "over-removal-limit"

    public init(_ result: VerbResult) {
        if let problem = unread(result, "swipe serve --apply-waiting") {
            self = .failed(problem)
            return
        }
        guard case .envelope(let envelope, let status, _) = result else {
            self = .failed("crate swipe serve --apply-waiting printed no envelope")
            return
        }
        if let cause = envelope.cause {
            self = .failed("crate swipe serve --apply-waiting was refused: \(cause.message)")
            return
        }
        let summary = envelope.data["summary"]
        guard status == 0, let outcome = summary?["outcome"]?.stringValue else {
            self = .failed("crate swipe serve --apply-waiting ended with status \(status) and no outcome")
            return
        }
        self = .ran(
            outcome: outcome, reason: summary?["reason"]?.stringValue ?? "",
            message: summary?["message"]?.stringValue ?? "")
    }

    /// The app's own apply in words (U1083), the engine's outcome, reason
    /// and message under Details.
    public var lines: [MenuLine] {
        switch self {
        case .ran(let outcome, let reason, let message):
            let engine = MenuLine(.detail, "outcome: \(outcome)" + (reason.isEmpty ? "" : " (\(reason))")
                + (message.isEmpty ? "" : ": \(message)"))
            switch outcome {
            case "applied": return [MenuLine(.item, "When rekordbox quit, the Mac app applied the waiting swipes"), engine]
            case "nothing to apply": return [MenuLine(.item, "When rekordbox quit, no swipes were left to apply"), engine]
            case _ where reason == Self.overLimit:
                return [MenuLine(.item, "When rekordbox quit, the waiting swipes were left for your review: they remove more tracks than the limit"), engine]
            default:
                let why = reason.isEmpty && message.isEmpty ? "" : "; Details says why"
                return [MenuLine(.problem, "When rekordbox quit, the waiting swipes were not applied\(why)"), engine]
            }
        case .failed(let message):
            return [MenuLine(.problem, "When rekordbox quit, the Mac app could not apply the waiting swipes: \(message)")]
        }
    }
}
