import Foundation

struct QueueSnapshot: Codable, Equatable {
    var version = 1
    var budget = 50
    var items: [QueueItem] = []
}

enum QueueError: LocalizedError {
    case invalidItem, duplicateID, invalidBudget, unsupportedVersion, missingItem
    case unreadable, writeVerificationFailed

    var errorDescription: String? {
        switch self {
        case .invalidItem: return "Enter a title and a whole number from 1 to 1440 minutes."
        case .duplicateID: return "The queue contains duplicate item IDs."
        case .invalidBudget: return "Enter a budget from 0 to 1440 minutes."
        case .unsupportedVersion: return "This queue format is unsupported."
        case .missingItem: return "This item no longer exists."
        case .unreadable: return "The saved queue couldn’t be read. Its files were kept."
        case .writeVerificationFailed: return "The saved queue could not be verified."
        }
    }
}
