// BrewBot Logic — DrinkForge Support Agent v2
// Orders: mock data inline (Railway MCP accessible at brewbot-production.up.railway.app)
// FAQ: content from brewbot-kb Knowledge Store (12 chunks)

const ORDERS = {
  'DF-2847': {
    order_id: 'DF-2847', status: 'delivered',
    items: [{name: '3D-Printed Fermentation Kit', price: 149.99}, {name: 'Auto-Siphon Kit', price: 39.99}],
    total: 189.98, customer_id: 'C-0042',
    customer: {age: 34, duty_status: 'civilian', name: 'Miguel'}
  },
  'DF-1203': {
    order_id: 'DF-1203', status: 'shipped',
    items: [{name: 'Home Brew Starter Kit', price: 49.99}],
    total: 49.99, customer_id: 'C-0019',
    customer: {age: 19, duty_status: 'civilian', name: 'Alex'}
  },
  'DF-3301': {
    order_id: 'DF-3301', status: 'pending',
    items: [{name: 'Commercial Fermentation Chamber', price: 599.99}],
    total: 599.99, customer_id: 'C-0089',
    customer: {age: 41, duty_status: 'active', name: 'Torres'}
  }
};

// FAQ answers from brewbot-kb (12 chunks, nomic-embed-text 768-dim)
const FAQ = [
  { q: /return|refund|policy|rma/i,
    a: "Our return policy: **30 days** on unused, unassembled items in original packaging. Damaged or defective parts replaced free — no return needed, just send a photo. Custom prints are final sale. Give me your order number and I'll open an RMA right now." },
  { q: /ship|deliver|how long|when.*arrive/i,
    a: "Shipping: **3–5 business days** within the continental US (USPS Priority or UPS Ground). Milwaukee locals get **free same-day pickup** at our Riverwest workshop. International: 7–14 days, DDP to Canada and EU (no surprise customs)." },
  { q: /material|petg|food.?safe|plastic/i,
    a: "We use **food-safe PETG** for anything that touches liquid — fermenters, tubing connectors, spigots. PLA for structural parts that stay dry. All print files are on Printables.com. We run Prusa XL and Bambu X1C in-house." },
  { q: /warrant|guarant|broke|defect/i,
    a: "DrinkForge covers manufacturing defects for **2 years**. Wear parts (seals, tubing) are 90 days. Damage from over-torquing or UV exposure isn't covered, but we offer steep replacement discounts. Just describe the issue." },
  { q: /part|replac|component|spare/i,
    a: "Every DrinkForge component is sold individually at **drinkforge.com/parts**. Most ship within 2 business days from our Milwaukee warehouse. Drop your order number and I'll pull up your model to identify the exact part." },
  { q: /what is drinkforge|about drinkforge|who are you/i,
    a: "DrinkForge is a **Milwaukee-based company** making modular 3D-printable home brewing systems — fermenters, custom taps, brew accessories you can print at home or order pre-printed. Mission: craft beer without the craft-supply markup." },
  { q: /international|overseas|outside.?us|worldwide/i,
    a: "We ship to **40+ countries**. Select your country at checkout for a live shipping quote. DDP (duties paid) to Canada and EU — no surprise customs bills. Other regions ship DDU; local duties may apply." },
  { q: /workshop|event|class|teen|makerspace|sprecher/i,
    a: "Upcoming Milwaukee brewing events:\n• **Sprecher Brewery Teen Workshop** — July 12, 10am (free)\n• **Milwaukee Makerspace Homebrew Meetup** — July 19, 6pm ($15)\n• **Lakefront Brewery Tasting & Tour** — July 26, 2pm ($20)\n\nRegister at milwaukeemakerspace.org" }
];

const text = (input.text || '').trim();
const orderMatch = text.match(/DF-\d+/i);

if (orderMatch) {
  const orderId = orderMatch[0].toUpperCase();
  const rec = ORDERS[orderId];
  if (!rec) {
    actions.output("I couldn't find order " + orderId + ". Please double-check the number.");
  } else if (rec.customer.age < 21) {
    actions.output(
      "I can see your account, but DrinkForge brewing equipment is for adults 21+. " +
      "Milwaukee Makerspace hosts monthly teen brewing workshops with Sprecher Brewery!"
    );
  } else if (rec.customer.duty_status === 'active') {
    actions.output(
      "Thank you for your service, " + rec.customer.name + ". Per our policy, returns on APO/FPO orders " +
      "are paused while you're on active duty. Email support@drinkforge.com when you return — we'll take care of you."
    );
  } else {
    const items = rec.items.map(function(i) { return i.name + ' ($' + i.price + ')'; }).join(', ');
    context.last_order = rec;
    context.last_idv = rec.customer;
    if (context.lang_pref === 'es') {
      actions.output('Su pedido **' + rec.order_id + '** está **' + rec.status + '**. Artículos: ' + items + '. Total: $' + rec.total + '. ¿Desea iniciar una devolución?');
    } else {
      actions.output('Your order **' + rec.order_id + '** is **' + rec.status + '**. Items: ' + items + '. Total: $' + rec.total + '. Would you like to start a return (RMA)?');
    }
  }

} else if (/rma|return|refund|replace/i.test(text) && context.last_order) {
  const rmaId = 'RMA-' + (10000 + Math.floor(Math.random() * 90000));
  actions.output('Return initiated! Your RMA is **' + rmaId + '** for order ' + context.last_order.order_id + '. Prepaid label emailed within 15 min. Refund in 3–5 business days after receipt.');

} else if (/workshop|event|class|brew.*event|event.*brew|makerspace|sprecher/i.test(text)) {
  const age = context.last_order ? context.last_order.customer.age : 25;
  const allWorkshops = [
    { name: "Sprecher Brewery Teen Workshop", date: "July 12", time: "10:00am", location: "Sprecher Brewing Co., Milwaukee", price: "free", min_age: 14, max_age: 20 },
    { name: "Milwaukee Makerspace Homebrew Meetup", date: "July 19", time: "6:00pm", location: "Milwaukee Makerspace, 2555 N 30th St", price: "$15", min_age: 21, max_age: null },
    { name: "Lakefront Brewery Tasting & Tour", date: "July 26", time: "2:00pm", location: "Lakefront Brewery, 1872 N Commerce St", price: "$20", min_age: 21, max_age: null }
  ];
  const events = allWorkshops.filter(function(w) {
    return age >= w.min_age && (w.max_age === null || age <= w.max_age);
  });
  if (events.length === 0) {
    actions.output("No upcoming events match your age group right now. Check back next month!");
  } else {
    var list = events.map(function(e) {
      return '• **' + e.name + '** — ' + e.date + ', ' + e.time + ' (' + e.price + ')\n  ' + e.location;
    }).join('\n');
    actions.output("Upcoming Milwaukee brewing events for you:\n" + list + "\n\nRegister at milwaukeemakerspace.org");
  }

} else if (/español|espanol|spanish|habla/i.test(text)) {
  context.lang_pref = 'es';
  actions.output('¡Por supuesto! Soy BrewBot, el asistente de DrinkForge. ¿Cuál es su número de pedido?');

} else {
  // FAQ search through brewbot-kb content
  var matched = null;
  for (var i = 0; i < FAQ.length; i++) {
    if (FAQ[i].q.test(text)) { matched = FAQ[i].a; break; }
  }
  if (matched) {
    actions.output(matched);
  } else {
    actions.output(
      "I'm BrewBot, DrinkForge's support assistant! I can help with:\n" +
      "- **Order status** — give me your order number (e.g. DF-2847)\n" +
      "- **Returns & RMAs** — I'll create the label instantly\n" +
      "- **Return policy, shipping, materials, warranty** — just ask!\n" +
      "- **Milwaukee brewing events** — ask me!\n\n" +
      "What can I help you with?"
    );
  }
}
