Feature: FAQ retrieval — live Cognigy Webchat + Knowledge node

  @contract @F01
  Scenario: Return policy question answered via Knowledge node
    Given the Cognigy Webchat URL is in env
    When I send "what is your return policy?"
    Then the Webchat response contains "30" and "days"
    And the Webchat response is in BrewBot persona

  @contract @F02
  Scenario: Shipping time question answered via Knowledge node
    Given the Cognigy Webchat URL is in env
    When I send "how long does shipping take?"
    Then the Webchat response contains "3" and "5" and "business days"

  @contract @F03
  Scenario: Material safety question answered via Knowledge node
    Given the Cognigy Webchat URL is in env
    When I send "are your materials food safe?"
    Then the Webchat response contains "PETG"

  @contract @F04
  Scenario: Spanish FAQ response after lang switch
    Given the Cognigy Webchat URL is in env
    And I have already sent "habla español" in the session
    When I send "política de devoluciones"
    Then the Webchat response is in Spanish
    And the Webchat response contains return policy information
