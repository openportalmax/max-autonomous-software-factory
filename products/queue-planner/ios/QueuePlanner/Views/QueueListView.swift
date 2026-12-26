import SwiftUI

struct QueueListView: View {
    @ObservedObject var model: QueueViewModel
    @State private var editor: QueueItem?
    @State private var editingBudget = false

    var body: some View {
        NavigationStack {
            List {
                if let error = model.errorMessage {
                    Section {
                        Text(error).foregroundStyle(.red).accessibilityIdentifier("queue-error")
                        if !model.writable { Button("Reload queue", action: model.reload) }
                    }
                }
                if model.recoverable {
                    Section("Recovery") {
                        Text("Showing the previous saved queue. Restoring it keeps a copy of any damaged file.")
                        Button("Restore previous queue", action: model.restore)
                    }
                }
                Section("Budget") {
                    BudgetSummaryView(budget: model.snapshot.budget, plan: model.plan)
                    Button("Change budget") { editingBudget = true }.disabled(!model.writable)
                }
                Section("Filter") {
                    Picker("Label", selection: $model.label) {
                        Text("All labels").tag(nil as String?)
                        ForEach(model.labels, id: \.self) { label in
                            Text(label.isEmpty ? "Unlabeled" : label).tag(Optional(label))
                        }
                    }
                    Toggle("Hide completed", isOn: $model.hideCompleted)
                }
                Section("Queue") {
                    if model.visible.isEmpty { Text("No items to display") }
                    ForEach(model.visible) { item in
                        VStack(alignment: .leading) {
                            Button { editor = item } label: {
                                VStack(alignment: .leading) {
                                    Text(item.title).font(.headline)
                                    Text("Priority \(item.priority.rawValue) · \(item.minutes) min")
                                    if !item.label.isEmpty { Text(item.label) }
                                    if item.completed { Text("Completed") }
                                    else if model.plan?.selected.contains(item.id) == true { Text("In plan") }
                                }
                            }.disabled(!model.writable)
                             .accessibilityIdentifier("item-\(item.title)")
                            if model.label == nil && !model.hideCompleted && model.writable {
                                HStack {
                                    Button("Move up") { model.change { QueueService.move(item.id, by: -1, in: &$0) } }
                                        .disabled(model.snapshot.items.first?.id == item.id)
                                        .accessibilityLabel("Move \(item.title) up")
                                    Button("Move down") { model.change { QueueService.move(item.id, by: 1, in: &$0) } }
                                        .disabled(model.snapshot.items.last?.id == item.id)
                                        .accessibilityLabel("Move \(item.title) down")
                                }.buttonStyle(.borderless)
                            }
                        }.deleteDisabled(!model.writable)
                    }
                    .onDelete { indexes in
                        let ids = Set(indexes.map { model.visible[$0].id })
                        model.change { $0.items.removeAll { ids.contains($0.id) } }
                    }
                }
            }
            .navigationTitle("Queue Planner")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button("Add item") {
                        editor = QueueItem(title: "", priority: .medium, minutes: 15, label: "")
                    }.disabled(!model.writable).accessibilityIdentifier("add-item")
                }
            }
            .sheet(item: $editor) { item in QueueEditorView(model: model, item: item) }
            .sheet(isPresented: $editingBudget) {
                SettingsView(model: model, budget: String(model.snapshot.budget))
            }
        }
    }
}
