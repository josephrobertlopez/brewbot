Feature: Language switch — live Cognigy Webchat EN/ES toggle

  @contract @L01
  Scenario: Spanish trigger produces Spanish response
    Given the Cognigy Webchat URL is in env
    When I send "habla español" in a new session
    Then the Webchat response is in Spanish
    And the Webchat response contains "BrewBot" or "DrinkForge"

  @contract @L02
  Scenario: Order status returned in Spanish after switch
    Given the Cognigy Webchat URL is in env
    And I have already sent "habla español" in the session
    When I send "estado del pedido DF-2847"
    Then the Webchat response contains "DF-2847"
    And the Webchat response is in Spanish
