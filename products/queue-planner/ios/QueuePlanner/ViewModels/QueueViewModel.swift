import Foundation
import Combine

@MainActor
final class QueueViewModel: ObservableObject {
    @Published private(set) var snapshot = QueueSnapshot()
    @Published private(set) var writable = false
    @Published private(set) var recoverable = false
    @Published private(set) var errorMessage: String?
    @Published var label: String?
    @Published var hideCompleted = false
    let store: QueueStore

    init(store: QueueStore) {
        self.store = store
        reload()
    }

    func reload() {
        writable = false
        recoverable = false
        do {
            switch try store.load() {
            case .empty:
                snapshot = QueueSnapshot()
                writable = true
            case .current(let current):
                snapshot = current
                writable = true
            case .recoverable(let previous):
                snapshot = previous
                recoverable = true
            }
            errorMessage = nil
            if let label, !labels.contains(label) { self.label = nil }
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    func restore() {
        do {
            _ = try store.restore()
            reload()
        } catch {
            errorMessage = error.localizedDescription
        }
    }

    var visible: [QueueItem] { QueueService.visible(snapshot.items, label: label, hideCompleted: hideCompleted) }
    var labels: [String] { Set(snapshot.items.map(\.label)).sorted() }
    var plan: QueueService.Plan? { try? QueueService.plan(snapshot, label: label) }

    @discardableResult
    func change(_ edit: (inout QueueSnapshot) throws -> Void) -> Bool {
        guard writable else { return false }
        var next = snapshot
        do {
            try edit(&next)
            try QueueService.validate(next)
        } catch {
            errorMessage = error.localizedDescription
            return false
        }
        do {
            try store.save(next)
            snapshot = next
            if let label, !labels.contains(label) { self.label = nil }
            errorMessage = nil
            return true
        } catch {
            writable = false
            errorMessage = error.localizedDescription
            return false
        }
    }
}
