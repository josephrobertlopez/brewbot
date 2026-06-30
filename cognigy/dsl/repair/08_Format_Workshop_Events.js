// Format Workshop Events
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