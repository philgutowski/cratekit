import Foundation

/// One device on the tailnet as the Mac's Tailscale sees it (U1079).
public struct TailnetPeer: Equatable, Sendable {
    /// The device's name on the tailnet as a person knows it (U1084): its
    /// MagicDNS label, else its host name, never `localhost`.
    public let name: String
    /// Tailscale's word for its system, `iOS` for an iPhone or iPad.
    public let os: String
    public let online: Bool

    public init(name: String, os: String, online: Bool) {
        self.name = name
        self.os = os
        self.online = online
    }

    public var isPhone: Bool { os.lowercased() == "ios" }
}

/// Reads `tailscale status --json` from the command line inside the Tailscale
/// app, since `tailscale` is not on the path (U1079). Every way it can fail,
/// not installed, not running, too slow or unreadable, is nil: the menu then
/// says only how long a phone has been away, never that it could not tell.
public enum TailscaleStatus {
    public static let binary = "/Applications/Tailscale.app/Contents/MacOS/Tailscale"
    public static let timeout: TimeInterval = 5

    /// The peers in a status document, or nil when it is not one, or when the
    /// Mac's own Tailscale is not running, since its peers' state is then stale.
    public static func peers(_ data: Data) -> [TailnetPeer]? {
        guard let status = try? JSONDecoder().decode(JSONValue.self, from: data),
              status["BackendState"]?.stringValue == "Running" else { return nil }
        guard let table = status["Peer"], !table.isNull else { return [] }
        guard let members = table.objectValue else { return nil }
        var made: [TailnetPeer] = []
        for key in members.keys.sorted() {
            guard let peer = members[key], let host = peer["HostName"]?.stringValue,
                  let online = peer["Online"]?.boolValue else { return nil }
            let os = peer["OS"]?.stringValue ?? ""
            let name = name(dns: peer["DNSName"]?.stringValue, host: host, os: os)
            made.append(TailnetPeer(name: name, os: os, online: online))
        }
        return made
    }

    /// A peer's name (U1084). An iPhone reports its `HostName` as `localhost`,
    /// so the first label of its MagicDNS name, `iphone-15-plus` from
    /// `iphone-15-plus.example.ts.net.`, comes first; the host name only when
    /// that is absent or empty; and a device named by `localhost` alone is
    /// said as "a phone", or "a device" when it is not one.
    static func name(dns: String?, host: String, os: String) -> String {
        for candidate in [label(dns ?? ""), host] where !candidate.isEmpty && !isLocalhost(candidate) {
            return candidate
        }
        return os.lowercased() == "ios" ? unnamedPhone : unnamedDevice
    }

    /// What a device with no name but `localhost` is called (U1084).
    public static let unnamedPhone = "a phone"
    public static let unnamedDevice = "a device"

    static func label(_ dns: String) -> String {
        var trimmed = Substring(dns.trimmingCharacters(in: .whitespaces))
        while trimmed.hasSuffix(".") { trimmed = trimmed.dropLast() }
        return String(trimmed.split(separator: ".", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
    }

    static func isLocalhost(_ name: String) -> Bool { name.lowercased() == "localhost" }

    /// Run the app's command line once, at most `timeout`, off the caller's thread.
    public static func read(binary: String = binary, timeout: TimeInterval = timeout) async -> [TailnetPeer]? {
        await withCheckedContinuation { continuation in
            DispatchQueue.global(qos: .utility).async {
                continuation.resume(returning: readBlocking(binary: binary, timeout: timeout))
            }
        }
    }

    static func readBlocking(binary: String, timeout: TimeInterval) -> [TailnetPeer]? {
        guard FileManager.default.isExecutableFile(atPath: binary) else { return nil }
        let process = Process()
        process.executableURL = URL(fileURLWithPath: binary)
        process.arguments = ["status", "--json"]
        // Tailscale's documented setting for using the app's binary as its
        // command line, so the read never raises Tailscale's window.
        process.environment = ["TAILSCALE_BE_CLI": "1", "PATH": CrateEnvironment.systemPath]
        process.standardInput = FileHandle.nullDevice
        process.standardError = FileHandle.nullDevice
        let out = Pipe()
        process.standardOutput = out
        let exited = DispatchSemaphore(value: 0)
        process.terminationHandler = { _ in exited.signal() }
        let collected = DataBox()
        out.fileHandleForReading.readabilityHandler = { handle in
            collected.append(handle.availableData)
        }
        do { try process.run() } catch { return nil }
        if exited.wait(timeout: .now() + timeout) == .timedOut {
            process.terminate()
            out.fileHandleForReading.readabilityHandler = nil
            return nil
        }
        out.fileHandleForReading.readabilityHandler = nil
        collected.append(out.fileHandleForReading.readDataToEndOfFile())
        guard process.terminationStatus == 0 else { return nil }
        return peers(collected.data)
    }
}

/// Bytes gathered from a pipe's handler thread.
private final class DataBox: @unchecked Sendable {
    private let lock = NSLock()
    private var bytes = Data()

    func append(_ chunk: Data) {
        lock.lock()
        bytes.append(chunk)
        lock.unlock()
    }

    var data: Data {
        lock.lock()
        defer { lock.unlock() }
        return bytes
    }
}

/// What the menu says of a paired phone that has not reached the Mac in over
/// a day (U1079). The swipe service sits behind `tailscale serve` on loopback
/// and records no tailnet address for a phone, so no paired phone is matched
/// to a peer: every iOS peer offline is named, none guessed.
public enum PhoneReach {
    /// A phone is away once its last sync is older than this.
    public static let awayAfter = 86_400

    public static let connectStep = "open the Tailscale app on the phone and tap Connect"

    /// Each paired phone away, with how long, oldest first by the list's order.
    public static func away(_ phones: [PairedPhone], now: Date) -> [(label: String, seconds: Int)] {
        phones.compactMap { phone in
            guard let at = phone.lastSynced, let seconds = MenuSummary.seconds(since: at, at: now),
                  seconds > awayAfter else { return nil }
            return (phone.label, seconds)
        }
    }

    /// The iOS peers Tailscale shows offline, by name; nil when it could not be read.
    public static func offline(_ tailnet: [TailnetPeer]?) -> [String]? {
        tailnet.map { $0.filter { $0.isPhone && !$0.online }.map(\.name) }
    }

    /// The full sentences, one per phone away, for the window and the Phones submenu.
    public static func sentences(_ facts: PhoneFacts, now: Date) -> [String] {
        guard case .value(let phones) = facts.phones else { return [] }
        let off = offline(facts.tailnet) ?? []
        return away(phones, now: now).map { phone in
            var said = "\(phone.label) has not reached the Mac in \(MenuSummary.span(phone.seconds))."
            if !off.isEmpty {
                said += " \(opening(list(off))) \(off.count == 1 ? "is" : "are") off Tailscale: \(connectStep), then open Sift."
            }
            return said
        }
    }

    /// The Phones line's short form, nil when no phone is away. The age comes
    /// before the label, so the menu's clip cuts a long label and never the age;
    /// no Tailscale device is named here, since none is matched to the phone.
    public static func short(_ facts: PhoneFacts, now: Date) -> String? {
        guard case .value(let phones) = facts.phones, let first = away(phones, now: now).first else { return nil }
        return "Phones: \(MenuSummary.span(first.seconds)) since \(first.label) synced"
    }

    /// A list that opens a sentence with an unnamed device takes a capital,
    /// "A phone is off Tailscale"; a device's own name is never changed.
    static func opening(_ said: String) -> String {
        for word in [TailscaleStatus.unnamedPhone, TailscaleStatus.unnamedDevice] where said.hasPrefix(word) {
            return word.prefix(1).uppercased() + said.dropFirst()
        }
        return said
    }

    static func list(_ names: [String]) -> String {
        guard names.count > 1, let last = names.last else { return names.first ?? "" }
        return names.dropLast().joined(separator: ", ") + " and " + last
    }
}
