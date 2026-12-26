import SwiftUI

struct QueueEditorView: View {
    @ObservedObject var model: QueueViewModel
    @State var item: QueueItem
    @State private var minutes = ""
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                TextField("Title", text: $item.title).accessibilityIdentifier("item-title")
                TextField("Label", text: $item.label)
                Picker("Priority", selection: $item.priority) {
                    ForEach(QueuePriority.allCases, id: \.self) { priority in
                        Text(String(priority.rawValue)).tag(priority)
                    }
                }
                TextField("Estimated minutes", text: $minutes)
                    .keyboardType(.numberPad).accessibilityIdentifier("item-minutes")
                Toggle("Completed", isOn: $item.completed)
                if let error = model.errorMessage { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle("Queue item")
            .onAppear { minutes = String(item.minutes) }
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        item.minutes = Int(minutes) ?? 0
                        if model.change({ snapshot in
                            if snapshot.items.contains(where: { $0.id == item.id }) {
                                try QueueService.edit(item, in: &snapshot)
                            } else {
                                snapshot.items.append(item)
                            }
                        }) { dismiss() }
                    }.disabled(!model.writable).accessibilityIdentifier("save-item")
                }
            }
        }
    }
}
