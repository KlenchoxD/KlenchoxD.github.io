/* Tiny shared worker: answers one message, then closes its port. */
onconnect = function (event) {
  var port = event.ports[0];
  port.onmessage = function (e) {
    port.postMessage("pong:" + e.data);
    port.close();
  };
};
