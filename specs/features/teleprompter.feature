Feature: Teleprompter demo UI
  As a demo presenter
  I need a two-pane teleprompter showing script + webchat
  So that I can run the FDE demo without notes

  @contract @tp-01
  Scenario: Teleprompter page is served by local HTTP server
    Given python3 -m http.server 60080 is running from the demo/ directory
    When I GET http://localhost:60080/teleprompter.html
    Then the response status is 200
    And the response body contains "BrewBot"

  @contract @tp-02
  Scenario: Webchat URL is injected via URL param
    Given the page loads with ?webchat=https://example.com/chat
    When the page renders
    Then the iframe src attribute equals https://example.com/chat
