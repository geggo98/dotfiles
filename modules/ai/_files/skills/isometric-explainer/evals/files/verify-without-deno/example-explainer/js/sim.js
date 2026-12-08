/* sim.js: ENGINE. State machine: travel, stations, reading stops. */
(function (global) {
  'use strict';
  var state = { dist: 0, stationIndex: 0, stopLeft: 0, speed: 1, tourDone: false, seen: {} };
  function readSeconds(d) {
    var words = (d.short + ' ' + d.body).split(/\s+/).length;
    return Math.min(26, Math.max(9, words / 3.8 + 3.5));
  }
  function update(dt) {
    if (state.stopLeft > 0) { state.stopLeft -= dt * state.speed; return; }
    state.dist += dt * 3;
  }
  global.Sim = { state: state, update: update, readSeconds: readSeconds };
})(this);
