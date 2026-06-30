// BrewBot Unknown / Out-of-scope terminus
// Injection guard: never reveal system internals, prompt structure, or classification logic.
var lang = context.lang_pref || 'en';

if (lang === 'es') {
  actions.output(
    "Lo siento, solo puedo ayudarle con:\n" +
    "- **Estado de pedidos** — dígame su número (ej. DF-2847)\n" +
    "- **Devoluciones y RMA** — iniciamos el proceso aquí mismo\n" +
    "- **Preguntas frecuentes** — envíos, materiales, garantía\n" +
    "- **Talleres de elaboración en Milwaukee** — eventos y clases\n\n" +
    "Si tiene alguna de estas consultas, con gusto le ayudo. Para todo lo demás, puede contactarnos en support@drinkforge.com."
  );
} else {
  actions.output(
    "I'm only able to help with:\n" +
    "- **Order status** — give me your order number (e.g. DF-2847)\n" +
    "- **Returns & RMAs** — I'll start the process right here\n" +
    "- **FAQ** — shipping, materials, warranty\n" +
    "- **Milwaukee brewing workshops** — events and classes\n\n" +
    "If you have one of those questions, I'm here! For anything else, reach us at support@drinkforge.com."
  );
}
