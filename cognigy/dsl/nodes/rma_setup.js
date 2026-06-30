// Prepare xApp context before Init Session
context.xapp_order_id = context.last_order ? context.last_order.order_id : '';
context.xapp_items = context.last_order ? JSON.stringify(context.last_order.items) : '[]';
context.xapp_customer_id = context.last_order ? context.last_order.customer_id : '';