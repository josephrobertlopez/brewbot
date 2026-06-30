// BrewBot Clarify — maps classify_last_rationale to a canned question
var rationale = context.classify_last_rationale || '';
var lang = context.lang_pref || 'en';

var MAP_EN = {
  order:    "I want to make sure I help correctly — are you asking about an order status, a return, or something else?",
  rma:      "Just to clarify — are you looking to start a return/RMA, or do you have a question about our return policy?",
  workshop: "Are you asking about our Milwaukee brewing workshops, or would you like help with an order or return?",
  faq:      "I want to make sure I help correctly — are you asking about an order, a return, or our workshops?",
  ambig:    "I want to make sure I help correctly — are you asking about an order, a return, or our workshops?",
  multi:    "It looks like you might be asking about a few things at once — could you let me know which is most important: your order, a return, or something else?"
};

var MAP_ES = {
  order:    "Quiero asegurarme de ayudarle bien — ¿está preguntando por el estado de un pedido, por una devolución, o por algo más?",
  rma:      "Solo para confirmar — ¿desea iniciar una devolución o tiene una pregunta sobre nuestra política de devoluciones?",
  workshop: "¿Está preguntando por nuestros talleres de elaboración en Milwaukee, o necesita ayuda con un pedido o devolución?",
  faq:      "Quiero asegurarme de ayudarle correctamente — ¿está preguntando sobre un pedido, una devolución o nuestros talleres?",
  ambig:    "Quiero asegurarme de ayudarle correctamente — ¿está preguntando sobre un pedido, una devolución o nuestros talleres?",
  multi:    "Parece que hay varias preguntas a la vez — ¿podría decirme cuál es lo más importante: su pedido, una devolución, u otra cosa?"
};

var MAP = lang === 'es' ? MAP_ES : MAP_EN;

// Derive a bucket key from the rationale string
var key = 'ambig';
if (/order|status|track/i.test(rationale))     { key = 'order'; }
else if (/rma|return|refund|replace/i.test(rationale)) { key = 'rma'; }
else if (/workshop|event|class|brew/i.test(rationale)) { key = 'workshop'; }
else if (/faq|policy|ship|material/i.test(rationale))  { key = 'faq'; }
else if (/multi|ambig|unclear/i.test(rationale))       { key = 'multi'; }

actions.output(MAP[key] || MAP.ambig);
