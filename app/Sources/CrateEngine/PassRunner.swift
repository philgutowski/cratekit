import Foundation

#if canImport(Darwin)
    import Darwin
#else
    import Glibc
#endif

extension CrateRunner {
    /// Run `call` as a pass: standard error handed to `onLine` a line at a
    /// time as it arrives, standard output read whole as the envelope.
    ///
    /// The pass starts in a process group of its own (U967), so nothing the
    /// app's group is sent, and the app quitting, ends it mid step; a pass
    /// outlives the app and the next start reads it off the glance. There is
    /// no timeout and nothing here stops it: a pass runs as long as its
    /// downloads do, and crate is the authority on ending it.
    public func runPass(
        _ call: VerbCall,
        onStart: @escaping @Sendable (pid_t) -> Void = { _ in },
        onLine: @escaping @Sendable (String) -> Void
    ) -> VerbResult {
        guard case .ready(let crate) = setup else { return .setup(setup) }

        var outPipe: [Int32] = [-1, -1]
        var errPipe: [Int32] = [-1, -1]
        guard pipe(&outPipe) == 0 else { return .launchFailed(Self.errorText("pipe", errno)) }
        guard pipe(&errPipe) == 0 else {
            close(outPipe[0])
            close(outPipe[1])
            return .launchFailed(Self.errorText("pipe", errno))
        }

        let arguments = [crate.path] + Self.arguments(for: call)
        let environment = CrateEnvironment.minimal(for: crate, from: self.environment)
            .map { "\($0.key)=\($0.value)" }
        let pid: pid_t
        do {
            pid = try Self.spawn(
                crate.path, arguments: arguments, environment: environment,
                stdout: outPipe[1], stderr: errPipe[1])
        } catch {
            for fd in outPipe + errPipe { close(fd) }
            return .launchFailed(String(describing: error))
        }
        // The child holds its own copies; the pipes end when it does.
        close(outPipe[1])
        close(errPipe[1])
        onStart(pid)

        let drained = DispatchGroup()
        let out = WholeRead(outPipe[0], group: drained)
        let err = LineRead(errPipe[0], group: drained, onLine: onLine)

        var status: Int32 = 0
        while waitpid(pid, &status, 0) == -1 && errno == EINTR {}
        _ = drained.wait(timeout: .now() + Self.drainGrace)
        out.stop()
        err.stop()

        let errText = err.text
        // The wait status read by hand: the low seven bits a signal, else the
        // exit status in the next byte.
        let signal = status & 0x7f
        if signal != 0 {
            return .signalled(signal, stderr: errText)
        }
        return Self.read(out.data, status: (status >> 8) & 0xff, stderr: errText)
    }

    static func errorText(_ what: String, _ code: Int32) -> String {
        "\(what) failed: \(String(cString: strerror(code)))"
    }

    /// Spawn `path` with `arguments` in a new process group, standard input
    /// from /dev/null and every other descriptor but the two pipes closed.
    static func spawn(
        _ path: String, arguments: [String], environment: [String],
        stdout: Int32, stderr: Int32
    ) throws -> pid_t {
        #if canImport(Darwin)
            var actions: posix_spawn_file_actions_t? = nil
            var attributes: posix_spawnattr_t? = nil
        #else
            var actions = posix_spawn_file_actions_t()
            var attributes = posix_spawnattr_t()
        #endif
        posix_spawn_file_actions_init(&actions)
        defer { posix_spawn_file_actions_destroy(&actions) }
        posix_spawnattr_init(&attributes)
        defer { posix_spawnattr_destroy(&attributes) }

        posix_spawn_file_actions_addopen(&actions, 0, "/dev/null", O_RDONLY, 0)
        posix_spawn_file_actions_adddup2(&actions, stdout, 1)
        posix_spawn_file_actions_adddup2(&actions, stderr, 2)
        // ITS OWN PROCESS GROUP, so the app quitting never ends a pass (U967).
        var flags = Int32(POSIX_SPAWN_SETPGROUP)
        #if canImport(Darwin)
            // Only the three descriptors above reach the child.
            flags |= Int32(POSIX_SPAWN_CLOEXEC_DEFAULT)
        #endif
        posix_spawnattr_setflags(&attributes, Int16(flags))
        posix_spawnattr_setpgroup(&attributes, 0)

        let argv = arguments.map { strdup($0) } + [nil]
        let envp = environment.map { strdup($0) } + [nil]
        defer {
            for pointer in argv + envp { free(pointer) }
        }
        var pid: pid_t = 0
        let code = posix_spawn(&pid, path, &actions, &attributes, argv, envp)
        guard code == 0 else { throw PassSpawnError(message: errorText("posix_spawn", code)) }
        return pid
    }
}

/// Why a pass could not be started.
struct PassSpawnError: Error, CustomStringConvertible {
    let message: String
    var description: String { message }
}

/// One descriptor read to its end on a thread of its own.
private class DescriptorRead: @unchecked Sendable {
    let lock = NSLock()
    private let handle: FileHandle
    private var stopped = false

    init(_ fd: Int32, group: DispatchGroup) {
        handle = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        group.enter()
        let thread = Thread { [self] in
            while true {
                let chunk = handle.availableData
                if chunk.isEmpty { break }
                lock.lock()
                let done = stopped
                lock.unlock()
                if done { break }
                take(chunk)
            }
            finish()
            group.leave()
        }
        thread.start()
    }

    func take(_ chunk: Data) {}
    func finish() {}

    /// Stop handing on what arrives, whether or not the pipe ended.
    func stop() {
        lock.lock()
        stopped = true
        lock.unlock()
    }
}

/// Standard output, kept whole: the envelope.
private final class WholeRead: DescriptorRead, @unchecked Sendable {
    private var bytes = Data()

    override func take(_ chunk: Data) {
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

/// Standard error, handed on a line at a time and kept for the result.
private final class LineRead: DescriptorRead, @unchecked Sendable {
    private let onLine: @Sendable (String) -> Void
    private var pending = Data()
    private var all = Data()

    init(_ fd: Int32, group: DispatchGroup, onLine: @escaping @Sendable (String) -> Void) {
        self.onLine = onLine
        super.init(fd, group: group)
    }

    override func take(_ chunk: Data) {
        lock.lock()
        all.append(chunk)
        lock.unlock()
        pending.append(chunk)
        while let newline = pending.firstIndex(of: 0x0A) {
            let line = pending[pending.startIndex..<newline]
            pending = Data(pending[pending.index(after: newline)...])
            onLine(String(decoding: line, as: UTF8.self))
        }
    }

    override func finish() {
        if !pending.isEmpty {
            onLine(String(decoding: pending, as: UTF8.self))
            pending = Data()
        }
    }

    var text: String {
        lock.lock()
        defer { lock.unlock() }
        return String(decoding: all, as: UTF8.self)
    }
}
