import CrateEngine
import SwiftUI

/// Back up now (U1081): one backup at a time, run as a person types it, in a
/// process group of its own, then status read again so the ages show.
@MainActor
final class BackupModel: ObservableObject {
    @Published private(set) var phase = BackupPhase.idle
    private var controller: BackupController!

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

    /// What the last backup came to, for the Library section; one found
    /// already under way is said only while the glance still shows it.
    func lines(_ status: StatusModel) -> [MenuLine] {
        guard case .ended(let ending) = phase else { return [] }
        if ending == .underWay && !BackupAvailability.isRunning(status.state, backingUp: false) { return [] }
        return ending.lines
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
