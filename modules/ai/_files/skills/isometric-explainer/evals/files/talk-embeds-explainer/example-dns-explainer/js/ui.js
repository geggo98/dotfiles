/* ui.js: the side panel. */
(function (global) {
  'use strict';
  function show(d, note) {
    document.getElementById('panel-title').textContent = d.name;
    document.getElementById('panel-body').textContent = d.body + ' ' + note;
  }
  global.UI = { show: show };
})(this);
