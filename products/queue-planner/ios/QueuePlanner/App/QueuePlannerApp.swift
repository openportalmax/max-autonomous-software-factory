import Foundation
import SwiftUI

@main
@MainActor
struct QueuePlannerApp: App {
    @StateObject private var model: QueueViewModel

    init() {
        let support = URL.applicationSupportDirectory
        let args = ProcessInfo.processInfo.arguments
        let root: URL
        if let arg = args.first(where: { $0.hasPrefix("--ui-test-store=") }),
           let id = UUID(uuidString: String(arg.dropFirst("--ui-test-store=".count))) {
            root = support.appendingPathComponent("QueuePlannerUITests/\(id.uuidString)")
        } else {
            root = support.appendingPathComponent("QueuePlanner")
        }
        _model = StateObject(wrappedValue: QueueViewModel(store: QueueStore(directory: root)))
    }

    var body: some Scene {
        WindowGroup { QueueListView(model: model) }
    }
}
