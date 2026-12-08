import Foundation

/// What the swipe menu knows: the service, the phones, a pairing code shown,
/// and the line an action that failed left (U1011).
public struct SwipePanelState: Equatable, Sendable {
    public var service: Loaded<ServiceReading> = .notYet
    public var phones: Loaded<[PairedPhone]> = .notYet
    /// Nil until Pair a phone is chosen.
    public var pairing: Loaded<PairingCode>?
    /// Why the last action did not happen, cleared when the next one starts.
    public var actionProblem: String?
    /// Set when a Restart's last read found the service not loaded or not
    /// answering, kept until a read finds it loaded and answering (R-2297).
    public var serviceDown = false
    /// The tailnet's peers at the last refresh, nil when Tailscale could not be read (U1079).
    public var tailnet: [TailnetPeer]?

    public init() {}
}

/// Runs the swipe menu's verbs and keeps what they said.
///
/// Every fact comes from a `crate` verb's envelope; a refusal is kept as the
/// line the menu shows, never dropped.
public actor SwipePanel {
    public typealias Run = @Sendable (VerbCall) async -> VerbResult

    private let run: Run
    private let tailnet: @Sendable () async -> [TailnetPeer]?
    public private(set) var state = SwipePanelState()
    /// Every call made, in order, for the tests.
    public private(set) var calls: [VerbCall] = []
    /// The phones calls started, and the latest whose list was kept, so a
    /// read that started before a revoke never brings back the list it changed.
    private var phonesStarted = 0
    private var phonesKept = 0

    public init(run: @escaping Run, tailnet: @escaping @Sendable () async -> [TailnetPeer]? = { nil }) {
        self.run = run
        self.tailnet = tailnet
    }

    /// A panel that runs crate at the path the settings hold when each call starts.
    public static func live() -> SwipePanel {
        SwipePanel(run: { call in
            await CrateRunner(path: CrateSettings.cratePath()).run(call)
        }, tailnet: { await TailscaleStatus.read() })
    }

    private func call(_ verb: VerbCall) async -> VerbResult {
        calls.append(verb)
        return await run(verb)
    }

    /// Read the service and the phones again.
    @discardableResult
    public func refresh() async -> SwipePanelState {
        keepService(ServiceReading.loaded(await call(SwipeVerbs.service)))
        let started = startPhones()
        keepPhones(PhoneList.loaded(await call(SwipeVerbs.phones)), started: started)
        state.tailnet = await tailnet()
        return state
    }

    /// Read the service alone, as Install and Restart do after they run.
    @discardableResult
    public func refreshService() async -> SwipePanelState {
        keepService(ServiceReading.loaded(await call(SwipeVerbs.service)))
        return state
    }

    private func startPhones() -> Int {
        phonesStarted += 1
        return phonesStarted
    }

    private func keepPhones(_ phones: Loaded<[PairedPhone]>, started: Int) {
        guard started > phonesKept else { return }
        phonesKept = started
        state.phones = phones
    }

    /// The port of the last login item read, kept when a later read finds
    /// none, so a reinstall after an uninstall or a failed install goes back
    /// to the port the phone's front points at, never to crate's default.
    private var loginItemPort: Int?

    private func keepService(_ service: Loaded<ServiceReading>) {
        state.service = service
        if service.value?.down == false { state.serviceDown = false }
        if let reading = service.value, reading.installed {
            loginItemPort = reading.port
        }
    }

    /// The port to install on: the last login item's, else the port the
    /// service was read on, nil when neither was read, which takes crate's default.
    private var port: Int? { loginItemPort ?? state.service.value?.port }

    /// Run a phones verb that changes one phone; its envelope lists the phones
    /// after the change, so the list is what the verb said, never a guess.
    private func changePhone(_ verb: VerbCall, named: String) async -> SwipePanelState {
        state.actionProblem = nil
        let started = startPhones()
        let result = await call(verb)
        switch SwipeVerbs.data(result, verb: named) {
        case .failure(let problem):
            state.actionProblem = problem.message
        case .success:
            keepPhones(PhoneList.loaded(result, verb: named), started: started)
        }
        return state
    }

    /// Revoke `phone` for good, only once `confirm` answers yes to the one
    /// question it is asked (U1083); a no runs nothing and changes nothing.
    @discardableResult
    public func revoke(
        _ phone: PairedPhone, waiting: Readable<SwipeFacts>?,
        confirm: @Sendable (RevokeQuestion) async -> Bool
    ) async -> SwipePanelState {
        guard await confirm(RevokeQuestion(phone, waiting: waiting)) else { return state }
        return await changePhone(SwipeVerbs.revoke(phone.phone), named: "swipe phones --revoke")
    }

    /// Set whether `phone` never removes.
    @discardableResult
    public func setNeverRemoves(_ phone: String, _ on: Bool) async -> SwipePanelState {
        await changePhone(SwipeVerbs.neverRemoves(phone, on), named: "swipe phones --cap")
    }

    /// Install the login item on the port last read, then read the service again.
    @discardableResult
    public func install() async -> SwipePanelState {
        state.actionProblem = nil
        if case .failure(let problem) = SwipeVerbs.data(await call(SwipeVerbs.install(port: port)), verb: "swipe serve --install") {
            state.actionProblem = problem.message
        }
        keepService(ServiceReading.loaded(await call(SwipeVerbs.service)))
        return state
    }

    /// Uninstall the login item and install it again on the port it was read
    /// on, then read the service. There is no restart verb. An uninstall that
    /// refused while launchd then reads the item not loaded only settled late
    /// (R-2297), so the install runs anyway; any other refusal installs nothing.
    /// A last read of not loaded or not answering marks the service down.
    @discardableResult
    public func restart() async -> SwipePanelState {
        state.actionProblem = nil
        let port = self.port
        var install = true
        if case .failure(let problem) = SwipeVerbs.data(await call(SwipeVerbs.uninstall), verb: "swipe serve --uninstall") {
            keepService(ServiceReading.loaded(await call(SwipeVerbs.service)))
            install = state.service.value?.loaded == "not loaded"
            if !install { state.actionProblem = problem.message }
        }
        if install {
            if case .failure(let problem) = SwipeVerbs.data(
                await call(SwipeVerbs.install(port: port)), verb: "swipe serve --install") {
                state.actionProblem = problem.message
            }
            keepService(ServiceReading.loaded(await call(SwipeVerbs.service)))
        }
        state.serviceDown = state.service.value?.down == true
        return state
    }

    /// Make a pairing code for one phone with `cap`.
    @discardableResult
    public func pair(_ cap: PhoneCap) async -> SwipePanelState {
        state.pairing = PairingCode.loaded(await call(SwipeVerbs.pair(cap)))
        return state
    }

    /// Put the pairing code away.
    public func closePairing() {
        state.pairing = nil
    }
}
