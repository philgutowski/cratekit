import Foundation

/// The menu as Phillip reads it at a glance (U1041): a plain verdict, up to
/// three things that need him, one short line each for the library, sync and
/// the phones, gates idle past the retire age in an Older submenu, and every
/// detail one step away in the Cratekit window. No verb, gate, job or run id,
/// phone id, ISO time or flag reaches a title here; the window keeps them.
public struct MenuSummary: Equatable, Sendable {
    /// How the verdict reads, which sets the icon.
    public enum Tone: Equatable, Sendable, CaseIterable {
        case reading
        case good
        case working
        case needsYou
        case problem
    }

    public let verdict: String
    public let tone: Tone
    /// How many things wait on a person, the icon's count.
    public let count: Int
    /// Most urgent first, at most `MenuSummary.needsYouLimit`.
    public let needsYou: [MenuAction]
    public let library: String
    public let sync: String
    /// Whether the Sync item may start a pass.
    public let syncEnabled: Bool
    public let phones: String
    /// The address a phone reaches the swipe service at, for Copy phone address.
    public let phoneAddress: String?
    /// The action for a phone's answers waiting on a person (U1078), which the
    /// window's Phones and swipes section carries too; nil when none wait.
    public let swipe: MenuAction?
    /// The night pass's stop in words, nil unless it stopped or was refused.
    public let night: MenuAction?
    public let older: [OlderGate]
    /// How the app's last pass ended, under the Sync item (U1082); nil while
    /// a pass runs or before one ended.
    public var lastSync: MenuAction? = nil

    public static let needsYouLimit = 3
    /// About 360 points of menu text, at the menu's 13 point system font.
    public static let titleLimit = 56
    /// What `Open Cratekit...`, Refresh and Quit add to the count of items.
    static let fixedItems = 3

    /// Every title the menu shows at its top level, in order, for the tests
    /// that read the menu without a screen.
    public var titles: [String] {
        var made = [verdict] + needsYou.map(\.title) + [library, sync]
        if let lastSync { made.append(lastSync.title) }
        made.append(phones)
        if let night { made.append(night.title) }
        if !older.isEmpty { made.append(Self.olderTitle(older.count)) }
        return made
    }

    /// Top level items, the fixed ones counted.
    public var itemCount: Int { titles.count + Self.fixedItems }

    public static func olderTitle(_ count: Int) -> String { "\(PlainWords.olderApprovals) (\(count))" }

    /// The SF Symbol of this summary's badge on the menu bar's mark (U1067):
    /// a filled shape per tone, so the state never reads by colour alone.
    public var symbolName: String { Self.badge(tone) }

    /// The window's verdict symbol, the outline the menu bar showed before
    /// the mark, kept so the window is unchanged.
    public var verdictSymbolName: String {
        switch tone {
        case .reading: return "ellipsis.circle"
        case .good: return "checkmark.circle"
        case .working: return "arrow.triangle.2.circlepath"
        case .needsYou: return "hand.raised"
        case .problem: return "xmark.octagon"
        }
    }

    public static func badge(_ tone: Tone) -> String {
        switch tone {
        case .reading: return "ellipsis.circle.fill"
        case .good: return "checkmark.circle.fill"
        case .working: return "arrow.triangle.2.circlepath.circle.fill"
        case .needsYou: return "hand.raised.circle.fill"
        case .problem: return "xmark.octagon.fill"
        }
    }

    /// The count beside the icon, nil when nothing waits on a person.
    public var badge: String? { count > 0 ? String(count) : nil }

    /// What the icon says to a screen reader and in its tooltip.
    public var label: String { "Cratekit: \(verdict)" }
}

/// What a menu item opens.
public enum MenuTarget: Equatable, Sendable {
    /// The gate window on this run's gate.
    case gate(runId: String)
    /// The backup acknowledgment a pass stopped at.
    case acknowledgment(passRun: String?)
    /// The Cratekit window, at a section.
    case window(DetailSection)
    /// Bring `crate swipe apply` to its gate and open the gate window on that
    /// run (U1078); the person answers there, nothing is applied by the click.
    case swipeReview
}

/// One item that does something.
public struct MenuAction: Equatable, Sendable {
    public let title: String
    public let target: MenuTarget

    public init(_ title: String, _ target: MenuTarget) {
        self.title = title
        self.target = target
    }
}

/// A gate idle past the retire age, in the Older submenu.
public struct OlderGate: Equatable, Sendable {
    public let runId: String
    public let gate: String
    /// Its plain name and how long it has waited, as the submenu shows it.
    public let title: String
    /// Its plain name alone.
    public let name: String
    /// How long it has waited, in words.
    public let age: String
    public let writesDatabase: Bool
    /// Only a gate that offers `abort` is dismissed; another is only opened.
    public let dismissable: Bool

    /// The confirm's question, naming what is abandoned.
    public var dismissQuestion: String { "Dismiss the \(name.lowercased())?" }

    /// The confirm's detail.
    public var dismissDetail: String {
        let writes = writesDatabase
            ? "Nothing it planned is written to the library."
            : "Nothing it planned is written."
        return "It has waited \(age). Dismissing stops it here. " + writes + " Starting it again asks again."
    }
}

/// The swipe service and the phones as the summary reads them, from the
/// app's swipe panel. Nil fields are not read yet.
public struct PhoneFacts: Equatable, Sendable {
    public let service: Loaded<ServiceReading>
    public let phones: Loaded<[PairedPhone]>
    /// The tailnet's peers as the Mac's Tailscale shows them, nil when it
    /// could not be read (U1079).
    public var tailnet: [TailnetPeer]? = nil

    public init(service: Loaded<ServiceReading>, phones: Loaded<[PairedPhone]>, tailnet: [TailnetPeer]? = nil) {
        self.service = service
        self.phones = phones
        self.tailnet = tailnet
    }

    public static let notYet = PhoneFacts(service: .notYet, phones: .notYet)
}

extension MenuSummary {
    /// The action the app's last pass leaves the menu: the backup
    /// acknowledgment it stopped at. A pass stopped at its landing leaves
    /// none, since the glance's gate is that landing's one action (U1064).
    /// A pass refused, failed or stopped on earlier passes left open leaves
    /// one action showing why, until the next pass starts (U1082).
    public static func pending(after ending: SyncEnding?) -> [MenuAction] {
        if case .some(.atAcknowledgment(_, _, let passRun)) = ending {
            return [MenuAction(backupCheckTitle, .acknowledgment(passRun: passRun))]
        }
        if let ending, ending.stopped { return [stoppedSync] }
        return []
    }

    /// The action a stopped pass leaves.
    public static let stoppedSync = MenuAction("Show why the sync stopped...", .window(.sync))

    /// The action for the backup check a pass stopped at (U1083).
    public static let backupCheckTitle = "Confirm the backups are recent..."

    /// The menu's words for the backup check in the verdict's count.
    static let backupCheckCount = "a backup check"

    /// The summary of what the app knows at `now`. `syncRunning` is the app's
    /// own pass; `pending` is an action the app's last pass left, the backup
    /// acknowledgment, put first.
    public static func of(
        _ state: StatusState,
        phones: PhoneFacts = .notYet,
        syncRunning: Bool = false,
        backupRunning: Bool = false,
        pending: [MenuAction] = [],
        progress: SyncProgress? = nil,
        lastSync: LastSync? = nil,
        now: Date = Date()
    ) -> MenuSummary {
        var made = summary(state, phones: phones, syncRunning: syncRunning || progress != nil,
                           backupRunning: backupRunning, pending: pending, progress: progress, now: now)
        // Said until the next pass starts (U1082).
        if progress == nil && !syncRunning { made.lastSync = lastSync?.action(now: now) }
        return made
    }

    static func summary(
        _ state: StatusState,
        phones: PhoneFacts,
        syncRunning: Bool,
        backupRunning: Bool = false,
        pending: [MenuAction],
        progress: SyncProgress?,
        now: Date
    ) -> MenuSummary {
        guard let reading = state.current else {
            let failed = state.failure != nil
            return MenuSummary(
                verdict: failed ? "Status could not be read" : "Reading status",
                tone: failed ? .problem : .reading,
                count: 0,
                needsYou: failed ? [MenuAction("Show the problem...", .window(.needsYou))] : [],
                library: backupRunning ? "Library: a backup is running" : "Library: not read yet",
                sync: syncRunning ? SyncWords.title(progress ?? SyncProgress())
                    : backupRunning ? syncBackingUp : "Sync: waiting for status",
                syncEnabled: false,
                phones: phonesLine(phones, now: now),
                phoneAddress: phones.service.value?.address,
                swipe: nil,
                night: nil,
                older: [])
        }
        return of(reading.glance, phones: phones, syncRunning: syncRunning, backupRunning: backupRunning,
                  pending: pending, availability: SyncAvailability.of(state), progress: progress, now: now)
    }

    static func of(
        _ glance: Glance,
        phones: PhoneFacts,
        syncRunning: Bool,
        backupRunning: Bool = false,
        pending: [MenuAction],
        availability: SyncAvailability,
        progress: SyncProgress? = nil,
        now: Date
    ) -> MenuSummary {
        // The window's list is the count (U1081), so the two cannot disagree.
        let problems = Problems.of(glance).count

        let swipes = swipesWaitingOnAPerson(glance, now: now)
        let (recent, older) = gates(glance.gates, at: now)
        // From the ages themselves, as Sync reads them: the glance ranks a gate
        // or a running job above backup-due, and an old gate must not hide it.
        let backupDue = isBackupDue(glance.backup)

        var counts: [String] = []
        if problems > 0 { counts.append(count(problems, "problem")) }
        if let swipes { counts.append(count(swipes.count, "swipe")) }
        if !recent.isEmpty { counts.append(count(recent.count, "approval")) }
        if backupDue { counts.append("a backup") }
        counts += pending.map { $0 == stoppedSync ? "a stopped sync" : backupCheckCount }

        var actions = pending
        if problems > 0 {
            actions.append(MenuAction(
                problems == 1 ? "Show the problem..." : "Show \(problems) problems...", .window(.needsYou)))
        }
        if let swipes { actions.append(MenuAction(swipes.title, swipes.target)) }
        actions += recent
        if backupDue { actions.append(MenuAction(backupTitle(glance.backup), .window(.library))) }
        actions = Array(distinct(actions.map { MenuAction(clip($0.title), $0.target) })
            .prefix(needsYouLimit))

        let waiting = problems + (swipes?.count ?? 0) + recent.count + (backupDue ? 1 : 0) + pending.count
        let verdict: String
        let tone: Tone
        if !counts.isEmpty {
            verdict = clip("Needs you: " + counts.joined(separator: ", "))
            tone = problems > 0 ? .problem : .needsYou
        } else if syncRunning {
            verdict = SyncWords.working(progress ?? SyncProgress())
            tone = .working
        } else if backupRunning || isJobRunning(glance.jobsRunning) {
            // The app's own backup too, before its job shows in the glance (U1081).
            verdict = backupRunning || isBackupRunning(glance.jobsRunning)
                ? "Working: a backup is running" : "Working: a job is running"
            tone = .working
        } else {
            verdict = "All good"
            tone = .good
        }

        let (syncText, enabled) = syncLine(
            glance, availability: availability, running: syncRunning ? progress ?? SyncProgress() : nil,
            backingUp: backupRunning)
        return MenuSummary(
            verdict: verdict,
            tone: tone,
            count: waiting,
            needsYou: actions,
            library: clip(libraryLine(glance, backingUp: backupRunning)),
            sync: clip(syncText),
            syncEnabled: enabled,
            phones: clip(phonesLine(phones, now: now)),
            phoneAddress: phones.service.value?.address,
            swipe: swipes.map { MenuAction(clip($0.title), $0.target) },
            night: nightAction(glance.night),
            older: older)
    }

    // MARK: needs you

    /// The swipe action's count, title and target.
    typealias SwipeWaiting = (count: Int, title: String, target: MenuTarget)

    /// A phone's answers that wait on a person, and the action for them; nil
    /// when none wait or the next sync applies them.
    ///
    /// `needs_person` is the last run's recorded reason, not a probe (U1078),
    /// so the review is offered only while the glance itself reads rekordbox
    /// closed and both backups under five days; otherwise the blocker is
    /// named and the action only shows the Phones and swipes section. A
    /// review already waiting at its gate, inside the acknowledgment it
    /// minted, is opened, never a second run.
    static func swipesWaitingOnAPerson(_ glance: Glance, now: Date) -> SwipeWaiting? {
        guard case .value(let facts) = glance.swipe else { return nil }
        let total = facts.waiting.values.reduce(0, +)
        guard total > 0 else { return nil }
        let some = count(total, "swipe")
        let quit: SwipeWaiting = (total, "Quit rekordbox to apply \(some)...", MenuTarget.window(.phones))
        // Held by the backup alone, the action opens Library, where the button is (U1081).
        let backUp: SwipeWaiting = (total, "Back up to apply \(some)...", MenuTarget.window(.library))
        let why: SwipeWaiting = (total, "See why \(some) wait...", MenuTarget.window(.phones))
        // U1080: what holds them now, read live, over the last run's one reason;
        // once none holds, a wait the list reads has lifted and goes to review.
        var reason = facts.reason
        if let blockers = facts.blockers {
            if !blockers.isEmpty {
                let alone = blockers == [SwipeBlocker(code: "backup_stale", known: true)]
                return (total, blockedTitle(blockers, some), .window(alone ? .library : .phones))
            }
            if reason == .rekordboxOpen || reason == .backupStale { reason = .needsPerson }
        }
        switch reason {
        case .none:
            return nil
        case .needsPerson:
            switch glance.rekordbox {
            case .value(.closed): break
            case .value(.open): return quit
            default: return why
            }
            guard isBackupFresh(glance.backup) else { return backUp }
            if let waiting = waitingReview(glance.gates, now: now) { return (total, "Review \(some)...", .gate(runId: waiting)) }
            return (total, "Review \(some)...", .swipeReview)
        case .rekordboxOpen:
            return quit
        case .backupStale:
            return backUp
        case .unrecognised:
            return why
        }
    }

    /// One title naming every blocker, what a person does for each (U1080);
    /// a code this app does not know asks to see why.
    /// Backup ages are read off the volume, so an unread age beside a volume
    /// known away is left to the window's line, keeping the title short.
    static func blockedTitle(_ blockers: [SwipeBlocker], _ some: String) -> String {
        let away = blockers.contains(SwipeBlocker(code: "volume_away", known: true))
        var steps: [String] = []
        for one in blockers {
            switch (one.code, one.known) {
            case ("rekordbox_open", true): steps.append("quit rekordbox")
            case ("rekordbox_open", false): steps.append("check rekordbox")
            case ("backup_stale", true): steps.append("back up")
            case ("backup_stale", false): if !away { steps.append("check backups") }
            case ("volume_away", true): steps.append("connect the volume")
            case ("volume_away", false): steps.append("check the volume")
            default: return "See why \(some) wait..."
            }
        }
        let said = andList(steps)
        return String(said.prefix(1)).uppercased() + String(said.dropFirst()) + " to apply \(some)..."
    }

    /// `a`, `a and b`, `a, b and c`.
    static func andList(_ parts: [String]) -> String {
        guard parts.count > 1 else { return parts.first ?? "" }
        return parts.dropLast().joined(separator: ", ") + " and " + parts[parts.count - 1]
    }

    /// Both backups known and under five days, the rule the engine's ages
    /// rule mints by; anything else is a backup the apply would refuse.
    static func isBackupFresh(_ backup: Readable<BackupAges>) -> Bool {
        guard case .value(let ages) = backup else { return false }
        return [ages.files, ages.database].allSatisfy { portion in
            guard portion.state == .known, let age = portion.ageSeconds else { return false }
            return age >= 0 && age < backupDueSeconds
        }
    }

    /// The newest swipe apply run waiting at its gate for less than the
    /// backup acknowledgment's validity, so a review already brought there is
    /// opened again rather than run twice; one older would only refuse its
    /// Apply, so a fresh review is run instead.
    static func waitingReview(_ gates: Readable<[GateItem]>, now: Date) -> String? {
        guard case .value(let items) = gates else { return nil }
        let found = items.compactMap { item -> (run: String, age: Int)? in
            guard case .gate(let one) = item, one.gate == GateScreen.swipeApplyGate, !one.old,
                  let age = seconds(since: one.since, at: now), age < reviewReopenSeconds
            else { return nil }
            return (one.runId, age)
        }
        return found.min { $0.age < $1.age }?.run
    }

    /// The backup acknowledgment's validity, `session_ack.DEFAULT_ACK_VALIDITY`.
    public static let reviewReopenSeconds = 12 * 3_600

    /// The waiting gates as actions, newest first, and those idle past the
    /// retire age as older gates, oldest first.
    static func gates(_ gates: Readable<[GateItem]>, at now: Date) -> ([MenuAction], [OlderGate]) {
        guard case .value(let items) = gates else { return ([], []) }
        let found = items.compactMap { item -> WaitingGate? in
            if case .gate(let one) = item { return one }
            return nil
        }
        let ages = Dictionary(found.map { ($0.runId, seconds(since: $0.since, at: now)) },
                              uniquingKeysWith: { first, _ in first })
        let byAge = { (gate: WaitingGate) -> Int in ages[gate.runId].flatMap { $0 } ?? 0 }
        let recent = found.filter { !$0.old }.sorted { byAge($0) < byAge($1) }
        let old = found.filter(\.old).sorted { byAge($0) > byAge($1) }
        let actions = recent.map { gate -> MenuAction in
            let age = ages[gate.runId].flatMap { $0 }.map { "started \(ago($0))" } ?? "waiting"
            return MenuAction("\(gateName(gate)) (\(age))...", .gate(runId: gate.runId))
        }
        let titled = told(actions, recent)
        let older = old.map { gate -> OlderGate in
            let age = ages[gate.runId].flatMap { $0 }.map(span) ?? "an unknown time"
            return OlderGate(
                runId: gate.runId, gate: gate.gate,
                title: clip("\(gateName(gate)), \(age)"), name: gateName(gate), age: age,
                writesDatabase: gate.writesDatabase,
                dismissable: gate.options.contains(dismissOption))
        }
        return (titled, distinctOlder(older))
    }

    /// The answer Dismiss sends.
    public static let dismissOption = "abort"

    /// A gate's plain name: the engine's, else a word that names no verb.
    static func gateName(_ gate: WaitingGate) -> String {
        guard let title = gate.title, !title.isEmpty else { return "Approval" }
        return title
    }

    /// Gate actions whose titles would be alike, told apart by what they
    /// would write.
    static func told(_ actions: [MenuAction], _ gates: [WaitingGate]) -> [MenuAction] {
        let titles = actions.map(\.title)
        return zip(actions, gates).map { action, gate in
            guard titles.filter({ $0 == action.title }).count > 1 else { return action }
            let what = gate.writesDatabase ? ", writes library" : ", no writes"
            let title = action.title.replacingOccurrences(of: ")...", with: "\(what))...")
            return MenuAction(title, action.target)
        }
    }

    /// Titles made unique: any still alike are numbered, so two items never read the same.
    static func distinct(_ actions: [MenuAction]) -> [MenuAction] {
        let unique = numbered(actions.map(\.title))
        return zip(actions, unique).map { MenuAction($1, $0.target) }
    }

    static func distinctOlder(_ older: [OlderGate]) -> [OlderGate] {
        let unique = numbered(older.map(\.title))
        return zip(older, unique).map { gate, title in
            OlderGate(runId: gate.runId, gate: gate.gate, title: title, name: gate.name,
                      age: gate.age, writesDatabase: gate.writesDatabase, dismissable: gate.dismissable)
        }
    }

    static func numbered(_ titles: [String]) -> [String] {
        var seen: [String: Int] = [:]
        return titles.map { title in
            let times = titles.filter { $0 == title }.count
            guard times > 1 else { return title }
            seen[title, default: 0] += 1
            let mark = " \(seen[title]!) of \(times)"
            let opener = title.hasSuffix("...")
            let body = opener ? String(title.dropLast(3)) : title
            let room = titleLimit - mark.count - (opener ? 3 : 0)
            return clip(body, limit: room) + mark + (opener ? "..." : "")
        }
    }

    /// A job running, read from the jobs, since the glance ranks a gate above
    /// one and an old gate must not hide it.
    static func isJobRunning(_ jobs: Readable<[RunningJob]>) -> Bool {
        if case .value(let found) = jobs { return !found.isEmpty }
        return false
    }

    /// A running job the glance names as a backup, as the Sync line reads it.
    static func isBackupRunning(_ jobs: Readable<[RunningJob]>) -> Bool {
        if case .value(let found) = jobs { return found.contains { $0.verb.hasPrefix("backup") } }
        return false
    }

    /// A backup five days old or more, or of an age not known, never one
    /// recorded ahead of now, which is a problem of its own.
    static func isBackupDue(_ backup: Readable<BackupAges>) -> Bool {
        guard case .value(let ages) = backup else { return false }
        return [ages.files, ages.database].contains { portion in
            switch portion.state {
            case .recordedInTheFuture: return false
            case .known: return (portion.ageSeconds ?? backupDueSeconds) >= backupDueSeconds
            default: return true
            }
        }
    }

    /// The due backup's action, which opens Library at Back up now; it
    /// opens, it never starts one (U1081).
    static func backupTitle(_ backup: Readable<BackupAges>) -> String {
        guard case .value(let ages) = backup, let oldest = oldestAge(ages) else {
            return "Back up now..."
        }
        return "Back up now (the last is \(MenuSummary.span(oldest)) old)..."
    }

    /// With more than the backup holding a phone's answers, the Phones and
    /// swipes section offers the backup too, opening Library (U1081).
    public static func phonesBackup(_ state: StatusState) -> MenuAction? {
        guard case .value(let facts)? = state.current?.glance.swipe, let blockers = facts.blockers,
              facts.waiting.values.reduce(0, +) > 0, blockers.count > 1,
              blockers.contains(SwipeBlocker(code: "backup_stale", known: true))
        else { return nil }
        return MenuAction("Back up now...", .window(.library))
    }

    // MARK: status lines

    static func oldestAge(_ ages: BackupAges) -> Int? {
        let known = [ages.files, ages.database].compactMap { $0.state == .known ? $0.ageSeconds : nil }
        return known.count == 2 ? known.max() : nil
    }

    static func libraryLine(_ glance: Glance, backingUp: Bool = false) -> String {
        var backups: String
        switch glance.backup {
        case .unreadable:
            backups = "backups could not be read"
        case .value(let ages):
            if [ages.files, ages.database].contains(where: { $0.state == .neverRecorded }) {
                backups = "no backup recorded"
            } else if let oldest = oldestAge(ages) {
                backups = "backups \(StatusMenu.days(oldest)) old"
            } else {
                backups = "backup age unknown"
            }
        }
        // A backup running, the app's own or one the glance's jobs name, so it
        // is said after an app restart too (U1081).
        if backingUp || isBackupRunning(glance.jobsRunning) { backups = "a backup is running" }
        let rekordbox: String
        switch glance.rekordbox {
        case .value(.closed): rekordbox = "rekordbox closed"
        case .value(.open): rekordbox = "rekordbox open"
        case .value(.unknown), .value(.unrecognised), .unreadable: rekordbox = "rekordbox unknown"
        }
        return "Library: \(backups), \(rekordbox)"
    }

    /// The Sync item: its words and whether it starts a pass. Its reason is
    /// said in words; the window keeps the ids.
    static func syncLine(
        _ glance: Glance, availability: SyncAvailability, running: SyncProgress?, backingUp: Bool = false
    ) -> (String, Bool) {
        if let running { return (SyncWords.title(running), false) }
        if backingUp { return (syncBackingUp, false) }
        guard case .unavailable = availability else { return ("Sync now", true) }
        // The order SyncAvailability.of checks in, so the words say its reason.
        switch glance.jobsRunning {
        case .unreadable: return ("Sync: waiting, the jobs could not be read", false)
        case .value(let jobs) where !jobs.isEmpty:
            let backup = jobs.contains { $0.verb.hasPrefix("backup") }
            return (backup ? syncBackingUp : "Sync: waiting for a job to finish", false)
        case .value: break
        }
        switch glance.gates {
        case .unreadable: return ("Sync: waiting, the approvals could not be read", false)
        case .value(let items) where !items.isEmpty: return (syncHold(items).title, false)
        case .value: break
        }
        switch glance.rekordbox {
        case .value(.open): return ("Sync: waiting for rekordbox to quit", false)
        case .value(.closed): break
        default: return ("Sync: waiting to know rekordbox is closed", false)
        }
        switch glance.backup {
        case .unreadable: return ("Sync: waiting, the backups could not be read", false)
        case .value: return ("Sync: waiting for a backup", false)
        }
    }

    /// The Sync item while a backup holds it (U1081).
    static let syncBackingUp = "Sync: a backup is running"

    /// What holds Sync among the waiting gates, as the Sync item and the
    /// window's reason line say it (U1081): the one approval by name, the
    /// recent ones by count, or the older ones the Older submenu counts.
    static func syncHold(_ items: [GateItem]) -> (title: String, reason: String) {
        let found = items.compactMap { item -> WaitingGate? in
            if case .gate(let one) = item { return one }
            return nil
        }
        let recent = found.filter { !$0.old }
        if recent.count == 1 {
            let name = gateName(recent[0])
            return ("Sync: waiting for \(name)", "Sync waits: \(name) is waiting; opening or dismissing it frees Sync")
        }
        if recent.count > 1 {
            return ("Sync: waiting for \(recent.count) approvals",
                    "Sync waits: \(recent.count) approvals are waiting; opening or dismissing them frees Sync")
        }
        if !found.isEmpty {
            let older = count(found.count, "older approval")
            let (hold, them) = found.count == 1 ? ("holds", "it") : ("hold", "them")
            return ("Sync: held by \(older)",
                    "Sync waits: \(older) under Older approvals \(hold) it; opening or dismissing \(them) frees Sync")
        }
        return ("Sync: waiting, a run could not be read", "Sync waits: a waiting run could not be read")
    }

    static func phonesLine(_ facts: PhoneFacts, now: Date) -> String {
        // A phone away over a day says so first while the service answers (U1079);
        // a service down is the line's own, plainer cause.
        if case .value(let reading) = facts.service, reading.state == .answering, reading.problems.isEmpty,
           let away = PhoneReach.short(facts, now: now) { return away }
        let service: String
        switch facts.service {
        case .notYet: service = "service not read yet"
        case .problem: service = "service could not be read"
        case .value(let reading):
            switch reading.state {
            case .answering: service = reading.problems.isEmpty ? "service on" : "service on, needs a reinstall"
            case .stopped: service = "service stopped"
            case .notInstalled: service = "service not installed"
            }
        }
        switch facts.phones {
        case .value(let phones): return "Phones: \(service), \(phones.count) paired"
        case .problem: return "Phones: \(service), phones could not be read"
        case .notYet: return "Phones: \(service)"
        }
    }

    /// A night pass that stopped or was refused, in words, opening the window.
    static func nightAction(_ night: Readable<NightPass>?) -> MenuAction? {
        guard case .value(let pass)? = night,
              pass.outcome == "stopped" || pass.outcome == "refused" else { return nil }
        let verb = pass.outcome == "stopped" ? "stopped" : "was refused"
        let cause = plainNight(pass.line).map { ": \($0)" } ?? ""
        return MenuAction(clip("Night pass \(verb)\(cause)"), .window(.sync))
    }

    /// The cause in the night record's line, `night of <date>, run at <HH:MM>: stopped,
    /// <reason>: <message>; <spend>; <next>`: its first clause's last part,
    /// flags, ids and instants left out, lower cased at its start so it reads
    /// after a colon.
    static func plainNight(_ line: String) -> String? {
        let clause = line.split(separator: ";", maxSplits: 1).first.map(String.init) ?? line
        let message = clause.components(separatedBy: ": ").last ?? clause
        // A cause is shown only when every word of it is plain: one that names a
        // verb, an id, a flag or a value as code is left to the window.
        let words = message.split(separator: " ").map(String.init)
        let plain = !words.isEmpty && !words.contains(where: looksInternal)
            && !message.contains("crate ") && message.rangeOfCharacter(from: CharacterSet(charactersIn: "()'\"`[]{}=")) == nil
            && !["so", "and", "but", "or", "because"].contains(words[0].lowercased())
        guard plain else { return nil }
        var said = message
        while let last = said.last, ",;:(".contains(last) { said.removeLast() }
        guard let first = said.first else { return nil }
        return first.lowercased() + said.dropFirst()
    }

    // MARK: words

    /// Whether a word is an id, a flag, a path or an instant, which the menu never shows.
    public static func looksInternal(_ word: String) -> Bool {
        let bare = word.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:()\"'`"))
        if bare.hasPrefix("-") && bare.count > 1 { return true }
        if bare.contains("/") || bare.contains("_") { return true }
        if bare.range(of: #"^\d{4}-\d{2}-\d{2}"#, options: .regularExpression) != nil { return true }
        if bare.range(of: #"^[a-z]+\.[a-z][a-z.-]*$"#, options: .regularExpression) != nil { return true }
        // A run, job or phone id: letters and digits run together past a word's length.
        if bare.range(of: #"^[A-Za-z]*-?[0-9a-f]{6,}"#, options: .regularExpression) != nil,
           bare.rangeOfCharacter(from: .decimalDigits) != nil {
            return true
        }
        return false
    }

    /// `text` within the title limit, cut at a word with an ellipsis; an
    /// opener keeps its closing `...`.
    public static func clip(_ text: String, limit: Int = titleLimit) -> String {
        guard text.count > limit else { return text }
        let opener = text.hasSuffix("...")
        let body = opener ? String(text.dropLast(3)) : text
        let room = limit - (opener ? 3 : 0) - 1
        var cut = String(body.prefix(room))
        if let space = cut.lastIndex(of: " ") { cut = String(cut[..<space]) }
        while let last = cut.last, ",;:(".contains(last) { cut.removeLast() }
        return cut + "\u{2026}" + (opener ? "..." : "")
    }

    static func count(_ number: Int, _ unit: String) -> String {
        number == 1 ? "1 \(unit)" : "\(number) \(unit)s"
    }

    /// Seconds from an ISO instant to `now`, nil when it cannot be read.
    public static func seconds(since: String, at now: Date) -> Int? {
        // Any fraction of a second dropped first, since crate writes six digits.
        let whole = since.replacingOccurrences(of: #"\.\d+"#, with: "", options: .regularExpression)
        guard let start = ISO8601DateFormatter().date(from: whole) else { return nil }
        return max(0, Int(now.timeIntervalSince(start)))
    }

    /// A relative time, "2 h ago" or "just now".
    public static func ago(_ seconds: Int) -> String {
        seconds < 60 ? "just now" : "\(span(seconds)) ago"
    }

    /// A span of time in the menu's short form: "5 min", "2 h", "1 day", "31 days".
    public static func span(_ seconds: Int) -> String {
        if seconds < 60 { return "under a minute" }
        if seconds < 3_600 { return "\(seconds / 60) min" }
        if seconds < 86_400 { return "\(seconds / 3_600) h" }
        return count(seconds / 86_400, "day")
    }
}

/// The Cratekit window's sections, in order.
public enum DetailSection: String, CaseIterable, Equatable, Sendable {
    case needsYou = "Needs you"
    case library = "Library"
    case sync = "Sync and night pass"
    case phones = "Phones and swipes"
    case jobs = "Jobs"
    case older = "Older approvals"
}

/// Where the Cratekit window scrolls (U1078): a section and a ticket bumped
/// on every ask, so asking again for the section already chosen still
/// scrolls, since the window follows this value, never the section alone.
public struct DetailScroll: Equatable, Sendable {
    public private(set) var section: DetailSection = .needsYou
    public private(set) var ticket = 0

    public init() {}

    public mutating func go(_ to: DetailSection) {
        section = to
        ticket &+= 1
    }
}

extension MenuAction {
    /// Whether this action does something from inside `section` of the
    /// window (U1078): one that would only show that same section is said
    /// as text there, never offered as a button that moves nothing.
    public func acts(in section: DetailSection) -> Bool {
        target != .window(section)
    }
}

/// One section of the window and its lines.
public struct DetailBlock: Equatable, Sendable, Identifiable {
    public let section: DetailSection
    public let lines: [MenuLine]
    public var id: DetailSection { section }

    public init(_ section: DetailSection, _ lines: [MenuLine]) {
        self.section = section
        self.lines = lines
    }
}

/// The window's detail: every line the old menu showed, under its section,
/// each id, code and instant as a `.detail` line the window folds under
/// Details (U1083), so nothing the menu leaves out is lost.
public enum DetailSections {
    /// `phones` names each phone by its label, nil when the list is not read.
    public static func of(_ state: StatusState, phones: [PairedPhone]? = nil, timeZone: TimeZone = .current) -> [DetailBlock] {
        guard let reading = state.current else {
            // A failed call leads with why status could not be read and its step (U1081).
            let lines = StatusMenu.lines(for: state, phones: phones, timeZone: timeZone)
            let problems = Problems.of(state)
            return [
                DetailBlock(.needsYou, problems.isEmpty ? lines : Problems.lines(problems) + Array(lines.dropFirst())),
                // The phones come from their own verbs, so their actions stay reachable (U1245).
                DetailBlock(.phones, []),
            ]
        }
        let glance = reading.glance
        var recent: [GateItem] = []
        var older: [GateItem] = []
        if case .value(let items) = glance.gates {
            for item in items {
                if case .gate(let one) = item, one.old { older.append(item) } else { recent.append(item) }
            }
        }
        var needs = [StatusMenu.attentionLine(glance.attention)] + Problems.lines(Problems.of(glance))
        if case .unreadable = glance.gates {
            needs += StatusMenu.gateLines(glance.gates, at: reading.at)
        } else if recent.isEmpty {
            needs.append(MenuLine(.item, PlainWords.noneWaiting))
        } else {
            needs += [MenuLine(.heading, PlainWords.waitingHeading)]
                + recent.flatMap { StatusMenu.gateLine($0, at: reading.at) }
        }
        needs += StatusMenu.otherLines(glance.otherUnreadable)
        needs.append(MenuLine(.detail, "Read at \(StatusMenu.stamp(reading.at, timeZone))"))
        return [
            DetailBlock(.needsYou, needs),
            DetailBlock(.library, StatusMenu.backupLines(glance.backup) + [StatusMenu.rekordboxLine(glance.rekordbox)]),
            DetailBlock(.sync, syncReason(state) + StatusMenu.nightLines(glance.night)),
            DetailBlock(.phones, StatusMenu.swipeLines(glance.swipe, phones: phones, at: reading.at)),
            DetailBlock(.jobs, StatusMenu.jobLines(glance.jobsRunning)),
            DetailBlock(.older, older.isEmpty
                ? [MenuLine(.item, PlainWords.noOlder)]
                : older.flatMap { StatusMenu.gateLine($0, at: reading.at) }),
        ]
    }

    /// Whether Sync may start, in words; the pass it continues under Details.
    static func syncReason(_ state: StatusState) -> [MenuLine] {
        switch SyncAvailability.of(state) {
        case .available(let passRun):
            guard let passRun else { return [MenuLine(.item, "Sync may start")] }
            return [MenuLine(.item, "Sync may start, continuing the last pass"), MenuLine(.detail, "pass \(passRun)")]
        case .unavailable(let reason):
            return [MenuLine(.item, reason)]
        }
    }
}
