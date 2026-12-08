/* render.js: draws the lane, one block per station, and the courier. */
(function (global) {
  'use strict';
  var Iso = global.Iso, W = global.World;
  function at(route, dist) {
    var p = route.points, c = route.cum;
    for (var i = 1; i < p.length; i++) {
      if (dist <= c[i]) {
        var t = (dist - c[i - 1]) / (c[i] - c[i - 1] || 1);
        return [p[i - 1][0] + t * (p[i][0] - p[i - 1][0]), p[i - 1][1] + t * (p[i][1] - p[i - 1][1])];
      }
    }
    return p[p.length - 1];
  }
  function frame(ctx, w, h) {
    var route = W.routes.OUT;
    ctx.save();
    ctx.translate(w / 2 - 300, h / 2 - 300);
    ctx.strokeStyle = '#b9b2a2'; ctx.lineWidth = 6; ctx.beginPath();
    route.points.forEach(function (pt, i) {
      var s = Iso.project(pt[0], pt[1], 0);
      if (i) ctx.lineTo(s.sx, s.sy); else ctx.moveTo(s.sx, s.sy);
    });
    ctx.stroke();
    W.stations.forEach(function (st, i) {
      var pt = route.points[st.wp], s = Iso.project(pt[0], pt[1] - 2, 0);
      ctx.fillStyle = ['#c97b5a', '#5a8fc9', '#7a5ac9', '#5ac98f', '#c9b05a'][i];
      ctx.fillRect(s.sx - 22, s.sy - 40, 44, 40);
      ctx.fillStyle = '#333'; ctx.font = '12px sans-serif'; ctx.textAlign = 'center';
      ctx.fillText(W.districts[i].name, s.sx, s.sy - 48);
    });
    var c = at(route, global.Sim.state.dist), cs = Iso.project(c[0], c[1], 0);
    ctx.fillStyle = '#222'; ctx.beginPath(); ctx.arc(cs.sx, cs.sy - 6, 7, 0, Math.PI * 2); ctx.fill();
    ctx.fillText(global.Sim.state.note, cs.sx, cs.sy + 18);
    ctx.restore();
  }
  global.Renderer = { frame: frame };
})(this);
