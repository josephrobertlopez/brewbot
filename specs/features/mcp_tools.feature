Feature: MCP Tool Endpoints
  As Cognigy's MCP Tool node
  I need four discoverable tools on the MCP server
  So that the agent can verify identity, fetch orders, create RMAs, and log decisions

  @contract @C01
  Scenario: verify_identity returns verified for a known customer
    Given the MCP server is running
    When I POST to /tools/verify_identity with order_id "DF-2847" and email "miguel@example.com"
    Then the response contains verified true
    And the response contains customer_id
    And the response contains age

  @contract @C02
  Scenario: get_order returns order for a verified customer
    Given the MCP server is running
    And customer "cust-001" is verified
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-001"
    Then the response contains order_id "DF-2847"
    And the response contains product details

  @contract @C03
  Scenario: get_order returns 403 for mismatched customer
    Given the MCP server is running
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-999"
    Then the response status is 403

  @contract @C04
  Scenario: create_rma returns an RMA id
    Given the MCP server is running
    When I POST to /tools/create_rma with valid order and item details
    Then the response contains rma_id

  @contract @C05
  Scenario: log_decision returns 200
    Given the MCP server is running
    When I POST to /tools/log_decision with a valid decision payload
    Then the response status is 200
