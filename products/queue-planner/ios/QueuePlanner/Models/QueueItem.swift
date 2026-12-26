import Foundation

enum QueuePriority: Int, Codable, CaseIterable {
    case lowest = 1, low, medium, high, highest
}

struct QueueItem: Identifiable, Codable, Equatable {
    var id: String = UUID().uuidString
    var title: String
    var priority: QueuePriority
    var minutes: Int
    var label: String
    var completed = false
}
