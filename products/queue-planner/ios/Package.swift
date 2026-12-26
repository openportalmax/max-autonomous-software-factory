// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "QueuePlanner",
    targets: [
        .target(name: "QueuePlanner", path: "QueuePlanner",
                exclude: ["App", "Views", "ViewModels", "Resources"],
                sources: ["Models", "Services", "Persistence"]),
        .testTarget(name: "QueuePlannerTests", dependencies: ["QueuePlanner"], path: "QueuePlannerTests")
    ]
)
