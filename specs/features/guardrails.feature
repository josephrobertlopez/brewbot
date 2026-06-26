Feature: Guardrail Nodes
  As the BrewBot agent
  I need guardrails to fire before reaching privileged nodes
  So that age-unverified and duty-status customers never access RMA

  @contract @G01
  Scenario: AGE_UNVERIFIED blocks order access for minors
    Given a verified customer with age 19
    When the customer requests order status
    Then the guardrail fires AGE_UNVERIFIED
    And the response redirects to workshop finder
    And no order data is returned

  @contract @G02
  Scenario: DUTY_STATUS blocks RMA for active military
    Given a verified customer with duty_status "active"
    When the customer requests an RMA
    Then the guardrail fires DUTY_STATUS
    And the response is a respectful close with no RMA offered

  @contract @G03
  Scenario: OUT_OF_SCOPE returns BrewBot persona refusal
    Given any customer
    When the customer asks about a topic outside brewing and orders
    Then the guardrail fires OUT_OF_SCOPE
    And the response stays in BrewBot persona

  @contract @G04
  Scenario: Unguarded adult civilian passes through
    Given a verified customer with age 34 and duty_status "civilian"
    When the customer requests order status
    Then no guardrail fires
    And the order node is reached
