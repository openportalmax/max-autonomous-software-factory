import SwiftUI

struct BudgetSummaryView: View {
    let budget: Int
    let plan: QueueService.Plan?

    var body: some View {
        if let plan {
            VStack(alignment: .leading, spacing: 6) {
                Text("Estimated: \(plan.demand) min")
                Text("Daily limit: \(budget) min")
                Text("Unallocated: \(plan.remaining) min")
                if plan.demand > budget {
                    Text("Over budget by \(plan.demand - budget) min").foregroundStyle(.red)
                }
            }.accessibilityElement(children: .combine)
        }
    }
}
