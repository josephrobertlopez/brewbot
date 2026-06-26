Feature: RMA creation — live Railway → Airtable

  @contract @R01
  Scenario: RMA created for delivered order DF-2847
    Given the Railway MCP server URL is in env
    When I POST to /tools/create_rma with order_id "DF-2847" and customer_id "cust-001" and product "3D-Printed Fermentation Kit" and reason "Customer requested return"
    Then the response status is 200
    And the response contains rma_id
    And the rma_id starts with "RMA-"

  @contract @R02
  Scenario: RMA blocked for active-duty customer DF-3301
    Given the Railway MCP server URL is in env
    When I POST to /tools/create_rma with order_id "DF-3301" and customer_id "cust-003" and product "Commercial Fermentation Chamber" and reason "Defective"
    Then the response status is 403

  @contract @R03
  Scenario: RMA blocked for non-delivered order DF-1203
    Given the Railway MCP server URL is in env
    When I POST to /tools/create_rma with order_id "DF-1203" and customer_id "cust-002" and product "Home Brew Starter Kit" and reason "Changed mind"
    Then the response status is 422
