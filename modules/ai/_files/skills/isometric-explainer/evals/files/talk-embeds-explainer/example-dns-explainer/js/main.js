/* main.js: ENGINE. Canvas size and frame loop. */
(function (global) {
  'use strict';
  var canvas = document.getElementById('world');
  var ctx = canvas.getContext('2d');
  var last = 0;
  function resize() { canvas.width = canvas.clientWidth; canvas.height = canvas.clientHeight; }
  window.addEventListener('resize', resize); resize();
  function loop(t) {
    var dt = last ? Math.min(0.05, (t - last) / 1000) : 0; last = t;
    global.Sim.update(dt);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    global.Renderer.frame(ctx, canvas.width, canvas.height);
    requestAnimationFrame(loop);
  }
  requestAnimationFrame(loop);
})(this);
