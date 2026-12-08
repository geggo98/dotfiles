/* sim.js: ENGINE. State machine: travel, stations, reading stops. */
(function (global) {
  'use strict';
  var W = global.World, M = global.Model;
  var QUESTION = 'www.example.com.';
  var state = { dist: 0, index: 0, stopLeft: 0, speed: 1, station: null,
                finished: false, seen: {}, clock: 0, note: '', referral: null };
  function readSeconds(d) {
    var words = (d.short + ' ' + d.body).split(/\s+/).length;
    return Math.min(26, Math.max(9, words / 3.8 + 3.5));
  }
  function wpDist(s) { return W.routes[s.route].cum[s.wp]; }
  function arrive(s) {
    var d = W.districts.filter(function (x) { return x.id === s.id; })[0];
    state.station = s.id;
    if (s.id === 'stub') state.note = 'Question: ' + QUESTION;
    if (s.id === 'cache') {
      var hit = M.cached(QUESTION, state.clock);
      state.note = hit ? 'Cache hit: ' + hit.ip + ', ' + hit.ttlLeft + ' s left' : 'Cache miss';
    }
    if (s.id === 'root') { state.referral = M.askRoot(QUESTION); state.note = 'Referral to ' + state.referral.referral; }
    if (s.id === 'tld') { state.referral = M.askTld(QUESTION, state.referral.referral); state.note = 'Referral to ' + state.referral.referral; }
    if (s.id === 'auth') { var a = M.askAuth(QUESTION, state.referral.referral, state.clock); state.note = 'Answer: ' + a.ip + ', TTL ' + a.ttl + ' s'; }
    state.stopLeft = state.seen[s.id] ? s.dwell : readSeconds(d);
    state.seen[s.id] = true;
    global.UI.show(d, state.note);
  }
  function update(dt) {
    state.clock += dt;
    if (state.stopLeft > 0) { state.stopLeft -= dt * state.speed; return; }
    if (state.index >= W.stations.length) { state.finished = true; return; }
    var s = W.stations[state.index], target = wpDist(s);
    state.dist = Math.min(target, state.dist + dt * 4 * state.speed);
    if (state.dist >= target) { arrive(s); state.index += 1; }
  }
  function step() {
    state.stopLeft = 0;
    if (state.index < W.stations.length) {
      state.dist = wpDist(W.stations[state.index]);
    }
  }
  global.Sim = { state: state, update: update, step: step, readSeconds: readSeconds };
})(this);
