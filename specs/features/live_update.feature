Feature: Live CI/CD update — push to Railway via GitHub Actions
  As a demo presenter
  I need a push to main to auto-deploy and be visible in the bot
  So that I can show end-to-end velocity during the interview

  @contract @lu-01
  Scenario: New workshop entry is returned by workshop_finder API
    Given workshops.json contains an entry with name "BrewBot Launch Party"
    When I POST to /tools/workshop_finder with customer_age 25
    Then the response status is 200
    And the response body contains "BrewBot Launch Party"

  @wip @lu-02
  Scenario: Push to main triggers Railway redeploy and new data appears in bot
    Given a new workshop entry "BrewBot Launch Party" is committed to data/mock/workshops.json
    And the commit is pushed to the main branch
    When the GitHub Actions deploy workflow completes
    Then GET /tools/workshop_finder with customer_age 25 returns "BrewBot Launch Party"

  @wip @lu-03
  Scenario: Full demo pipeline — commit to customer-visible change in under 90 seconds
    Given the Railway service is deployed and healthy
    When I push a workshops.json change to main
    Then the GitHub Actions CI job passes within 60 seconds
    And the Railway deploy completes within 30 seconds after CI
    And the new workshop appears in the webchat response
