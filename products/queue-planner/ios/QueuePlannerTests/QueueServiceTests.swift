import Foundation
import XCTest
@testable import QueuePlanner

final class QueueServiceTests: XCTestCase {
    private var fixture: QueueSnapshot {
        QueueSnapshot(items: [
            QueueItem(id: "triage", title: "Triage", priority: .high, minutes: 10, label: "operations"),
            QueueItem(id: "cleanup", title: "Cleanup", priority: .low, minutes: 20, label: "operations"),
            QueueItem(id: "draft", title: "Draft", priority: .highest, minutes: 30, label: "writing"),
            QueueItem(id: "proof", title: "Proof", priority: .high, minutes: 15, label: "writing")
        ])
    }

    func testMatchesOriginalPlannerAcceptanceCases() throws {
        XCTAssertEqual(try QueueService.plan(fixture, label: nil),
                       .init(selected: ["draft", "proof"], remaining: 5, demand: 75))
        var queue = fixture
        queue.budget = 30
        XCTAssertEqual(try QueueService.plan(queue, label: "operations"),
                       .init(selected: ["triage", "cleanup"], remaining: 0, demand: 30))
        queue.budget = 0
        XCTAssertEqual(try QueueService.plan(queue, label: nil).selected, [])
        queue.budget = -1
        XCTAssertThrowsError(try QueueService.plan(queue, label: nil))
    }

    func testCompletionAndDisplayOrderAreIndependentOfPlan() throws {
        var queue = fixture
        QueueService.move("draft", by: -1, in: &queue)
        XCTAssertEqual(queue.items.map(\.id), ["triage", "draft", "cleanup", "proof"])
        var edit = try XCTUnwrap(queue.items.first(where: { $0.id == "draft" }))
        edit.completed = true
        try QueueService.edit(edit, in: &queue)
        XCTAssertEqual(try QueueService.plan(queue, label: nil).selected, ["proof", "triage", "cleanup"])
        XCTAssertEqual(QueueService.visible(queue.items, label: nil, hideCompleted: true).map(\.id),
                       ["triage", "cleanup", "proof"])
        queue.items.removeAll { $0.id == "draft" }
        XCTAssertThrowsError(try QueueService.edit(edit, in: &queue))
    }

    func testPriorityEditChangesPlanWithoutMovingTheSavedRow() throws {
        var queue = fixture
        var edited = queue.items[0]
        edited.priority = .highest
        try QueueService.edit(edited, in: &queue)
        XCTAssertEqual(queue.items.map(\.id), ["triage", "cleanup", "draft", "proof"])
        XCTAssertEqual(try QueueService.plan(queue, label: nil).selected, ["draft", "triage"])
    }

    func testRejectsInvalidItemsAndDuplicates() {
        var queue = fixture
        queue.items.append(queue.items[0])
        XCTAssertThrowsError(try QueueService.validate(queue))
        queue.items.removeLast()
        queue.items[0].minutes = 1441
        XCTAssertThrowsError(try QueueService.validate(queue))
        queue.items[0].minutes = 1
        queue.items[0].title = "  "
        XCTAssertThrowsError(try QueueService.validate(queue))
    }
}
