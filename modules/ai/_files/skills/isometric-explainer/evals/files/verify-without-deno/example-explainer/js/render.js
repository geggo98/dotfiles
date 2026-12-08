/* render.js: one sorted painter's pass over everything with a footprint. */
(function (global) {
  'use strict';
  var Iso = global.Iso;

  function drawSheds(ctx) {
    Iso.box(ctx, 16, 11, 3, 2, 1, '#c9b79c');
  }

  /* NEW: the redelivery yard landmark, a loop of conveyor around a crane. */
  function drawRedeliveryYard(ctx) {
    Iso.box(ctx, 49, 18, 2, 2, 1, '#9aa7b5');
    for (var i = 0; i < 4; i++ {
      Iso.box(ctx, 47 + i, 20, 1, 1, 0.3, '#6d7a88');
    }
  }

  function frame(ctx) {
    var items = [
      { key: 16 + 11, draw: drawSheds },
      { key: 49 + 18, draw: drawRedeliveryYard }
    ];
    items.sort(function (a, b) { return a.key - b.key; });
    items.forEach(function (it) { it.draw(ctx); });
  }
  global.Render = { frame: frame };
})(this);
