/* ui.js: DOM panels, live numbers, narration, controls. */
(function (global) {
  'use strict';
  function showDistrict(d) {
    document.getElementById('panel-title').textContent = d.name;
    document.getElementById('panel-body').textContent = d.body;
  }
  global.UI = { showDistrict: showDistrict };
})(this);
