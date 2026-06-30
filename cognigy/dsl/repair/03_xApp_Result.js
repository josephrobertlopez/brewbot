// Capture xApp form submission
var p = "";
try { p = input.data._cognigy._app.payload.selected_product; } catch (e) {}
if (!p && input.data && input.data.selected_product) p = input.data.selected_product;
context.xapp_selected_product = p || '';