import CrateEngine
import SwiftUI

/// Back up now (U1081): one backup at a time, run as a person types it, in a
/// process group of its own, then status read again so the ages show. And
/// the backups the app starts on its own (U1102): the database when
/// rekordbox quits or changed since its last one, the files on their schedule,
/// and one that failed again (U1243), as `BackupWatch` says.
@MainActor
final class BackupModel: ObservableObject {
    @Published private(set) var phase = BackupPhase.idle
    /// What is owed, why its last try failed and when the next is (U1243).
    @Published private(set) var owed: [MenuLine] = []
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
        guard let run = controller.begin(availability) else { return }
        watch.started(BackupPortionName.allCases, at: Date())
        owed = watch.lines(after: .none)
        follow(run, status: status)
    }

    /// Tell the watch how each portion of `run` ended, then read status again.
    private func follow(_ run: Task<BackupEndings, Never>, status: StatusModel) {
        Task {
            let endings = await run.value
            watch.ended(endings.byPortion, now: Date())
            owed = watch.lines(after: .none)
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
        let step = watch.read(glance, holds: holds, applyDue: applyDue, now: Date(), filesAt: BackupSchedule.time())
        if case .start(let portions) = step {
            if let run = controller.begin(.available, portions: portions) {
                follow(run, status: status)
            } else {
                watch.abandoned()
            }
        }
        owed = watch.lines(after: step)
    }

    /// What the last backup came to, for the Library section, after a backup
    /// running and what is owed, which says why a failed one failed; one found
    /// already under way is said only while the glance still shows it.
    func lines(_ status: StatusModel) -> [MenuLine] {
        var made: [MenuLine] = []
        if running { made.append(MenuLine(.item, "Backing up \(BackupPortionName.said(controller.portions))")) }
        made += owed
        guard case .ended(let ending) = phase else { return made }
        switch ending {
        case .backedUp:
            return made + ending.lines
        case .underWay:
            return BackupAvailability.isRunning(status.state, backingUp: false) ? made + ending.lines : made
        case .refused, .failed:
            // Said with what is owed until a backup settles it.
            return made
        }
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
