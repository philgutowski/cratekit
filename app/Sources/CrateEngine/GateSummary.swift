import Foundation

/// The few plain lines a gate window opens on (U1064): what happens, each
/// track in words, the rehearsal's verdict, and why the app may not apply.
/// Read from the same screen the facts are; it decides nothing, so what is
/// answerable stays `GateScreen.unavailable`'s.
public struct GateSummary: Equatable, Sendable {
    /// What happens, a sentence or a few.
    public let headline: [String]
    /// Each track in plain words, as many as the screen kept.
    public let tracks: [String]
    /// The rehearsal's verdict in one sentence, nil for a gate without one.
    public let verdict: String?
    /// Why the app offers no Apply, nil when it may apply.
    public let blocked: String?

    /// The summary of the gate `name`, nil for a gate with no mapping, which
    /// the window shows by its facts as before.
    static func of(
        name: String, shown: [String: JSONValue], cut: JSONValue?,
        verdict: RehearsalVerdict?, counts: [GateFact]
    ) -> GateSummary? {
        switch name {
        case GateScreen.landingGate:
            return landing(shown, cut: cut, verdict: verdict ?? .unrecognised("not shown"))
        case GateScreen.swipeApplyGate:
            return swipe(shown, cut: cut, counts: counts)
        case GateScreen.pairRekordboxGate:
            return pairs(shown, cut: cut, rekordbox: true, verdict: verdict ?? .unrecognised("not shown"))
        case GateScreen.pairAccountGate:
            return pairs(shown, cut: cut, rekordbox: false)
        default:
            return nil
        }
    }

    // MARK: the landing

    /// `native.ADD`, the action of a row the landing adds.
    static let added = "add"

    static func landing(
        _ shown: [String: JSONValue], cut: JSONValue?, verdict: RehearsalVerdict
    ) -> GateSummary {
        let items = (shown["items"]?.arrayValue ?? []).filter { $0["action"]?.stringValue == added }
        let itemsCut = !leftOut(cut, list: "items").isEmpty
        var headline: [String]
        guard let adds = shown["adds"]?.numberValue.map({ Int($0) }) else {
            // A screen cut to its digest holds no count; never read that as none.
            return GateSummary(
                headline: ["What this landing adds is not shown here; Details says how to see the whole plan."],
                tracks: [], verdict: verdict.words + ".",
                blocked: verdict.appMayApply ? nil : notApplied)
        }
        if adds == 0 {
            headline = ["Nothing is added to the collection."]
        } else {
            var said = "\(tracks(adds)) \(adds == 1 ? "is" : "are") added to the collection"
            if let playlist = shown["playlist"]?.stringValue {
                said += ", in the playlist \(withoutRow(playlist))"
            }
            headline = [said + "."]
            if let folder = shown["lands in"]?.stringValue {
                headline.append("The files move into the folder \(lastPart(folder)).")
            }
            if let present = shown["already present"]?.numberValue, present > 0 {
                let count = Int(present)
                headline.append("\(tracks(count)) already in the collection \(count == 1 ? "is" : "are") left as \(count == 1 ? "it is" : "they are").")
            }
            if !itemsCut, !items.contains(where: { $0["vox"]?.boolValue == true }) {
                headline.append("No track gets the vocal tag; Details says why.")
            }
        }
        var lines = items.map { item -> String in
            var tags: [String] = []
            if item["vox"]?.boolValue == true { tags.append("the vocal tag") }
            if item["dyn"]?.boolValue == true { tags.append("the dyn tag, since its tempo moves") }
            let named = trackName(artist: item["row"]?["ArtistID"]?["name"]?.stringValue,
                                  title: item["row"]?["Title"]?.stringValue)
            return tags.isEmpty ? named : "\(named), gets \(tags.joined(separator: " and "))"
        }
        // The cut counts every row of the plan, not only the adds.
        lines += leftOut(cut, list: "items", noun: ("row", "rows"))
        return GateSummary(
            headline: headline, tracks: lines, verdict: verdict.words + ".",
            blocked: verdict.appMayApply ? nil : notApplied)
    }

    static let notApplied = "The app does not apply this landing: it applies one only over a rehearsal"
        + " that is equal or differs only in paths, or one that only adds and needs none."
        + " Abort it, or land it again after a new rehearsal."

    // MARK: the swipe apply

    /// Each action a swipe apply item carries (`apply_cli.payload`) that the
    /// summary says in words, and how. A Python test holds these words to
    /// the engine's. Kept, left and no effect change nothing and stay in Details.
    public static let swipeActions: [(action: String, said: @Sendable (JSONValue) -> String)] = [
        (action: "offered", said: { _ in "leaves the collection, its file to the Trash" }),
        (action: "finish", said: { _ in "leaves the collection, finishing an earlier pass" }),
        (action: "favourite", said: { item in
            "becomes a favourite" + (item["month"]?.stringValue.map { ", in \($0)" } ?? "")
        }),
        (action: "genre", said: { item in
            "takes the genre " + (item["chosen"]?.stringValue ?? "chosen")
        }),
        (action: "vocals", said: { item in
            switch item["chosen"]?.stringValue {
            case "no": return "is marked as having no vocals"
            case "yes": return "is marked as having vocals"
            default: return "takes the vocals answer you chose"
            }
        }),
        (action: "energy", said: { item in energyMove(item) }),
        (action: "marked", said: { _ in "is marked disliked and stays in the collection" }),
    ]

    /// One sentence per count the swipe apply gate leads with, zeros dropped.
    static let swipeSentences: [String: @Sendable (Int) -> String] = [
        "remove": { $0 == 1
            ? "1 disliked track leaves the collection, its file moved to the volume's Trash"
            : "\($0) disliked tracks leave the collection, their files moved to the volume's Trash" },
        "favourite": { "\(tracks($0)) \($0 == 1 ? "becomes a favourite" : "become favourites")" },
        "genres": { "\(tracks($0)) \($0 == 1 ? "takes" : "take") the genre you chose" },
        "vocals": { "\(tracks($0)) \($0 == 1 ? "takes" : "take") the vocals answer you chose" },
        "energy": { "\(tracks($0)) \($0 == 1 ? "takes" : "take") the energy band you chose" },
    ]

    static func swipe(_ shown: [String: JSONValue], cut: JSONValue?, counts: [GateFact]) -> GateSummary {
        let items = (shown["items"]?.arrayValue ?? []).map { withVocalsAnswer($0, shown) }
        // Counts read off the kept items alone are said only of a whole list.
        let itemsCut = !leftOut(cut, list: "items").isEmpty
        var headline: [String] = []
        for count in counts {
            guard case .line(let name, let value) = count, let sentence = swipeSentences[name] else { continue }
            guard let number = Int(value) else {
                headline.append("How many \(name) is not shown; Details has the plan.")
                continue
            }
            guard number > 0 else { continue }
            var said = sentence(number)
            if name == "energy" {
                let already = items.filter { $0["action"]?.stringValue == "energy" && sameLevel($0) }.count
                if already > 0, !itemsCut {
                    said += "; \(already == number ? "all" : String(already)) already at it"
                        + " \(already == 1 ? "is" : "are") only marked as set by hand"
                }
                said += "; each moves to the folder its genre now names"
            }
            headline.append(said + ".")
        }
        let marked = items.filter { $0["action"]?.stringValue == "marked" }.count
        if marked > 0, !itemsCut {
            headline.append("\(marked) \(marked == 1 ? "dislike is" : "dislikes are") only marked; nothing is removed for \(marked == 1 ? "it" : "them").")
        }
        if headline.isEmpty { headline = ["This apply changes no track; it settles the swipes waiting."] }
        var lines: [String] = []
        for item in items {
            guard let action = item["action"]?.stringValue,
                  let said = swipeActions.first(where: { $0.action == action })?.said else { continue }
            let named = trackName(artist: item["artist"]?.stringValue, title: item["title"]?.stringValue)
            lines.append("\(named): \(said(item))")
        }
        lines += leftOut(cut, list: "items")
        return GateSummary(headline: headline, tracks: lines, verdict: nil, blocked: nil)
    }

    /// A vocals item with its yes or no, which the engine's item does not
    /// carry (`apply_cli._item`): read off its line in the `vocals` fact,
    /// `artist - title: location (yes: ...)`. Unread, the item stays as it is
    /// and is said without a direction, never guessed.
    static func withVocalsAnswer(_ item: JSONValue, _ shown: [String: JSONValue]) -> JSONValue {
        guard item["action"]?.stringValue == "vocals", item["chosen"] == nil,
              case .object(var members) = item,
              let title = item["title"]?.stringValue
        else { return item }
        let artist = item["artist"]?.stringValue ?? ""
        let lead = "\(artist) - \(title): "
        let answers = (shown["vocals"]?.arrayValue ?? []).compactMap(\.stringValue)
            .filter { $0.hasPrefix(lead) }
            .compactMap { line -> String? in
                guard let open = line.range(of: " (", options: .backwards) else { return nil }
                let word = line[open.upperBound...].prefix { $0 != ":" && $0 != "," && $0 != ")" }
                return ["yes", "no"].contains(String(word)) ? String(word) : nil
            }
        // Two lines for one name that disagree are no answer.
        guard let answer = answers.first, Set(answers).count == 1 else { return item }
        members["chosen"] = .string(answer)
        return .object(members)
    }

    /// An energy item's band and folder move in words, from `energies.said`:
    /// `energy W to L, marked set by hand, leaves F / B, joins F / B`.
    static func energyMove(_ item: JSONValue) -> String {
        let band = item["chosen"]?.stringValue ?? "the chosen"
        var said = "\(band) energy"
        if sameLevel(item) { said += ", already at it, marked as set by hand" }
        let parts = (item["change"]?.stringValue ?? "").components(separatedBy: ", ")
        let leaves = parts.compactMap { $0.hasPrefix("leaves ") ? String($0.dropFirst(7)) : nil }
        let joins = parts.compactMap { $0.hasPrefix("joins ") ? String($0.dropFirst(6)) : nil }
        if !leaves.isEmpty, !joins.isEmpty {
            said += ", moves from \(leaves.joined(separator: " and ")) to \(joins.joined(separator: " and "))"
        } else if !joins.isEmpty {
            said += ", joins \(joins.joined(separator: " and "))"
        } else if !leaves.isEmpty {
            said += ", leaves \(leaves.joined(separator: " and "))"
        }
        return said
    }

    /// Whether an energy item's level stays as it was: `energy 4 to 4`.
    static func sameLevel(_ item: JSONValue) -> Bool {
        guard let change = item["change"]?.stringValue, change.hasPrefix("energy ") else { return false }
        let words = change.dropFirst(7).components(separatedBy: ",")[0].components(separatedBy: " to ")
        return words.count == 2 && words[0] == words[1]
    }

    // MARK: the paired playlists (U1089)

    /// `pair_screen.PAIRS_FACT`: each pair's changes, both playlists named.
    static let pairsFact = "pairs to sync"
    /// `pair_screen.LEFT_OUT_FACT`: the pairs this sync leaves for the next.
    static let leftOutFact = "left out"

    /// `pair_model.RELINKED_ACTION` and `WITHDRAWN_ACTION`: a rekordbox row
    /// the sync keeps though the account no longer lists its track (U1112),
    /// each said under the screen's own heading (`pair_screen.RELINKED_FACT`,
    /// `WITHDRAWN_FACT`) with its count (U1186).
    static let keptActions: [(action: String, heading: String)] = [
        (action: "relinked", heading: "kept, relinked to a new release"),
        (action: "withdrawn", heading: "kept, withdrawn by the service"),
    ]

    static let pairNotApplied = "The app does not approve these rekordbox playlist changes: it approves them"
        + " only over a rehearsal equal to this plan, or a plan that only adds and needs none."
        + " Skip them, or rehearse the rekordbox half at the terminal with crate --run RUN sync pair --rehearse,"
        + " RUN the run Details names, then open this approval again."

    /// How one pair's order changes on the gate's side (U1224), read off its
    /// counts: `moved` tracks change place; `uncounted`, an older crate's
    /// screen names the change with no count; `unknown`, neither is on a
    /// screen that left items out.
    enum OrderChange: Equatable { case none, moved(Int), uncounted, unknown }

    static func orderChange(_ row: JSONValue, items: [JSONValue], itemsCut: Bool, rekordbox: Bool) -> OrderChange {
        let side = rekordbox ? "rekordbox" : "account"
        if let count = row["\(side)_moves"]?.numberValue { return count > 0 ? .moved(Int(count)) : .none }
        let key = row["pair"]?.stringValue
        if items.contains(where: {
            $0["pair"]?.stringValue == key && $0["side"]?.stringValue == side && $0["action"]?.stringValue == "order"
        }) { return .uncounted }
        return itemsCut ? .unknown : .none
    }

    /// What one pair gate writes, from its `pairs to sync` fact and its
    /// items: each twin and account playlist with the tracks it adds, takes
    /// off, moves and queues, a twin's new name (U1238), and on the rekordbox gate the rows it keeps and
    /// the rehearsal's verdict. A fact the screen does not hold is said as not
    /// shown, never as nothing.
    static func pairs(
        _ shown: [String: JSONValue], cut: JSONValue?, rekordbox: Bool, verdict: RehearsalVerdict? = nil
    ) -> GateSummary {
        let verdictSaid = verdict.map { $0.words + "." }
        let blocked = verdict.flatMap { $0.pairMayApply ? nil : pairNotApplied }
        guard let rows = shown[pairsFact]?.arrayValue else {
            return GateSummary(
                headline: ["What these playlist pairs change is not shown here; Details says how to see the whole plan."],
                tracks: [], verdict: verdictSaid, blocked: blocked)
        }
        let changing = rows.filter { $0["writes"]?.boolValue != false }
        func sum(_ key: String) -> Int {
            changing.reduce(0) { $0 + Int($1[key]?.numberValue ?? 0) }
        }
        let place = rekordbox ? "in rekordbox" : "on the account"
        let (added, removed) = rekordbox ? (sum("rekordbox_adds"), sum("rekordbox_removes"))
            : (sum("account_adds"), sum("account_removes"))
        var parts: [String] = []
        if added > 0 { parts.append("\(tracks(added)) added") }
        if removed > 0 { parts.append("\(tracks(removed)) taken off") }
        let items = shown["items"]?.arrayValue ?? []
        let itemsCut = !leftOut(cut, list: "items").isEmpty
        let orders = changing.map { orderChange($0, items: items, itemsCut: itemsCut, rekordbox: rekordbox) }
        let moved = orders.reduce(0) { if case .moved(let count) = $1 { return $0 + count } else { return $0 } }
        if moved > 0 { parts.append("\(tracks(moved)) moved to another place") }
        let uncounted = orders.filter { $0 == .uncounted }.count
        if uncounted > 0 { parts.append("the order of \(uncounted == 1 ? "1 playlist" : "\(uncounted) playlists") changed") }
        // U1238. A twin given its account playlist's new name, which moves no track.
        let renamed = rekordbox ? changing.filter { $0["renamed_to"]?.stringValue != nil }.count : 0
        if renamed > 0 { parts.append("\(renamed == 1 ? "1 playlist" : "\(renamed) playlists") renamed") }
        let queued = rekordbox ? sum("acquire") : 0
        if queued > 0 { parts.append("\(tracks(queued)) the library lacks queued for download") }
        let pairsSaid = changing.count == 1 ? "1 playlist pair" : "\(changing.count) playlist pairs"
        var headline: [String]
        if parts.isEmpty && orders.contains(.unknown) {
            headline = ["Whether a track changes place \(place) is not shown here; Details says how to see the whole plan."]
        } else if parts.isEmpty {
            headline = ["No track changes \(place); approving records \(pairsSaid) as synced on this side."]
        } else {
            headline = ["\(pairsSaid) \(changing.count == 1 ? "changes" : "change") \(place): "
                + parts.joined(separator: ", ") + "."]
        }
        let held = sum("on_hold")
        if rekordbox, held > 0 {
            headline.append("\(tracks(held)) the library lacks \(held == 1 ? "stays" : "stay") held for your choice and \(held == 1 ? "is" : "are") not queued.")
        }
        if let left = shown[leftOutFact]?.arrayValue, !left.isEmpty {
            headline.append("\(left.count == 1 ? "1 pair is" : "\(left.count) pairs are") left for the next sync; Details says why.")
        }
        // The rows kept where the account no longer lists the track, rekordbox's
        // side alone; counted off a whole items list only, never as none.
        if rekordbox {
            for (action, heading) in keptActions {
                let count = items.filter { $0["side"]?.stringValue == "rekordbox" && $0["action"]?.stringValue == action }.count
                if itemsCut, count > 0 || shown[heading] != nil {
                    headline.append("How many rows are \(heading) is not shown here; Details has the plan.")
                } else if count > 0 {
                    headline.append("\(count == 1 ? "1 row" : "\(count) rows") \(heading): the account no longer lists \(count == 1 ? "its track" : "their tracks"), so \(count == 1 ? "it is" : "they are") not taken off.")
                }
            }
        }
        let sides: [(side: String, action: String, said: String)] = rekordbox
            ? [("rekordbox", "add", "added"), ("rekordbox", "remove", "taken off"), ("library", "acquire", "queued for download")]
            : [("account", "add", "added"), ("account", "remove", "taken off")]
        var lines: [String] = []
        // Each pair's tracks on this side, under the playlist they change.
        // A pair that writes nothing is listed only for a row it keeps.
        let keptPairs = Set(items.filter { item in
            rekordbox && item["side"]?.stringValue == "rekordbox"
                && keptActions.contains { $0.action == item["action"]?.stringValue }
        }.compactMap { $0["pair"]?.stringValue })
        for row in rows where row["writes"]?.boolValue != false || keptPairs.contains(row["pair"]?.stringValue ?? "") {
            let key = row["pair"]?.stringValue ?? ""
            let account = row["account"]?.stringValue ?? "an account playlist"
            let twin = row["twin"]?.stringValue ?? "its rekordbox playlist"
            let named = rekordbox ? "\(twin), paired with \(account)" : "\(account), paired with \(twin)"
            let mine = items.filter { $0["pair"]?.stringValue == key }
            var said: [String] = []
            for (side, action, words) in sides {
                for item in mine where item["side"]?.stringValue == side && item["action"]?.stringValue == action {
                    said.append("\(trackName(artist: item["artist"]?.stringValue, title: item["title"]?.stringValue)) \(words)")
                }
            }
            switch orderChange(row, items: items, itemsCut: itemsCut, rekordbox: rekordbox) {
            case .moved(let count): said.append("\(tracks(count)) moved to another place")
            case .uncounted: said.append("its order changed, by how many tracks is not shown here")
            case .unknown: said.append("whether its order changes is not shown here")
            case .none: break
            }
            if rekordbox {
                for (action, heading) in keptActions {
                    for item in mine where item["side"]?.stringValue == "rekordbox" && item["action"]?.stringValue == action {
                        said.append("\(trackName(artist: item["artist"]?.stringValue, title: item["title"]?.stringValue)) \(heading)")
                    }
                }
            }
            if rekordbox, let name = row["renamed_to"]?.stringValue { said.append("renamed to \(name)") }
            if rekordbox, let count = row["on_hold"]?.numberValue, count > 0 {
                said.append("\(tracks(Int(count))) held for your choice")
            }
            lines.append(said.isEmpty ? "\(named): no track changes on this side" : "\(named): " + said.joined(separator: "; "))
        }
        lines += leftOut(cut, list: "items", noun: ("change", "changes"))
        return GateSummary(headline: headline, tracks: lines, verdict: verdictSaid, blocked: blocked)
    }

    // MARK: shared

    static func tracks(_ count: Int) -> String { count == 1 ? "1 track" : "\(count) tracks" }

    /// A track as a person names it: its title, by its artist.
    static func trackName(artist: String?, title: String?) -> String {
        let title = title.flatMap { $0.isEmpty ? nil : $0 } ?? "Untitled"
        guard let artist, !artist.isEmpty else { return title }
        return "\(title), by \(artist)"
    }

    /// The line a cut list ends on, empty when the list is whole.
    static func leftOut(
        _ cut: JSONValue?, list: String, noun: (String, String) = ("track", "tracks")
    ) -> [String] {
        guard let left = cut?["lists"]?[list]?["left_out"]?.numberValue, left > 0 else { return [] }
        let count = Int(left)
        return ["and \(count) more \(count == 1 ? noun.0 : noun.1), which this screen left out"]
    }

    /// `name under ROOT (row N)` without its row.
    static func withoutRow(_ playlist: String) -> String {
        guard let open = playlist.range(of: " (row ", options: .backwards), playlist.hasSuffix(")") else {
            return playlist
        }
        return String(playlist[..<open.lowerBound])
    }

    static func lastPart(_ path: String) -> String {
        path.split(separator: "/").last.map(String.init) ?? path
    }
}

/// The result of an answer in a line or two (U1064): the swipe apply's
/// applied message with every clause of only zeros dropped. Any other
/// result has no plain form, and the window shows its lines as before.
public enum GateResult {
    /// `apply_cli.APPLIED`, the swipe apply's message of what it did.
    public static let swipeApplied = "swipe-apply-applied"

    /// Every other warning follows in full, since each says what did not happen.
    public static func plain(_ envelope: Envelope) -> [String] {
        guard let message = envelope.warnings.first(where: {
            $0["code"]?.stringValue == swipeApplied
        })?["message"]?.stringValue else { return [] }
        let others = envelope.warnings
            .filter { $0["code"]?.stringValue != swipeApplied }
            .compactMap { $0["message"]?.stringValue }
        return plain(applied: message) + others
    }

    /// The sentence the approval window opens with once an answer ends
    /// (U1083): the swipe apply's plain result, else `Done.`, or `Stopped:`
    /// and the cause's message; how the verb ended goes under Details.
    public static func opening(_ envelope: Envelope, status: Int32) -> [String] {
        let swipe = plain(envelope)
        if !swipe.isEmpty { return swipe }
        if let cause = envelope.cause { return ["Stopped: \(cause.message)"] }
        if envelope.outcome.succeeded && status == 0 { return ["Done."] }
        return ["Stopped before it finished; Details says how it ended."]
    }

    /// The applied message's `; ` clauses, each kept only when it names a
    /// number other than zero, then a line that a restore can undo it.
    static func plain(applied message: String) -> [String] {
        let restore = message.range(of: ". A restore")
        let main = restore.map { String(message[..<$0.lowerBound]) } ?? message
        let kept = main.components(separatedBy: "; ").filter { clause in
            clause.split(whereSeparator: { !$0.isNumber }).contains { Int($0) != 0 }
        }
        var lines = [kept.isEmpty ? "Nothing in the library was changed." : capitalised(kept.joined(separator: "; ")) + "."]
        if restore != nil { lines.append("A restore can take it back; Details names the session.") }
        return lines
    }

    static func capitalised(_ text: String) -> String { text.prefix(1).uppercased() + text.dropFirst() }
}
