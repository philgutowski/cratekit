import Foundation

/// "Review N swipes..." (U1078): `crate swipe serve --review-waiting` brings
/// `crate swipe apply` to its gate, rehearsed on a copy, and hands back the
/// run, which the gate window opens. The person answers there, as `app`
/// bound to the digest shown; the click alone applies nothing.
public enum SwipeReviewCall {
    /// No timeout: the plan and its rehearsal run on copies, never cut off by
    /// the app, as the app's own apply runs.
    public static let call = VerbCall(["swipe", "serve", "--review-waiting"], timeout: .infinity)

    /// The engine's outcome of a run that stopped at the gate.
    public static let atGate = "at gate"
    /// The engine's outcome when nothing waits to be applied.
    public static let nothing = "nothing to apply"

    /// Each wait the engine names (`auto_apply`'s reasons), in plain words.
    /// A Python test holds these keys to the engine's.
    public static let said: [String: String] = [
        "rekordbox-running": "rekordbox or its agent is running. Quit both, then review again.",
        "backup-not-fresh": "A backup is five days old or its age is unknown. Use Back up now in the window's Library section, then review again.",
        "backup-running": "The Mac is backing up the rekordbox database, so nothing was shown to approve. Review again once it finishes, usually in a few minutes.",
        "volume-away": "The library's volume is not on the Mac. Connect it, then review again.",
        "rehearsal-refused": "The rehearsal on a copy of the library failed or differed, so nothing was shown to approve.",
        "plan-refused": "The plan refused, so nothing was shown to approve.",
        "plan-changed": "The plan changed while it was read. Review again.",
        "trash-unreachable": "The library volume's Trash cannot be written, so nothing was shown to approve.",
        "over-removal-limit": "This would remove more tracks than may go without you.",
    ]
}

/// What a review came to: a run waiting at its gate, or why not, in words.
public enum SwipeReviewOutcome: Equatable, Sendable {
    case atGate(runId: String)
    case refused(String)

    public init(_ result: VerbResult) {
        let verb = "swipe serve --review-waiting"
        if let problem = unread(result, verb) {
            self = .refused("The review could not run: \(problem)")
            return
        }
        guard case .envelope(let envelope, let status, _) = result else {
            self = .refused("The review could not run: crate \(verb) printed no envelope")
            return
        }
        if let cause = envelope.cause {
            self = .refused("The review was refused: \(cause.message)")
            return
        }
        let summary = envelope.data["summary"]
        guard status == 0, let outcome = summary?["outcome"]?.stringValue else {
            self = .refused("The review ended with status \(status) and said nothing of the plan")
            return
        }
        let message = summary?["message"]?.stringValue ?? ""
        switch outcome {
        case SwipeReviewCall.atGate:
            guard let run = summary?["run_id"]?.stringValue, !run.isEmpty else {
                self = .refused("The review was prepared but named no plan to open")
                return
            }
            self = .atGate(runId: run)
        case SwipeReviewCall.nothing:
            // The engine names each answer that waits and no review can act on, with why (U1230).
            let words = "Nothing waits to be applied now; a phone's Approve or the app may have applied it."
            self = .refused(message.isEmpty ? words : "Nothing waits that a review can apply. \(message)")
        default:
            // The engine's own message follows the plain words, so its first step is never lost.
            let reason = summary?["reason"]?.stringValue ?? ""
            let words = SwipeReviewCall.said[reason] ?? "The review stopped (\(outcome))."
            self = .refused(message.isEmpty ? words : "\(words) \(message)")
        }
    }

    /// The line the menu and the window show for a refusal; none at the gate,
    /// since the gate window opens.
    public var line: MenuLine? {
        guard case .refused(let words) = self else { return nil }
        return MenuLine(.problem, "Not reviewed: \(words)")
    }

    /// Why the review button is held, nil when it may start a run: the app's
    /// own apply, a review already under way, a sync pass running, as Sync
    /// is held, or a backup running (U1081).
    public static func held(applying: Bool, reviewing: Bool, syncRunning: Bool, backingUp: Bool = false) -> String? {
        if reviewing { return "Preparing the review..." }
        if applying { return "The Mac app is applying the waiting swipes" }
        if syncRunning { return "A sync pass is running" }
        if backingUp { return BackupAvailability.held }
        return nil
    }
}
