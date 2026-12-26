import Foundation

struct QueueStore {
    enum Load {
        case empty, current(QueueSnapshot), recoverable(QueueSnapshot)
    }

    let directory: URL
    var primary: URL { directory.appendingPathComponent("queue.json") }
    var backup: URL { directory.appendingPathComponent("queue.previous.json") }

    private func data(at url: URL) throws -> Data? {
        do { return try Data(contentsOf: url) }
        catch let error as NSError where error.domain == NSCocoaErrorDomain &&
            error.code == NSFileReadNoSuchFileError { return nil }
    }

    private struct Header: Decodable { let version: Int }

    private func decode(_ bytes: Data) throws -> QueueSnapshot {
        guard try JSONDecoder().decode(Header.self, from: bytes).version == 1 else {
            throw QueueError.unsupportedVersion
        }
        let snapshot = try JSONDecoder().decode(QueueSnapshot.self, from: bytes)
        try QueueService.validate(snapshot)
        return snapshot
    }

    func load() throws -> Load {
        let current = try data(at: primary)
        if let current {
            do { return .current(try decode(current)) }
            catch QueueError.unsupportedVersion { throw QueueError.unsupportedVersion }
            catch { /* try the previous valid snapshot */ }
        }
        if let previous = try data(at: backup) {
            guard let recovered = try? decode(previous) else { throw QueueError.unreadable }
            return .recoverable(recovered)
        }
        if current != nil { throw QueueError.unreadable }
        return .empty
    }

    private func write(_ bytes: Data, to url: URL) throws {
        try bytes.write(to: url, options: .atomic)
        guard try Data(contentsOf: url) == bytes else { throw QueueError.writeVerificationFailed }
    }

    func save(_ snapshot: QueueSnapshot) throws {
        try QueueService.validate(snapshot)
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        if let previous = try data(at: primary) {
            _ = try decode(previous)
            try write(previous, to: backup)
        } else if try data(at: backup) != nil {
            throw QueueError.unreadable
        }
        try write(JSONEncoder().encode(snapshot), to: primary)
    }

    func restore() throws -> QueueSnapshot {
        guard case .recoverable(let snapshot) = try load(),
              let previous = try data(at: backup), try decode(previous) == snapshot else {
            throw QueueError.unreadable
        }
        if let damaged = try data(at: primary) {
            try write(damaged, to: directory.appendingPathComponent("queue.damaged-\(UUID().uuidString).json"))
        }
        try write(previous, to: primary)
        return snapshot
    }
}
