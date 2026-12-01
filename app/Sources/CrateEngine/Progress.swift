import Foundation

/// The progress event schema this app reads, `tests/schemas/progress.v1.json`.
/// An event naming another schema is skipped and counted, never read as one
/// of these (U967).
public let supportedProgressSchema = "progress/1"

/// A `step` event: the step a chain has reached, `index` of `of`.
public struct ProgressStep: Equatable, Sendable {
    public let index: Int
    public let of: Int
    public let name: String
    public let command: String?
    public let detail: String?
}

/// A `job` event: a job a step drives, and its counts as the queue holds them.
public struct ProgressJob: Equatable, Sendable {
    public let jobId: String
    public let step: String
    public let state: String
    /// Nil when the event's progress carries no such whole number.
    public let total: Int?
    public let settled: Int?
}

/// One line a verb wrote on standard error under `--progress json`.
public enum ProgressEvent: Equatable, Sendable {
    case step(ProgressStep)
    case job(ProgressJob)
    case line(String)
    case end(exitCode: Int)

    /// The event `line` holds, or nil when it is not one this app reads.
    public static func decode(_ line: String) -> ProgressEvent? {
        guard let bytes = line.data(using: .utf8),
            let value = try? JSONDecoder().decode(JSONValue.self, from: bytes),
            value["schema"]?.stringValue == supportedProgressSchema,
            let kind = value["kind"]?.stringValue
        else { return nil }
        switch kind {
        case "step":
            guard let index = whole(value["index"]), let of = whole(value["of"]),
                let name = value["name"]?.stringValue
            else { return nil }
            return .step(
                ProgressStep(
                    index: index, of: of, name: name,
                    command: value["command"]?.stringValue,
                    detail: value["detail"]?.stringValue))
        case "job":
            guard let jobId = value["job_id"]?.stringValue,
                let step = value["step"]?.stringValue,
                let state = value["state"]?.stringValue,
                value["progress"]?.objectValue != nil
            else { return nil }
            return .job(
                ProgressJob(
                    jobId: jobId, step: step, state: state,
                    total: whole(value["progress"]?["total"]),
                    settled: whole(value["progress"]?["settled"])))
        case "line":
            guard let text = value["text"]?.stringValue else { return nil }
            return .line(text)
        case "end":
            guard let code = whole(value["exit_code"]) else { return nil }
            return .end(exitCode: code)
        default:
            return nil
        }
    }

    /// A whole number, never one with a fraction.
    private static func whole(_ value: JSONValue?) -> Int? {
        guard let number = value?.numberValue, number == number.rounded(),
            abs(number) <= 9_007_199_254_740_992
        else { return nil }
        return Int(number)
    }

    /// The event as one line a person reads.
    public var text: String {
        switch self {
        case .step(let step):
            return "step \(step.index) of \(step.of), \(step.name)"
        case .job(let job):
            let counts = job.total.map { total in "\(job.settled ?? 0) of \(total) settled, " } ?? ""
            return "\(job.step) job: \(counts)\(job.state)"
        case .line(let text):
            return text
        case .end(let code):
            return "ended with exit code \(code)"
        }
    }
}

/// A pass's progress as read so far from its standard error.
public struct SyncProgress: Equatable, Sendable {
    /// The step the pass last reached.
    public private(set) var step: ProgressStep?
    /// The job the current step drives, when it named one.
    public private(set) var job: ProgressJob?
    /// The last event read.
    public private(set) var last: ProgressEvent?
    /// The lines before `end` that were not an event this app reads.
    public private(set) var skipped = 0
    /// The exit code `end` carried, once it was read.
    public private(set) var endedWith: Int?

    public init() {}

    /// Read one line of standard error.
    ///
    /// After `end`, what crate writes is its own closing text for a person,
    /// so it is neither progress nor counted.
    public mutating func read(_ line: String) {
        if endedWith != nil { return }
        if line.allSatisfy({ $0.isWhitespace }) { return }
        guard let event = ProgressEvent.decode(line) else {
            skipped += 1
            return
        }
        last = event
        switch event {
        case .step(let next):
            if next.name != step?.name { job = nil }
            step = next
        case .job(let next):
            job = next
        case .line:
            break
        case .end(let code):
            endedWith = code
        }
    }

    /// The menu's progress lines: the step, the job's counts, and the skipped
    /// lines when there were any.
    public var lines: [MenuLine] {
        var made = [MenuLine(.heading, step.map { ProgressEvent.step($0).text } ?? "Sync is starting")]
        if let job { made.append(MenuLine(.item, ProgressEvent.job(job).text)) }
        if skipped > 0 {
            made.append(MenuLine(.problem, "\(skipped) line(s) of crate's progress could not be read"))
        }
        return made
    }
}
