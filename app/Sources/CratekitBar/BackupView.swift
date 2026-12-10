import CrateEngine
import SwiftUI

/// Back up now (U1081): one backup at a time, run as a person types it, in a
/// process group of its own, then status read again so the ages show. And
/// the backups the app starts on its own (U1102): the database when
/// rekordbox quits and the files on their schedule, as `BackupWatch` says.
@MainActor
final class BackupModel: ObservableObject {
    @Published private(set) var phase = BackupPhase.idle
    /// What an owed backup waits for, in the menu's words, nil when none waits.
    @Published private(set) var waiting: String?
    private var controller: BackupController!
    private var watch = BackupWatch()

    init() {
        controller = BackupController.live { [weak self] phase in
            Task { @MainActor in self?.phase = phase }
        }
    }

    /// Whether the app's own backup is running.
    var running: Bool { phase.isRunning }

    /// Whether a backup is running, the app's own or one the glance names.
    func underWay(_ status: StatusModel) -> Bool {
        BackupAvailability.isRunning(status.state, backingUp: running)
    }

    func availability(_ status: StatusModel, sync: SyncModel, stuck: SwipeStuckModel) -> BackupAvailability {
        BackupAvailability.of(status.state, holds: BackupHolds(
            backingUp: running, syncRunning: sync.phase.isRunning,
            applying: stuck.applying, reviewing: stuck.reviewing))
    }

    /// Run a backup when `availability` allows one; a click while held or
    /// while one runs starts nothing.
    func start(_ availability: BackupAvailability, status: StatusModel) {
        guard let run = controller.start(availability) else { return }
        Task {
            _ = await run.value
            await status.refresh()
        }
    }

    /// Act on a reading that succeeded: start what the watch says is owed and
    /// free, or keep what it waits for. `applyDue` is whether this reading
    /// started the swipe apply, which goes first.
    func read(_ glance: Glance, applyDue: Bool, status: StatusModel, sync: SyncModel, stuck: SwipeStuckModel) {
        let holds = BackupHolds(
            backingUp: running, syncRunning: sync.phase.isRunning,
            applying: stuck.applying, reviewing: stuck.reviewing)
        switch watch.read(glance, holds: holds, applyDue: applyDue, now: Date(), filesAt: BackupSchedule.time()) {
        case .none:
            waiting = nil
        case .waiting(let portions, let why):
            waiting = "A backup of \(BackupPortionName.said(portions)) is owed: \(why)"
        case .start(let portions):
            waiting = nil
            guard let run = controller.start(.available, portions: portions) else { return }
            Task {
                _ = await run.value
                await status.refresh()
            }
        }
    }

    /// What the last backup came to, for the Library section, after a backup
    /// running and what an owed one waits for; one found already under way is
    /// said only while the glance still shows it.
    func lines(_ status: StatusModel) -> [MenuLine] {
        var made: [MenuLine] = []
        if running { made.append(MenuLine(.item, "Backing up \(BackupPortionName.said(controller.portions))")) }
        if let waiting { made.append(MenuLine(.item, waiting)) }
        guard case .ended(let ending) = phase else { return made }
        if ending == .underWay && !BackupAvailability.isRunning(status.state, backingUp: false) { return made }
        return made + ending.lines
    }
}

/// The Library section's button and the sentence saying what it does.
struct BackupControls: View {
    @ObservedObject var backup: BackupModel
    @ObservedObject var status: StatusModel
    @ObservedObject var sync: SyncModel
    @ObservedObject var stuck: SwipeStuckModel

    var body: some View {
        let availability = backup.availability(status, sync: sync, stuck: stuck)
        VStack(alignment: .leading, spacing: 4) {
            Button(availability.title) { backup.start(availability, status: status) }
                .disabled(availability != .available)
            Text(BackupCall.explanation)
                .font(.callout)
                .foregroundStyle(.secondary)
                .fixedSize(horizontal: false, vertical: true)
        }
    }
}
