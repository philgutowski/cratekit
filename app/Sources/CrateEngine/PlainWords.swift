import Foundation

/// The one vocabulary the menu bar app speaks to a person (U1083): the menu,
/// the Cratekit window, the approval window, every confirm and every
/// notification say a gate as an approval, an answer as Approve or Dismiss,
/// a phone's answers as swipes and a database write as a change to the
/// rekordbox library. Ids, codes and instants stay, under Details. The tests
/// walk every line a person reads through `isPlain`, so a new string cannot
/// drift from it.
public enum PlainWords {
    /// The approval window's title when the gate has no plain name.
    public static let approvalWindow = "Cratekit approval"
    /// The approval window with nothing open in it.
    public static let noApprovalOpen = "No approval is open. Choose one from the Cratekit menu."
    /// The window's line while macOS draws the menu bar icon nowhere (U1245).
    public static let iconHidden =
        "The Cratekit icon is hidden: macOS has no room for it in the menu bar, or a menu bar manager hides it. Quit an app whose icon you do not need there, or show Cratekit in the manager; until then, open Cratekit again to get this window."
    /// What a gate that writes the database does, after its name.
    public static let changesLibrary = "changes the rekordbox library"
    /// The confirm's sentence for a gate that writes the database.
    public static let changesLibrarySentence = "This changes the rekordbox library."
    /// The heading over the approvals that wait.
    public static let waitingHeading = "Waiting for your approval:"
    /// No approval waits.
    public static let noneWaiting = "Nothing waits for your approval"
    /// The window section and the menu's submenu of approvals idle past the retire age.
    public static let olderApprovals = "Older approvals"
    /// No approval is idle past the retire age.
    public static let noOlder = "No older approvals"
    /// The disclosure every id, code and instant is kept under.
    public static let details = "Details"

    /// The option an answer of yes sends, and the one Dismiss sends.
    public static let approveOption = "apply"
    public static let dismissOption = "abort"

    /// An option as a person reads it on a button: `apply` is Approve, the
    /// phone's word, `abort` is Dismiss, the Older submenu's word, and any
    /// other keeps its own word with a capital. What is sent stays the option.
    public static func label(_ option: String) -> String {
        switch option {
        case approveOption: return "Approve"
        case dismissOption: return "Dismiss"
        default: return option.prefix(1).uppercased() + option.dropFirst()
        }
    }

    /// The approval window's words while an answer of `option` runs.
    public static func progressing(_ option: String) -> String {
        switch option {
        case approveOption: return "Approving..."
        case dismissOption: return "Dismissing..."
        case "stop": return "Stopping..."
        case "skip": return "Skipping..."
        default: return "\(label(option))..."
        }
    }

    /// The approval window's title for `run`: the approval's plain name the
    /// glance gives, else `Cratekit approval`.
    public static func approvalTitle(run: String, in state: StatusState) -> String {
        approvalName(run: run, in: state) ?? approvalWindow
    }

    /// The plain name the glance gives `run`'s approval, nil when it gives none.
    public static func approvalName(run: String, in state: StatusState) -> String? {
        guard case .value(let items)? = state.lastGood?.glance.gates else { return nil }
        for item in items {
            if case .gate(let gate) = item, gate.runId == run, let title = gate.title, !title.isEmpty { return title }
        }
        return nil
    }

    /// A span of time in words: "under a minute", "5 minutes", "2 hours", "3 days".
    public static func span(_ seconds: Int) -> String {
        if seconds < 60 { return "under a minute" }
        if seconds < 3_600 { return MenuSummary.count(seconds / 60, "minute") }
        if seconds < 86_400 { return MenuSummary.count(seconds / 3_600, "hour") }
        return MenuSummary.count(seconds / 86_400, "day")
    }

    /// A time gone by in words: "just now", "2 hours ago", "1 day ago".
    public static func ago(_ seconds: Int) -> String {
        seconds < 60 ? "just now" : "\(span(seconds)) ago"
    }

    /// Who applied, in words: the Mac app, a session, a paired phone by its
    /// label, or a phone whose name is not read.
    public static func actor(_ actor: String, phones: [PairedPhone]?) -> String {
        if actor == GateCall.actor { return "the Mac app" }
        if actor == "session" { return "a Cratekit session" }
        if let named = phones?.first(where: { $0.phone == actor }) { return named.label }
        return "a phone"
    }

    /// Words no line outside Details says, beside what `MenuSummary.looksInternal` finds.
    public static let internalWords: Set<String> = [
        "gate", "gates", "run", "digest", "verb", "actor", "acknowledgment", "acknowledgments", "answers",
    ]

    /// The glance's attention words, which lead no line outside Details.
    public static let glanceWords: Set<String> = ["ok", "gate", "running", "backup-due", "swipes-waiting", "fail"]

    /// Whether `text` is fit for a line a person reads outside Details: no
    /// id, flag, path or instant, none of the engine's words, and no glance
    /// word leading it.
    public static func isPlain(_ text: String) -> Bool {
        if let colon = text.range(of: ": "), glanceWords.contains(String(text[..<colon.lowerBound])) {
            return false
        }
        return !text.split(whereSeparator: { $0.isWhitespace }).contains { piece in
            let word = String(piece)
            let bare = word.trimmingCharacters(in: CharacterSet(charactersIn: ".,;:()\"'`?!")).lowercased()
            return MenuSummary.looksInternal(word) || internalWords.contains(bare)
        }
    }
}
