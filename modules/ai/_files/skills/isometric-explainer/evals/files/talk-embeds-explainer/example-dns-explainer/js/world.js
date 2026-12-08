/* world.js: the static place for LookupLane. */
(function (global) {
  'use strict';
  var makeRoute = global.Iso.makeRoute;
  var OUT = makeRoute([[6, 8], [16, 8], [26, 8], [36, 8], [46, 8]]);
  var stations = [
    { id: 'stub',   route: 'OUT', wp: 0, dwell: 1.0 },
    { id: 'cache',  route: 'OUT', wp: 1, dwell: 1.5 },
    { id: 'root',   route: 'OUT', wp: 2, dwell: 2.0 },
    { id: 'tld',    route: 'OUT', wp: 3, dwell: 2.0 },
    { id: 'auth',   route: 'OUT', wp: 4, dwell: 2.4 }
  ];
  var districts = [
    { id: 'stub',  name: 'Stub Cottage',   short: 'Your laptop asks.', body: 'The stub resolver hands the question to a recursive resolver.' },
    { id: 'cache', name: 'Resolver Lodge', short: 'Is it cached?', body: 'A hit ends the trip here; a miss sends the courier on.' },
    { id: 'root',  name: 'Root Tower',     short: 'Ask the root.', body: 'The root does not know the answer, only who to ask next.' },
    { id: 'tld',   name: 'TLD Hall',       short: 'Ask the TLD.', body: 'The .com servers refer the courier to the zone owner.' },
    { id: 'auth',  name: 'Zone Office',    short: 'The answer.', body: 'The authoritative server returns the record and its TTL.' }
  ];
  global.World = { routes: { OUT: OUT }, stations: stations, districts: districts };
})(this);
