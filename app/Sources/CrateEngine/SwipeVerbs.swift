import Foundation

/// What the swipe menu shows for one fact: not read yet, read, or the line
/// that says why it could not be (U1011).
public enum Loaded<Value: Equatable & Sendable>: Equatable, Sendable {
    case notYet
    case value(Value)
    case problem(String)

    public var value: Value? {
        if case .value(let found) = self { return found }
        return nil
    }
}

/// The calls the swipe menu makes, each an existing `crate` verb under
/// `--output json`. The app reads these and never the swipe store's files.
public enum SwipeVerbs {
    /// The login item, launchd, the port and the Tailscale name, writing nothing.
    public static let service = VerbCall(["swipe", "serve", "--installed"], timeout: 30)
    /// Install the login item on `port`, the one the service is read on, so
    /// Restart and a reinstall keep the port the phone's front points at; nil
    /// takes crate's default, for a Mac with no login item read yet.
    public static func install(port: Int?) -> VerbCall {
        VerbCall(["swipe", "serve", "--install"] + (port.map { ["--port", String($0)] } ?? []), timeout: 60)
    }
    /// Boot the login item out and delete its plist, the first half of Restart.
    public static let uninstall = VerbCall(["swipe", "serve", "--uninstall"], timeout: 60)
    /// Every phone ever paired, with its cap and when it last synced.
    public static let phones = VerbCall(["swipe", "phones"], timeout: 30)

    /// Revoke `phone` for good.
    public static func revoke(_ phone: String) -> VerbCall {
        VerbCall(["swipe", "phones", "--revoke", phone], timeout: 30)
    }

    /// Set `phone`'s cap: `mark` when it never removes, else `remove`, where
    /// the library's own setting still decides (U1003).
    public static func neverRemoves(_ phone: String, _ on: Bool) -> VerbCall {
        VerbCall(["swipe", "phones", "--cap", phone, on ? PhoneCap.mark.rawValue : PhoneCap.remove.rawValue],
                 timeout: 30)
    }

    /// A new pairing code for one phone with `cap`, which has no default.
    public static func pair(_ cap: PhoneCap) -> VerbCall {
        VerbCall(["swipe", "pair", "--cap", cap.rawValue], timeout: 30)
    }

    /// The envelope's `data` when the verb succeeded, else one line saying
    /// why not, naming the verb and, for a refusal, its reason and cause.
    public static func data(_ result: VerbResult, verb: String) -> Result<JSONValue, SwipeProblem> {
        let named = "crate \(verb)"
        switch result {
        case .setup(let setup):
            return .failure(SwipeProblem(setup.summary))
        case .launchFailed(let reason):
            return .failure(SwipeProblem("crate could not be started: \(reason)"))
        case .timedOut(let after, let stderr):
            return .failure(SwipeProblem(
                "\(named) did not answer within \(Int(after)) seconds" + StatusFailure.said(stderr)))
        case .signalled(let signal, let stderr):
            return .failure(SwipeProblem("\(named) was ended by signal \(signal)" + StatusFailure.said(stderr)))
        case .undecodable(let status, _, let reason, let stderr):
            return .failure(SwipeProblem(
                "\(named) printed no envelope (\(reason)), exiting with status \(status)"
                    + StatusFailure.said(stderr)))
        case .envelope(let envelope, let status, let stderr):
            if let cause = envelope.cause {
                var line = "\(named) refused (\(cause.reason)): \(cause.message)"
                if let step = cause.remediation.steps.first { line += "; \(step)" }
                return .failure(SwipeProblem(line, reason: cause.reason))
            }
            if status != 0 {
                return .failure(SwipeProblem("\(named) exited with status \(status)" + StatusFailure.said(stderr)))
            }
            return .success(envelope.data)
        }
    }
}

/// Why a swipe verb gave nothing to show: one line, and a refusal's reason.
public struct SwipeProblem: Error, Equatable, Sendable {
    public let message: String
    public let reason: String?

    public init(_ message: String, reason: String? = nil) {
        self.message = message
        self.reason = reason
    }
}

/// A phone's cap, as `crate swipe pair --cap` and `crate swipe phones --cap` take it.
public enum PhoneCap: String, Equatable, Sendable, CaseIterable {
    /// Its dislikes remove when the library's `swipe.dislike` says remove too.
    case remove
    /// Its dislikes never remove a track.
    case mark
}

/// A shape a verb printed that this app cannot read, said with where.
struct ShapeError: Error {
    let message: String
}

extension JSONValue {
    func required(_ key: String, in what: String) throws -> JSONValue {
        guard let found = self[key] else { throw ShapeError(message: "\(what) has no \(key)") }
        return found
    }

    func text(_ key: String, in what: String) throws -> String {
        guard let found = try required(key, in: what).stringValue else {
            throw ShapeError(message: "\(what)'s \(key) is not text")
        }
        return found
    }

    func optionalText(_ key: String, in what: String) throws -> String? {
        let found = try required(key, in: what)
        if found.isNull { return nil }
        guard let text = found.stringValue else { throw ShapeError(message: "\(what)'s \(key) is not text") }
        return text
    }

    /// A whole number a later engine added, nil when absent or null (U1058).
    func optionalCount(_ key: String, in what: String) throws -> Int? {
        guard let found = self[key], !found.isNull else { return nil }
        guard let number = found.numberValue, number >= 0, number == number.rounded(),
            number <= 9_007_199_254_740_992
        else { throw ShapeError(message: "\(what)'s \(key) is not a whole number") }
        return Int(number)
    }

    func flag(_ key: String, in what: String) throws -> Bool {
        guard let found = try required(key, in: what).boolValue else {
            throw ShapeError(message: "\(what)'s \(key) is not true or false")
        }
        return found
    }
}
