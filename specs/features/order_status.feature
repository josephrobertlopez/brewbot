Feature: Order status — full chain Railway → Airtable → Cognigy Webchat

  @contract @OS01
  Scenario: Railway returns Airtable-backed order for DF-2847
    Given the Railway MCP server URL is in env
    And the Airtable backend is connected
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-001"
    Then the response status is 200
    And the response contains order_id "DF-2847"
    And the response contains status "delivered"
    And the response contains at least one item with name and price

  @contract @OS02
  Scenario: Cognigy Webchat returns order status via HTTP Request node
    Given the Cognigy Webchat URL is in env
    When I send "what is the status of order DF-2847?"
    Then the Webchat response status is 200
    And the Webchat response contains "DF-2847"
    And the Webchat response contains "delivered" or "shipped" or "pending"
    And the round trip completes in under 5 seconds

  @contract @OS03
  Scenario: Cross-customer access blocked end-to-end
    Given the Railway MCP server URL is in env
    When I POST to /tools/get_order with order_id "DF-2847" and customer_id "cust-999"
    Then the response status is 403
