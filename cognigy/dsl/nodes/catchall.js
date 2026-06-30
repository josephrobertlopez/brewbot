// BrewBot Lang Switch + Catch-all
var intent = context.intent;
if (intent === 'lang_switch') {
  if (context.last_order) {
    actions.output('¡Con gusto! Continuando con su pedido **' + context.last_order.order_id + '**. ¿Le gustaría iniciar una devolución (RMA)?');
  } else {
    actions.output('¡Por supuesto! Soy BrewBot, el asistente de DrinkForge. ¿Cuál es su número de pedido?');
  }
} else {
  actions.output("I'm BrewBot, DrinkForge's support assistant! I can help with:\\n- **Order status** — give me your order number (e.g. DF-2847)\\n- **Returns & RMAs** — I'll create the label instantly\\n- **FAQ** — shipping, materials, warranty\\n- **Milwaukee brewing events** — workshops near you\\n\\nWhat can I help you with?");
}
