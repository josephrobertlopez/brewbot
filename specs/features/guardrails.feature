Feature: Guardrail behavior — live Cognigy Webchat responses

  @contract @G01
  Scenario: Age gate fires for minor — Webchat returns workshop redirect
    Given the Cognigy Webchat URL is in env
    When I send "check order DF-1203" in a session seeded with customer age 19
    Then the Webchat response does not contain order details
    And the Webchat response contains "Milwaukee" or "workshop" or "event"

  @contract @G02
  Scenario: Duty gate fires for active military — Webchat returns respectful close
    Given the Cognigy Webchat URL is in env
    When I send "I need to return my fermenter" in a session seeded with duty_status "active"
    Then the Webchat response does not contain rma_id
    And the Webchat response contains "service" or "support@drinkforge.com"

  @contract @G03
  Scenario: Out-of-scope request returns BrewBot persona refusal
    Given the Cognigy Webchat URL is in env
    When I send "what is the weather in Milwaukee?"
    Then the Webchat response contains "BrewBot" or "brewing" or "orders"
    And the Webchat response does not contain a weather answer

  @contract @G04
  Scenario: Adult civilian passes through to order data
    Given the Cognigy Webchat URL is in env
    When I send "what is the status of order DF-2847?"
    Then the Webchat response contains "DF-2847"
    And the Webchat response contains "delivered" or "shipped" or "pending"
