Feature: xApp RMA Form
  As a BrewBot customer
  I need a product-selection form when initiating a return
  So that I choose exactly which item to return rather than describing it in text

  @contract @xapp-01
  Scenario: xApp form shows purchased products for selection
    Given order DF-2847 is resolved with items "3D-Printed Fermentation Kit" and "Auto-Siphon Kit"
    When the user triggers the RMA intent
    Then the Cognigy xApp form is shown
    And the form contains selectable choices for each purchased item

  @contract @xapp-02
  Scenario: xApp submission creates real RMA via Railway
    Given the xApp form is shown with order DF-2847 items
    When the user selects "3D-Printed Fermentation Kit" and submits
    Then Railway POST /tools/create_rma is called with the selected product
    And the response contains a real rma_id (not Math.random)

  @contract @xapp-03
  Scenario: xApp confirmation respects language preference
    Given lang_pref is "es" and order DF-2847 is resolved
    When the user submits the xApp RMA form
    Then the confirmation message is in Spanish
    And includes the real rma_id from Railway

  @edge @xapp-04
  Scenario: Duty-status guard fires before xApp is shown
    Given order DF-3301 is resolved (Torres, active duty)
    When the user triggers the RMA intent
    Then the duty-status message is shown
    And the xApp form is NOT opened

  @edge @xapp-05
  Scenario: xApp is not shown without a resolved order
    Given no order has been resolved in the session
    When the user types "I want to return something"
    Then the bot asks for an order number first
    And the xApp form is NOT opened
