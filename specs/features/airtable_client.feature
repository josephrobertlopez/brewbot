Feature: Airtable connectivity — live base reads
  @wip @AT01
  Scenario: Fetch order DF-2847 from Airtable
    Given the Airtable API key and base ID are in env
    When I fetch order "DF-2847" from Airtable
    Then the record contains order_id "DF-2847"
    And the record contains customer_id "C-0042"
    And the record contains status "delivered"

  @wip @AT02
  Scenario: Fetch order DF-1203 from Airtable
    Given the Airtable API key and base ID are in env
    When I fetch order "DF-1203" from Airtable
    Then the record contains order_id "DF-1203"
    And the record contains customer age 19

  @wip @AT03
  Scenario: Fetch order DF-3301 from Airtable
    Given the Airtable API key and base ID are in env
    When I fetch order "DF-3301" from Airtable
    Then the record contains order_id "DF-3301"
    And the record contains duty_status "active"

  @wip @AT04
  Scenario: Unknown order returns empty
    Given the Airtable API key and base ID are in env
    When I fetch order "DF-9999" from Airtable
    Then no record is returned
