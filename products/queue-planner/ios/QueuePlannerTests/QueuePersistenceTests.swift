import Foundation
import XCTest
@testable import QueuePlanner

final class QueuePersistenceTests: XCTestCase {
    private func withStore(_ test: (QueueStore) throws -> Void) throws {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        defer { try? FileManager.default.removeItem(at: url) }
        try test(QueueStore(directory: url))
    }

    func testEmptySaveAndRelaunchPreservesOrderAndEdit() throws {
        try withStore { store in
            guard case .empty = try store.load() else { return XCTFail("Expected empty") }
            var queue = QueueSnapshot(items: [
                QueueItem(id: "a", title: "First", priority: .medium, minutes: 1, label: ""),
                QueueItem(id: "b", title: "Second", priority: .lowest, minutes: 5, label: "ops")
            ])
            try store.save(queue)
            QueueService.move("b", by: -1, in: &queue)
            queue.items[0].title = "Edited"
            try store.save(queue)
            let reopened = QueueStore(directory: store.directory)
            guard case .current(let state) = try reopened.load() else { return XCTFail("Expected saved queue") }
            XCTAssertEqual(state, queue)
        }
    }

    func testCorruptionRequiresExplicitRestoreAndOriginalBytesAreRetained() throws {
        try withStore { store in
            let previous = QueueSnapshot(budget: 65)
            let latest = QueueSnapshot(budget: 10)
            try store.save(previous)
            try store.save(latest)
            let damaged = Data("{".utf8)
            try damaged.write(to: store.primary)
            guard case .recoverable(let backup) = try store.load() else { return XCTFail("Expected backup") }
            XCTAssertEqual(backup, previous)
            XCTAssertThrowsError(try store.save(latest))
            XCTAssertEqual(try Data(contentsOf: store.primary), damaged)
            XCTAssertEqual(try store.restore(), previous)
            guard case .current(let restored) = try store.load() else { return XCTFail("Expected restored queue") }
            XCTAssertEqual(restored, previous)
            let preserved = try XCTUnwrap(FileManager.default.contentsOfDirectory(at: store.directory,
                                 includingPropertiesForKeys: nil).first { $0.lastPathComponent.hasPrefix("queue.damaged-") })
            XCTAssertEqual(try Data(contentsOf: preserved), damaged)
        }
    }

    func testMissingPrimaryUsesBackupAndNoBackupDoesNotOverwriteCorruption() throws {
        try withStore { store in
            try store.save(QueueSnapshot())
            let damaged = Data("corrupt".utf8)
            try damaged.write(to: store.primary)
            XCTAssertThrowsError(try store.load())
            XCTAssertEqual(try Data(contentsOf: store.primary), damaged)
        }
        try withStore { store in
            let previous = QueueSnapshot(budget: 65)
            try store.save(previous)
            try store.save(QueueSnapshot(budget: 10))
            try FileManager.default.removeItem(at: store.primary)
            guard case .recoverable(let recovered) = try store.load() else { return XCTFail("Expected backup") }
            XCTAssertEqual(recovered, previous)
        }
    }

    func testNewerVersionDoesNotFallBackAndLoseData() throws {
        try withStore { store in
            try store.save(QueueSnapshot())
            try store.save(QueueSnapshot(budget: 10))
            let newer = Data(#"{"version":2,"differentSchema":true}"#.utf8)
            try newer.write(to: store.primary)
            XCTAssertThrowsError(try store.load()) { error in
                guard case QueueError.unsupportedVersion = error else { return XCTFail("Unexpected error: \(error)") }
            }
            XCTAssertThrowsError(try store.restore())
            XCTAssertEqual(try Data(contentsOf: store.primary), newer)
        }
    }
}
