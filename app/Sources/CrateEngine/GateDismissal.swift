import Foundation

/// Dismiss on an older gate (U1041): `crate run decide <run> <gate> abort
/// --actor app` after one confirm. It never passes `--continue`, so the verb
/// is not resumed and nothing is written but the answer in the run record.
/// The gate is read fresh off `crate run show` first, for the digest an
/// `app` answer must name (U962) and to see it still waits there.
public enum DismissStep: Equatable, Sendable {
    /// Ask the person, naming what is abandoned; nothing has been sent.
    case confirm(DismissOffer)
    case dismissed(String)
    case failed(String)
}

/// What the confirm is about, bound to the screen `run show` gave.
public struct DismissOffer: Equatable, Sendable {
    public let runId: String
    public let gate: String
    public let digest: String?
    public let question: String
    public let detail: String
}

public enum DismissCall {
    /// The abort, bound to the digest shown, never continued.
    public static func decide(_ offer: DismissOffer) -> VerbCall {
        var arguments = [
            "run", "decide", offer.runId, offer.gate, MenuSummary.dismissOption, "--actor", GateCall.actor,
        ]
        if let digest = offer.digest { arguments += ["--expect-digest", digest] }
        return VerbCall(arguments + ["--continue"])
    }
}

/// Runs the two calls, the read and, once confirmed, the abort.
public struct GateDismissal: Sendable {
    public typealias Run = StatusRefresher.Run
    private let run: Run

    public init(run: @escaping Run) { self.run = run }

    /// A dismissal that runs crate at the settings' path.
    public static func live() -> GateDismissal {
        GateDismissal { call in await GateSession.liveRun(call) { _ in } }
    }

    /// Read the gate fresh and ask; only `run show` is sent.
    public func prepare(_ older: OlderGate) async -> DismissStep {
        guard older.dismissable else {
            return .failed("\(older.name) offers no abort, so it can only be opened")
        }
        let result = await run(GateCall.show(older.runId))
        if let problem = unread(result, "run show") { return .failed(problem) }
        guard case .envelope(let envelope, _, _) = result else {
            return .failed("crate run show printed no envelope")
        }
        if let cause = envelope.cause { return .failed("crate run show was refused: \(cause.message)") }
        let screen: GateScreen
        do {
            screen = try GateScreen.read(envelope)
        } catch {
            return .failed(String(describing: error))
        }
        guard screen.runId == older.runId, screen.name == older.gate else {
            return .failed("\(older.name) no longer waits; it was answered or moved on")
        }
        guard screen.options.contains(MenuSummary.dismissOption) else {
            return .failed("\(older.name) offers no abort, so it can only be opened")
        }
        return .confirm(DismissOffer(
            runId: older.runId, gate: older.gate, digest: screen.digest,
            question: older.dismissQuestion, detail: older.dismissDetail))
    }

    /// Send the abort the person confirmed on `offer`.
    public func dismiss(_ offer: DismissOffer) async -> DismissStep {
        let result = await run(DismissCall.decide(offer))
        if let problem = unread(result, "run decide") { return .failed(problem) }
        guard case .envelope(let envelope, let status, _) = result else {
            return .failed("crate run decide printed no envelope")
        }
        if let cause = envelope.cause { return .failed("Not dismissed: \(cause.message)") }
        guard status == 0 else { return .failed("crate run decide exited with status \(status)") }
        return .dismissed("Dismissed")
    }
}
