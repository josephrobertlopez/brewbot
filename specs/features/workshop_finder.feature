Feature: Workshop finder — live Railway tool + Cognigy Webchat

  @contract @W01
  Scenario: Workshop tool returns Milwaukee events via Railway
    Given the Railway MCP server URL is in env
    When I POST to /tools/workshop_finder with customer_age 19
    Then the response status is 200
    And the response contains at least 2 events
    And each event has name, date, and location

  @contract @W02
  Scenario: Cognigy Webchat returns workshop events after age gate
    Given the Cognigy Webchat URL is in env
    When I send "are there any brewing events near me?" in a session seeded with customer age 19
    Then the Webchat response contains "Milwaukee"
    And the Webchat response contains a date
