/* iso.js: ENGINE. Projection, solids, routes. Copied from the template. */
(function (global) {
  'use strict';
  var TW = 64, TH = 32;
  function project(x, y, z) {
    return { sx: (x - y) * TW / 2, sy: (x + y) * TH / 2 - (z || 0) * TH };
  }
  function makeRoute(points) {
    var cum = [0];
    for (var i = 1; i < points.length; i++) {
      var dx = points[i][0] - points[i - 1][0], dy = points[i][1] - points[i - 1][1];
      cum.push(cum[i - 1] + Math.sqrt(dx * dx + dy * dy));
    }
    return { points: points, cum: cum, length: cum[cum.length - 1] };
  }
  function box(ctx, x, y, w, d, h, color) {
    var p = project(x, y, h);
    ctx.fillStyle = color;
    ctx.fillRect(p.sx - w * 16, p.sy, w * 32, d * 16);
  }
  global.Iso = { project: project, makeRoute: makeRoute, box: box };
})(this);
