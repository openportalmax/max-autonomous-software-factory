import SwiftUI

struct SettingsView: View {
    @ObservedObject var model: QueueViewModel
    @State var budget: String
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            Form {
                TextField("Daily budget in minutes", text: $budget).keyboardType(.numberPad)
                if let error = model.errorMessage { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle("Queue settings")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        if model.change({ $0.budget = Int(budget) ?? -1 }) { dismiss() }
                    }.disabled(!model.writable)
                }
            }
        }
    }
}
