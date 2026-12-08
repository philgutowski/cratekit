import Foundation

/// One paired phone, as `crate swipe phones` lists it (U993, U1003, U1011).
public struct PairedPhone: Equatable, Sendable {
    /// The id a revoke and a cap change name.
    public let phone: String
    public let label: String
    public let cap: String
    public let pairedAt: String
    public let revokedAt: String?
    /// The latest answer or deal the phone asked for, nil if it never synced.
    public let lastSynced: String?
    /// The tracks dealt to it that it has not answered yet (U1058), nil from an
    /// engine before it.
    public var held: Int? = nil

    /// The phone's dislikes never remove a track: its cap is `mark`.
    public var neverRemoves: Bool { cap == PhoneCap.mark.rawValue }
}

/// The one question Revoke asks (U1083): the phone by its label, what
/// revoking does to it and to its swipes still waiting, as the glance counts
/// them, and that pairing it again makes it a new phone.
public struct RevokeQuestion: Equatable, Sendable {
    public let title: String
    public let message: String
    public static let revoke = "Revoke"
    public static let cancel = "Cancel"

    public init(_ phone: PairedPhone, waiting: Readable<SwipeFacts>?) {
        title = "Revoke \(phone.label)?"
        let swipes: String
        switch waiting {
        case .some(.value(let facts)):
            let number = facts.waiting[phone.phone] ?? 0
            swipes = number == 0 ? "It has no swipes waiting."
                : number == 1 ? "Its 1 swipe still waiting is never applied."
                : "Its \(number) swipes still waiting are never applied."
        case .some(.unreadable), .none:
            swipes = "How many of its swipes still wait could not be read; any that wait are never applied."
        }
        message = "\(phone.label) can no longer reach the Mac. \(swipes) Pairing it again makes it a new phone."
    }
}

public enum PhoneList {
    /// The phones not revoked, in the order paired, from the envelope's `data`.
    public static func decode(_ data: JSONValue) throws -> [PairedPhone] {
        guard let items = try data.required("items", in: "the envelope's data").arrayValue else {
            throw ShapeError(message: "the envelope's items are not a list")
        }
        let all = try items.enumerated().map { index, item -> PairedPhone in
            let what = "phone \(index + 1)"
            return PairedPhone(
                phone: try item.text("phone", in: what),
                label: try item.text("label", in: what),
                cap: try item.text("cap", in: what),
                pairedAt: try item.text("paired_at", in: what),
                revokedAt: try item.optionalText("revoked_at", in: what),
                lastSynced: try item.optionalText("last_synced", in: what),
                held: try item.optionalCount("held", in: what))
        }
        return all.filter { $0.revokedAt == nil }
    }

    /// What a run of a `crate swipe phones` call came to; `verb` names it.
    public static func loaded(_ result: VerbResult, verb: String = "swipe phones") -> Loaded<[PairedPhone]> {
        switch SwipeVerbs.data(result, verb: verb) {
        case .failure(let problem):
            return .problem(problem.message)
        case .success(let data):
            do {
                return .value(try decode(data))
            } catch let error as ShapeError {
                return .problem("crate \(verb) printed what this app cannot read: \(error.message)")
            } catch {
                return .problem("crate \(verb) could not be read: \(error)")
            }
        }
    }

    /// The Phones submenu's line for `phone`: its label, when it last synced
    /// and its swipes waiting, read from the glance's `swipe.waiting`, which
    /// counts by phone id. A glance that could not be read says so rather
    /// than showing none waiting.
    /// Given `now`, when it last synced reads as a relative time, as the menu says times (U1041).
    /// The tracks it holds unanswered follow, when the engine says (U1058).
    public static func line(_ phone: PairedPhone, waiting: Readable<SwipeFacts>?, now: Date = Date()) -> String {
        let synced = phone.lastSynced.map { at -> String in
            guard let seconds = MenuSummary.seconds(since: at, at: now) else {
                return "last synced at a time that could not be read"
            }
            return "last synced \(MenuSummary.ago(seconds))"
        } ?? "never synced"
        let count: String
        switch waiting {
        case .none:
            count = "swipes waiting not read yet"
        case .some(.unreadable):
            count = "swipes waiting could not be read"
        case .some(.value(let facts)):
            let number = facts.waiting[phone.phone] ?? 0
            count = number == 1 ? "1 swipe waiting" : "\(number) swipes waiting"
        }
        let held = phone.held.map { $0 == 1 ? ", 1 track not yet swiped" : ", \($0) tracks not yet swiped" } ?? ""
        return "\(phone.label): \(synced), \(count)\(held)"
    }
}
