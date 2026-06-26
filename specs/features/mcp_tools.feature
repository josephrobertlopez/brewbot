Feature: MCP tool endpoints — live Railway connectivity

  @contract @C01
  Scenario: verify_identity returns verified for DF-2847
    Given the Railway MCP server URL is in env
    When I POST to /tools/verify_identity with order_id "DF-2847" and email "miguel@example.com"
    Then the response status is 200
    And the response contains verified true
    And the response contains customer_id
    And the response contains age

  @contract @C02
  Scenario: get_order returns order for verified customer cust-001
    Given the Railway MCP server URL is in env
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-001"
    Then the response status is 200
    And the response contains order_id "DF-2847"
    And the response contains product details

  @contract @C03
  Scenario: get_order returns 403 for mismatched customer
    Given the Railway MCP server URL is in env
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-999"
    Then the response status is 403

  @contract @C04
  Scenario: create_rma returns an RMA id for delivered order
    Given the Railway MCP server URL is in env
    When I POST to /tools/create_rma with order_id "DF-2847" and customer_id "cust-001" and product "DrinkForge Starter Kit" and reason "Customer requested return"
    Then the response status is 200
    And the response contains rma_id

  @contract @C05
  Scenario: log_decision returns 200
    Given the Railway MCP server URL is in env
    When I POST to /tools/log_decision with session_id "test-001" and node "guardrail" and intent "order_status"
    Then the response status is 200

  @contract @C06
  Scenario: health endpoint is reachable on Railway
    Given the Railway MCP server URL is in env
    When I GET /health
    Then the response status is 200
