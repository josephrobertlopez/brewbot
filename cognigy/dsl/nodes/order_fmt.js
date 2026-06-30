// BrewBot Order Format + Guardrails
var rec = context.order_response.result;
var orderId = context.order_id_query;
if (!rec || !rec.order_id) {
  actions.output("I couldn't find order **" + orderId + "**. Please check your order number and try again.");
} else if (rec.customer && rec.customer.age < 21) {
  actions.output("DrinkForge brewing equipment is for adults 21+. Milwaukee Makerspace hosts monthly teen brewing workshops with Sprecher Brewery!");
} else if (rec.customer && rec.customer.duty_status === 'active') {
  actions.output("Thank you for your service, " + rec.customer.name + ". Per our policy, returns on APO/FPO orders are paused while you're on active duty. Email support@drinkforge.com when you return — we'll take care of you.");
} else {
  var items = (rec.items || []).map(function(i) { return i.name + ' ($' + i.price + ')'; }).join(', ');
  context.last_order = rec;
  context.last_idv = rec.customer;
  if (context.lang_pref === 'es') {
    actions.output('Su pedido **' + rec.order_id + '** está **' + rec.status + '**. Artículos: ' + items + '. Total: $' + rec.total + '. ¿Le gustaría iniciar una devolución (RMA)?');
  } else {
    actions.output('Your order **' + rec.order_id + '** is **' + rec.status + '**. Items: ' + items + '. Total: $' + rec.total + '. Would you like to start a return (RMA)?');
  }
}