import Foundation

enum QueueService {
    static func validate(_ snapshot: QueueSnapshot) throws {
        guard snapshot.version == 1 else { throw QueueError.unsupportedVersion }
        guard (0...1440).contains(snapshot.budget) else { throw QueueError.invalidBudget }
        var ids = Set<String>()
        for item in snapshot.items {
            guard !item.id.isEmpty,
                  !item.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty,
                  (1...1440).contains(item.minutes) else { throw QueueError.invalidItem }
            guard ids.insert(item.id).inserted else { throw QueueError.duplicateID }
        }
    }

    static func edit(_ item: QueueItem, in snapshot: inout QueueSnapshot) throws {
        guard let index = snapshot.items.firstIndex(where: { $0.id == item.id }) else {
            throw QueueError.missingItem
        }
        snapshot.items[index] = item
    }

    static func move(_ id: String, by offset: Int, in snapshot: inout QueueSnapshot) {
        guard let index = snapshot.items.firstIndex(where: { $0.id == id }),
              offset == -1 || offset == 1, snapshot.items.indices.contains(index + offset) else { return }
        snapshot.items.swapAt(index, index + offset)
    }

    static func visible(_ items: [QueueItem], label: String?, hideCompleted: Bool) -> [QueueItem] {
        items.filter { (label == nil || $0.label == label) && (!hideCompleted || !$0.completed) }
    }

    struct Plan: Equatable {
        var selected: [String]
        var remaining: Int
        var demand: Int
    }

    static func plan(_ snapshot: QueueSnapshot, label: String?) throws -> Plan {
        try validate(snapshot)
        let items = visible(snapshot.items, label: label, hideCompleted: true)
        var plan = Plan(selected: [], remaining: snapshot.budget, demand: items.reduce(0) { $0 + $1.minutes })
        for item in items.sorted(by: {
            if $0.priority != $1.priority { return $0.priority.rawValue > $1.priority.rawValue }
            return $0.id.unicodeScalars.lexicographicallyPrecedes($1.id.unicodeScalars)
        }) where item.minutes <= plan.remaining {
            plan.selected.append(item.id)
            plan.remaining -= item.minutes
        }
        return plan
    }
}
