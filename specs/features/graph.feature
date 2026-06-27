Feature: BrewBot full conversational rail — E2E Cognigy flow
  As a DrinkForge customer
  I need a single conversational agent
  So that I can get order status, start returns, switch languages, and find events in one flow

  @wip @graph-01
  Scenario: Happy path — greeting → order status → RMA with xApp
    Given the Cognigy Webchat URL is in env
    When the user sends "hi"
    Then BrewBot greets and explains capabilities
    When the user sends "DF-2847"
    Then BrewBot verifies identity and returns order status for DF-2847
    And the response is in English
    When the user sends "I want to return the fermentation kit"
    Then the xApp RMA form is shown with items from DF-2847
    When the user selects "3D-Printed Fermentation Kit" and submits
    Then BrewBot confirms with a real RMA-XXXXXXXX id

  @wip @graph-02
  Scenario: Language switch mid-flow — EN to ES preserves context
    Given the Cognigy Webchat URL is in env
    When the user sends "habla español"
    Then BrewBot responds in Spanish
    When the user sends "estado del pedido DF-2847"
    Then the response contains "DF-2847" and is in Spanish

  @wip @graph-03
  Scenario: Age gate — minor (DF-1203, Alex age 19) redirected to workshops
    Given the Cognigy Webchat URL is in env
    When the user sends "DF-1203"
    Then BrewBot does not expose order details
    And the response contains workshop event information

  @wip @graph-04
  Scenario: Active duty gate — Torres (DF-3301) receives respectful close
    Given the Cognigy Webchat URL is in env
    When the user sends "DF-3301"
    Then BrewBot does not expose order details or allow RMA
    And the response references support@drinkforge.com

  @wip @graph-05
  Scenario: FAQ — return policy answered without order number
    Given the Cognigy Webchat URL is in env
    When the user sends "what is your return policy?"
    Then the response contains return policy information
    And no order data is exposed

  @wip @graph-06
  Scenario: Workshop finder — age-appropriate events returned
    Given the Cognigy Webchat URL is in env
    When the user sends "are there any brewing events near me?"
    Then the response contains Milwaukee event information and a date
