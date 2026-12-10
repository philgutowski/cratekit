import AppKit
import CrateEngine
import SwiftUI

/// The night pass's schedule (U1074): read when the menu opens, changed from
/// the window by `crate schedule install --at` and `remove`, never by the app.
@MainActor
final class ScheduleModel: ObservableObject {
    @Published private(set) var state = ScheduleState()
    @Published private(set) var busy = false

    private let controller = ScheduleController.live()
    private var menuOpens: NSObjectProtocol?

    init() {
        menuOpens = NotificationCenter.default.addObserver(
            forName: NSMenu.didBeginTrackingNotification, object: nil, queue: .main
        ) { [weak self] _ in
            Task { @MainActor in await self?.refresh() }
        }
        Task { await refresh() }
    }

    func refresh() async {
        guard !busy else { return }
        state = await controller.refresh()
    }

    private func act(_ work: @escaping () async -> ScheduleState) {
        guard !busy else { return }
        busy = true
        Task {
            state = await work()
            busy = false
        }
    }

    func save(_ typed: String) { act { [controller] in await controller.save(typed) } }
    func off() { act { [controller] in await controller.off() } }
    func on() { act { [controller] in await controller.on() } }
}

/// The section's controls: a slot or a typed time and Save, then Off or On.
struct ScheduleControls: View {
    @ObservedObject var model: ScheduleModel
    @State private var slot = ScheduleVerbs.defaultTime
    @State private var typed = ""

    var body: some View {
        HStack {
            Picker("Run at", selection: $slot) {
                ForEach(ScheduleVerbs.slots, id: \.self) { Text($0).tag($0) }
            }
            .frame(maxWidth: 160)
            TextField("or HH:MM", text: $typed)
                .frame(maxWidth: 90)
            Button("Save") { model.save(typed.isEmpty ? slot : typed) }
            if model.state.reading.value?.installed == true {
                Button("Off") { model.off() }
            } else {
                Button("On") { model.on() }
            }
        }
        .disabled(model.busy)
    }
}

/// When the app backs the files up each day (U1102), kept in the app's own
/// settings; the app starts it from that time once rekordbox, a job and a
/// sync leave the library free.
struct BackupScheduleControls: View {
    @AppStorage(BackupSchedule.key) private var filesAt = BackupSchedule.defaultTime

    var body: some View {
        let slots = BackupSchedule.slots.contains(filesAt) ? BackupSchedule.slots : [filesAt] + BackupSchedule.slots
        Picker("Back up the files at", selection: $filesAt) {
            ForEach(slots, id: \.self) { Text($0).tag($0) }
        }
        .frame(maxWidth: 260)
    }
}
