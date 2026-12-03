import Foundation

/// Where the swipe service stands, read from `crate swipe serve --installed`
/// (U1008), with the Tailscale name a phone reaches it at (U1011).
public struct ServiceReading: Equatable, Sendable {
    /// Whether the login item's plist is there.
    public let installed: Bool
    /// launchd's word for it: `loaded`, `not loaded` or `unknown`.
    public let loaded: String
    /// Whether the service answered its page on the loopback port.
    public let answering: Bool
    public let port: Int
    /// Every way the plist differs from the login item this build writes.
    public let problems: [String]
    /// The HTTPS address Tailscale gives this Mac, nil when it could not be read.
    public let address: String?
    /// Why there is no address, empty when there is one.
    public let addressSaid: String

    /// Read not loaded, or not answering: down after a Restart (R-2297).
    /// launchd unread while it answers is not down, since absence is not read.
    public var down: Bool { !answering || loaded == "not loaded" }

    public var state: ServiceState {
        if answering { return .answering }
        return installed ? .stopped : .notInstalled
    }

    /// Read the envelope's `data`.
    public static func decode(_ data: JSONValue) throws -> ServiceReading {
        let summary = try data.required("summary", in: "the envelope's data")
        let item = try summary.required("login_item", in: "the summary")
        let what = "the login item"
        guard let port = try item.required("port", in: what).numberValue,
              port == port.rounded(), port >= 0, port <= 65_535 else {
            throw ShapeError(message: "\(what)'s port is not a port number")
        }
        guard let problems = try item.required("problems", in: what).arrayValue?.compactMap(\.stringValue),
              problems.count == item["problems"]?.arrayValue?.count else {
            throw ShapeError(message: "\(what)'s problems are not a list of text")
        }
        let tailscale = try summary.required("tailscale", in: "the summary")
        return ServiceReading(
            installed: try item.flag("installed", in: what),
            loaded: try item.text("loaded", in: what),
            answering: try item.flag("answering", in: what),
            port: Int(port),
            problems: problems,
            address: try tailscale.optionalText("address", in: "tailscale"),
            addressSaid: try tailscale.text("said", in: "tailscale"))
    }

    /// What a run of `crate swipe serve --installed` came to.
    public static func loaded(_ result: VerbResult) -> Loaded<ServiceReading> {
        switch SwipeVerbs.data(result, verb: "swipe serve --installed") {
        case .failure(let problem):
            return .problem(problem.message)
        case .success(let data):
            do {
                return .value(try decode(data))
            } catch let error as ShapeError {
                return .problem("crate swipe serve --installed printed what this app cannot read: \(error.message)")
            } catch {
                return .problem("crate swipe serve --installed could not be read: \(error)")
            }
        }
    }
}

/// The three words the swipe row says.
public enum ServiceState: Equatable, Sendable {
    case notInstalled
    /// The login item is there and the service does not answer.
    case stopped
    case answering
}

/// What the swipe row offers.
public enum ServiceAction: Hashable, Sendable {
    case install
    case restart
}

public enum ServiceMenu {
    /// The swipe row's lines, opening with the service down when a Restart
    /// left it so (R-2297).
    public static func lines(_ service: Loaded<ServiceReading>, down: Bool = false) -> [MenuLine] {
        let read = readLines(service)
        return down ? [MenuLine(.problem, "Swipe service is down")] + read : read
    }

    private static func readLines(_ service: Loaded<ServiceReading>) -> [MenuLine] {
        switch service {
        case .notYet:
            return [MenuLine(.item, "Swipe service: not read yet")]
        case .problem(let message):
            return [MenuLine(.problem, "Swipe service could not be read: \(message)")]
        case .value(let reading):
            var made: [MenuLine]
            switch reading.state {
            case .answering:
                let how = reading.installed ? "" : ", though no login item keeps it running"
                made = [MenuLine(.item, "Swipe service: answering on port \(reading.port)\(how)")]
            case .stopped:
                made = [MenuLine(.problem,
                                 "Swipe service: installed, not answering on port \(reading.port) (launchd: \(reading.loaded))")]
            case .notInstalled:
                made = [MenuLine(.problem, "Swipe service: no login item installed")]
            }
            made += reading.problems.map { MenuLine(.problem, "Login item: \($0)") }
            if let address = reading.address {
                made.append(MenuLine(.item, "Phones reach it at \(address)"))
            } else {
                made.append(MenuLine(.problem, "No Tailscale address: \(reading.addressSaid)"))
            }
            return made
        }
    }

    /// What the row offers: Install when no login item is there, Restart when
    /// one is, and both when its plist differs from what this build writes,
    /// since Install replaces it, or when a Restart left the service down.
    public static func actions(_ service: Loaded<ServiceReading>, down: Bool = false) -> [ServiceAction] {
        guard let reading = service.value else { return [.install] }
        if !reading.installed { return [.install] }
        return reading.problems.isEmpty && !down ? [.restart] : [.install, .restart]
    }
}
