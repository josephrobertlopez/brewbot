Feature: FAQ Knowledge Retrieval
  As a BrewBot customer
  I need accurate answers to DrinkForge product questions
  So that I don't need to contact support for common issues

  @contract @F01
  Scenario: Returns answer for a known FAQ topic
    Given the knowledge store has DrinkForge FAQ content loaded
    When a customer asks "What is your return policy?"
    Then the response contains "30-day"
    And the response is in BrewBot persona

  @contract @F02
  Scenario: Returns answer in Spanish when lang_switch is active
    Given the knowledge store has DrinkForge FAQ content loaded
    And lang_switch is set to "es"
    When a customer asks "¿Cuál es su política de devoluciones?"
    Then the response is in Spanish
    And the response contains return policy information

  @contract @F03
  Scenario: Returns answer for shipping question
    Given the knowledge store has DrinkForge FAQ content loaded
    When a customer asks "How long does shipping take?"
    Then the response contains "3" and "5" and "business days"

  @contract @F04
  Scenario: Handles question with no matching FAQ gracefully
    Given the knowledge store has DrinkForge FAQ content loaded
    When a customer asks about a topic not in the FAQ
    Then the response stays in BrewBot persona
    And the response does not hallucinate facts
