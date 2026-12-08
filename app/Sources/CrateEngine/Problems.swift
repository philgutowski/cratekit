import Foundation

/// One problem the verdict counts (U1081): what is wrong in a plain
/// sentence, the one step that settles it, and the engine's own message.
public struct Problem: Equatable, Sendable {
    public enum Step: Equatable, Sendable {
        case refresh
        case checkClock
        case updateApp

        public var title: String {
            switch self {
            case .refresh: return "Refresh"
            case .checkClock: return "Check the Mac's date and time, then back up now"
            case .updateApp: return "Update the app"
            }
        }
    }

    public let what: String
    public let step: Step
    public let message: String

    public init(_ what: String, _ step: Step, _ message: String) {
        self.what = what
        self.step = step
        self.message = message
    }
}

/// Every problem in one list, the one the verdict's count is taken from, so
/// the count and the list cannot disagree. Each line stays in its own
/// section too.
public enum Problems {
    /// Said under the list, since a problem a refresh does not clear is a
    /// session's to read.
    public static let stays = "If one is still here after a refresh, use Copy details and hand them to a session."

    /// The problems of a reading, in the order the window lists them.
    public static func of(_ glance: Glance) -> [Problem] {
        var found: [Problem] = []
        if case .unknown(let word) = glance.attention {
            found.append(Problem(
                "Status said a word this app does not know, so it is read as a failure", .updateApp,
                "crate status said \"\(word)\""))
        }
        if case .unreadable(let message) = glance.backup {
            found.append(Problem("The backup ages could not be read", .refresh, message))
        }
        if case .value(let ages) = glance.backup {
            let ahead = [("Files backup", ages.files), ("Database backup", ages.database)]
                .filter { $0.1.state == .recordedInTheFuture }
            if !ahead.isEmpty {
                found.append(Problem(
                    "A backup is recorded ahead of now", .checkClock,
                    ahead.flatMap { StatusMenu.portionLines($0.0, $0.1) }.map(\.text).joined(separator: "; ")))
            }
        }
        if case .unreadable(let message) = glance.rekordbox {
            found.append(Problem("Whether rekordbox is open could not be checked", .refresh, message))
        }
        if case .unreadable(let message) = glance.jobsRunning {
            found.append(Problem("The running jobs could not be read", .refresh, message))
        }
        switch glance.gates {
        case .unreadable(let message):
            found.append(Problem("The waiting approvals could not be read", .refresh, message))
        case .value(let items):
            for item in items {
                if case .unreadable(let runId, let message) = item {
                    found.append(Problem("One run's record could not be read", .refresh, "Run \(runId): \(message)"))
                }
            }
        }
        if case .unreadable(let message)? = glance.night {
            found.append(Problem("The night pass record could not be read", .refresh, message))
        }
        if case .unreadable(let message) = glance.swipe {
            found.append(Problem("The phone's swipes could not be read", .refresh, message))
        }
        for (key, message) in glance.otherUnreadable.sorted(by: { $0.key < $1.key }) {
            found.append(Problem(
                "A part of status this app does not know could not be read", .refresh, "\(key): \(message)"))
        }
        // A fail the list cannot place is still a problem, never All good.
        if glance.attention == .fail && found.isEmpty {
            found.append(Problem(
                "Status says something failed and names nothing this app can place", .refresh,
                "crate status said fail"))
        }
        return found
    }

    /// What the app knows: a failed call leads with why status could not be
    /// read, since the last good reading is not current.
    public static func of(_ state: StatusState) -> [Problem] {
        if let current = state.current { return of(current.glance) }
        guard let failure = state.failure else { return [] }
        return [Problem("Status could not be read", .refresh, failure.message)]
    }

    /// The list as the window's lines, each problem's sentence and its step,
    /// the engine's message under Details as the window keeps the engine's
    /// own words (U1083).
    public static func lines(_ problems: [Problem]) -> [MenuLine] {
        guard !problems.isEmpty else { return [] }
        let heading = problems.count == 1 ? "1 problem:" : "\(problems.count) problems:"
        return [MenuLine(.heading, heading)]
            + problems.flatMap { problem in
                [MenuLine(.problem, problem.what),
                 MenuLine(.item, "Next: \(problem.step.title)"),
                 MenuLine(.detail, problem.message)]
            }
            + [MenuLine(.item, stays)]
    }

    /// Copy details: the verdict, every problem and its message, and when
    /// status was read, as text to hand to a session.
    public static func details(_ state: StatusState, verdict: String? = nil, timeZone: TimeZone = .current) -> String {
        var made = ["Cratekit status", "Verdict: \(verdict ?? MenuSummary.of(state).verdict)"]
        if let current = state.current {
            made.append("Read at \(StatusMenu.stamp(current.at, timeZone))")
        } else if let failedAt = state.failedAt {
            made.append("Failed at \(StatusMenu.stamp(failedAt, timeZone))")
            if let last = state.lastGood { made.append("Last good reading at \(StatusMenu.stamp(last.at, timeZone))") }
        } else {
            made.append("Not read yet")
        }
        let problems = of(state)
        made.append(problems.isEmpty ? "No problems" : "Problems: \(problems.count)")
        for (index, problem) in problems.enumerated() {
            made.append("\(index + 1). \(problem.what)")
            made.append("   Next: \(problem.step.title)")
            made.append("   \(problem.message)")
        }
        return made.joined(separator: "\n") + "\n"
    }
}
