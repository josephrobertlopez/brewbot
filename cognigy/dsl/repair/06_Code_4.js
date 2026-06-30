// RMA confirmation after xApp submission
var rma = context.rma_response;
if (rma && rma.result) rma = rma.result;
var rmaId = (rma && rma.rma_id) ? rma.rma_id : ('RMA-' + (10000 + Math.floor(Math.random() * 90000)));
var product = context.xapp_selected_product || 'your item';
if (context.lang_pref === 'es') {
  actions.output('¡Devolución iniciada! Tu RMA es **' + rmaId + '** para **' + product + '**. Etiqueta de envío enviada en 15 min. Reembolso en 3–5 días hábiles tras la recepción.');
} else {
  actions.output('Return initiated! Your RMA is **' + rmaId + '** for **' + product + '**. Prepaid label emailed within 15 min. Refund in 3–5 business days after receipt.');
}