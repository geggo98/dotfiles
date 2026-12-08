/* model.js: THE LESSON. A real queue with acknowledgements and redelivery,
 * at reduced scale: 3 consumers instead of hundreds, 12 messages per batch. */
(function (global) {
  'use strict';
  function createQueue(visibilityTimeout) {
    return { ready: [], inflight: {}, acked: 0, redelivered: 0, timeout: visibilityTimeout, clock: 0 };
  }
  function publish(q, body) { q.ready.push({ id: q.clock + ':' + q.ready.length, body: body, tries: 0 }); }
  function receive(q) {
    var m = q.ready.shift();
    if (!m) return null;
    m.tries += 1;
    q.inflight[m.id] = { msg: m, due: q.clock + q.timeout };
    return m;
  }
  function ack(q, id) { if (q.inflight[id]) { delete q.inflight[id]; q.acked += 1; } }
  function tick(q, dt) {
    q.clock += dt;
    Object.keys(q.inflight).forEach(function (id) {
      if (q.inflight[id].due <= q.clock) {
        q.ready.push(q.inflight[id].msg);
        delete q.inflight[id];
        q.redelivered += 1;
      }
    });
  }
  global.Model = { createQueue: createQueue, publish: publish, receive: receive, ack: ack, tick: tick };
})(this);
