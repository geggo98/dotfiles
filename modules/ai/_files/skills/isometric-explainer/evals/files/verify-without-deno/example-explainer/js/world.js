/* world.js: the static place for QueueQuay. */
(function (global) {
  'use strict';
  var makeRoute = global.Iso.makeRoute;
  var OUT = makeRoute([[6, 8], [16, 8], [26, 8], [36, 8], [46, 8], [46, 16]]);
  var stations = [
    { id: 'publish',  route: 'OUT', wp: 0, dwell: 1.0 },
    { id: 'enqueue',  route: 'OUT', wp: 1, dwell: 1.5 },
    { id: 'receive',  route: 'OUT', wp: 2, dwell: 2.0 },
    { id: 'ack',      route: 'OUT', wp: 3, dwell: 1.8 },
    // NEW: the redelivery yard, added in this change
    { id: 'redeliver', route: 'OUT', wp: 5, dwell: 2.4 }
  ];
  var districts = [
    { id: 'publish',   name: 'Sender Pier',      short: 'A message leaves.', body: 'The producer hands a message to the broker and moves on.' },
    { id: 'enqueue',   name: 'Holding Sheds',    short: 'It waits.', body: 'Messages wait in order until a consumer asks for one.' },
    { id: 'receive',   name: 'Loading Cranes',   short: 'A consumer takes it.', body: 'The message becomes invisible to others for the visibility timeout.' },
    { id: 'ack',       name: 'Receipt Office',   short: 'Done.', body: 'An acknowledgement deletes the message for good.' },
    { id: 'redeliver', name: 'Redelivery Yard',  short: 'Too slow.', body: 'No acknowledgement before the timeout: the message goes back in line and may be processed twice.' }
  ];
  global.World = { routes: { OUT: OUT }, stations: stations, districts: districts };
})(this);
