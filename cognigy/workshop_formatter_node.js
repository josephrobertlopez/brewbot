// BrewBot Workshop Formatter v1.0 — formats workshop_finder API response.
//
// Cognigy httpRequest stores response envelope differently by status:
//   success (2xx): {length: 1, result: <parsed body>}
//   error (4xx/5xx): {data: <error body>, error: <msg>, statusCode: <N>}
// So events live at workshop_response.result.events on success.
//
// APPLY: paste into the "Format Workshop Events" Code node → Save Node.

var resp = context.workshop_response;
var events = (resp && resp.result && resp.result.events) || [];
if (!events.length) {
  actions.output('No upcoming brewing events found right now. Check back soon!');
} else {
  var list = events.map(function(e) {
    return e.name + ' — ' + e.date + ' ' + e.time + ' @ ' + e.location + ' (' + e.price + ')';
  }).join('\n');
  actions.output('Milwaukee brewing events:\n' + list + '\nWant details on any?');
}
