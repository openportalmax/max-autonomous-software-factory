import XCTest

final class QueuePlannerUITests: XCTestCase {
    override func setUp() { continueAfterFailure = false }

    private func app() -> XCUIApplication {
        let app = XCUIApplication()
        app.launchArguments = ["--ui-test-store=\(UUID().uuidString)"]
        app.launch()
        return app
    }

    private func add(_ title: String, to app: XCUIApplication) {
        app.buttons["add-item"].tap()
        let field = app.textFields["item-title"]
        field.tap()
        field.typeText(title)
        app.buttons["save-item"].tap()
    }

    func testLaunchAndRejectEmptyTitle() {
        let app = app()
        XCTAssertTrue(app.navigationBars["Queue Planner"].exists)
        app.buttons["add-item"].tap()
        app.buttons["save-item"].tap()
        XCTAssertTrue(app.textFields["item-title"].exists)
        XCTAssertTrue(app.staticTexts["Enter a title and a whole number from 1 to 1440 minutes."].exists)
    }

    func testEditedQueueRestoresInSavedOrderAfterTermination() {
        let app = app()
        add("Alpha", to: app)
        add("Beta", to: app)
        app.buttons["item-Beta"].tap()
        let title = app.textFields["item-title"]
        title.tap()
        title.typeText(" updated")
        app.buttons["save-item"].tap()
        let alpha = app.buttons["item-Alpha"]
        let beta = app.buttons["item-Beta updated"]
        XCTAssertTrue(beta.waitForExistence(timeout: 5))
        app.buttons["Move Beta updated up"].tap()
        XCTAssertLessThan(beta.frame.minY, alpha.frame.minY)
        app.terminate()
        app.launch()
        XCTAssertTrue(beta.waitForExistence(timeout: 5))
        XCTAssertLessThan(beta.frame.minY, alpha.frame.minY)
    }
}
