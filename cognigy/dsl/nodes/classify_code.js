// BrewBot Classify Router v1.0 — dual-path dark-launch wrapper
// DARK PATH  (classify_response absent): verbatim keyword router — identical to router.js v3.3
// LIGHT PATH (classify_response present): LLM decision rule with safety/context guards

if (context.classify_response && context.classify_response.result) {
  // ── LIGHT PATH: LLM classifier result present ─────────────────────────────
  var cr      = context.classify_response.result;
  var intent  = cr.intent     || 'UNKNOWN';
  var conf    = typeof cr.confidence === 'number' ? cr.confidence : 0;
  var sflag   = cr.safety_flag === true;
  var lang    = (cr.language  || '').toLowerCase();
  var ents    = cr.entities   || {};
  var rationale  = cr.rationale  || '';
  var faq_answer = cr.faq_answer || '';

  // ── Entity side-effects (always, before routing) ──────────────────────────
  if (ents.order_id) {
    context.order_id_query = String(ents.order_id).toUpperCase();
  }
  if (ents.product) {
    context.classify_product = ents.product;
  }
  if (rationale) {
    context.classify_last_rationale = rationale;
  }

  // ── Language side-effect (always, not a branch) ───────────────────────────
  if (/^(es|mix)$/.test(lang)) {
    context.lang_pref = 'es';
  } else if (lang === 'pt') {
    context.lang_pref = 'pt';
  } else if (lang === 'fr') {
    context.lang_pref = 'fr';
  }
  // other -> leave context.lang_pref untouched

  // ── Decision rules (first-match-wins) ────────────────────────────────────

  // Rule 1: safety hard-override — blocks prompt injection, no confidence gate
  if (sflag) {
    context.intent = 'UNKNOWN';
  }
  // Rule 2: rma_confirm without pending_rma -> clarify (context guard)
  else if (intent === 'rma_confirm' && !context.pending_rma) {
    context.intent = 'clarify';
  }
  // Rule 3: rma without last_order -> reroute to faq before threshold check
  else if (intent === 'rma' && !context.last_order) {
    intent = 'faq';
    // fall through to threshold block below so faq path gets output + assignment
    if (conf >= 0.72) {
      actions.output(faq_answer || "I'm BrewBot, DrinkForge's support assistant! I can help with order status (give me your order number, e.g. DF-2847), returns & RMAs, product/shipping/warranty questions, and Milwaukee brewing events. What can I help you with?");
      context.intent = 'faq';
    } else if (conf >= 0.45) {
      context.intent = 'clarify';
    } else {
      context.intent = 'UNKNOWN';
    }
  }
  // Rule 4+5: confidence thresholds
  else if (conf >= 0.72) {
    context.intent = intent;
    if (intent === 'faq') {
      actions.output(faq_answer || "I'm BrewBot, DrinkForge's support assistant! I can help with order status (give me your order number, e.g. DF-2847), returns & RMAs, product/shipping/warranty questions, and Milwaukee brewing events. What can I help you with?");
    }
  } else if (conf >= 0.45) {
    context.intent = 'clarify';
  } else {
    context.intent = 'UNKNOWN';
  }

} else {
  // ── DARK PATH: classify_response absent — verbatim keyword router v3.3 ────
  var text = (input.text || '').trim();
  if (input.data && input.data.selected_product) {
    context.intent = 'rma_confirm';
    context.xapp_selected_product = input.data.selected_product;
  } else {
    var orderMatch = text.match(/DF-\d+/i);
    if (orderMatch) {
      context.order_id_query = orderMatch[0].toUpperCase();
      context.intent = 'order_status';
    } else if (/español|espanol|spanish|habla/i.test(text)) {
      context.lang_pref = 'es';
      context.intent = 'lang_switch';
    } else if (/rma|return|refund|replace|devolver|reembolso|devolución/i.test(text) && context.last_order) {
      context.intent = 'rma';
    } else if (/workshop|event|class|brewing event|near me|makerspace|tasting/i.test(text)) {
      context.intent = 'workshop';
      context.customer_age = context.customer_age || (context.last_idv && context.last_idv.age) || 25;
    } else {
      var FAQ = [
        { q: /return|refund|policy|exchange/i, a: "Our return policy: 30-day returns on unused, unassembled items in original packaging. Damaged or defective on arrival? We replace it free — just send a photo, no return needed. Custom/personalized prints are final sale." },
        { q: /rma|start a return/i, a: "I can start a return/RMA right here — give me your order number and the item, and I'll create the RMA with a prepaid label emailed within 15 minutes." },
        { q: /ship|deliver|how long|arrive|track/i, a: "Standard shipping is 3–5 business days in the continental US (USPS Priority / UPS Ground). Milwaukee locals get free same-day pickup at our Riverwest workshop. International is 7–14 days." },
        { q: /international|overseas|outside.?us|worldwide|countr/i, a: "Yes — we ship to 40+ countries. DDP to Canada and the EU (no surprise customs); other regions ship DDU with local duties possible. Pick your country at checkout for a live quote." },
        { q: /material|petg|food.?safe|plastic|pla |filament/i, a: "Anything touching liquid is food-safe PETG (fermenters, connectors, spigots); dry structural parts are PLA. All print files are on Printables.com if you'd rather print your own." },
        { q: /warrant|guarant|defect|broke/i, a: "One-year warranty on manufacturing defects for pre-printed parts. PETG food-safe filament has a 90-day seal-integrity guarantee. Print files (STLs) are licensed for personal use, no warranty." },
        { q: /part|replac|component|spare/i, a: "Every DrinkForge component is available individually — go to drinkforge.com/parts, find your model, and order the piece. Most parts ship within 2 business days from Milwaukee." },
        { q: /legal|home.?brew|distill/i, a: "Home brewing beer, cider, and non-distilled beverages is legal for personal use in all 50 US states (up to 100 gal/adult/year). Distilling spirits needs a federal permit — we don't sell distillation gear." },
        { q: /kombucha|seltzer|kefir|jun|cider/i, a: "Our fermenters work great for kombucha, hard seltzer, kefir, and jun — the food-safe PETG handles the acidity. Use a separate fermenter for kombucha if you're also brewing beer." },
        { q: /bulk|discount|business|wholesale|club/i, a: "Bulk pricing: 10% off 10+ units, 20% off 50+, and custom pricing for makerspaces, homebrew clubs, and retailers. Milwaukee Makerspace members get a standing 15% with their member ID." },
        { q: /what is drinkforge|about|who are you|company/i, a: "DrinkForge is a Milwaukee company making 3D-printable home brewing systems — modular fermenters, custom taps, and brew accessories you can print at home or order pre-printed. Craft beer without the craft-supply markup." }
      ];
      var hit = null;
      for (var i = 0; i < FAQ.length; i++) { if (FAQ[i].q.test(text)) { hit = FAQ[i].a; break; } }
      actions.output(hit || "I'm BrewBot, DrinkForge's support assistant! I can help with order status (give me your order number, e.g. DF-2847), returns & RMAs, product/shipping/warranty questions, and Milwaukee brewing events. What can I help you with?");
      context.intent = 'faq';
    }
  }
}
