/* main.js: ENGINE. Camera, input, frame loop. */
(function (global) {
  'use strict';
  var canvas = document.getElementById('world');
  var ctx = canvas.getContext('2d');
  var last = 0;
  function loop(t) {
    var dt = Math.min(0.05, (t - last) / 1000); last = t;
    global.Sim.update(dt);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    global.Render.frame(ctx);
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
})(this);
