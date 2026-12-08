/* model.js: THE LESSON. A real recursive lookup at reduced scale: 6 zones
 * instead of millions, one resolver cache with real TTL expiry. */
(function (global) {
  'use strict';
  var ZONES = {
    '.':            { ns: { 'com.': 'tld-ns', 'net.': 'tld-ns', 'test.': 'tld-ns' } },
    'com.':         { ns: { 'example.com.': 'auth-ns' } },
    'net.':         { ns: { 'example.net.': 'auth-ns' } },
    'example.com.': { records: { 'www.example.com.': { ip: '192.0.2.10', ttl: 300 } } },
    'example.net.': { records: { 'www.example.net.': { ip: '192.0.2.20', ttl: 60 } } },
    'test.':        { ns: {} }
  };
  var cache = {};
  function cached(name, now) {
    var e = cache[name];
    if (e && e.expires > now) return { ip: e.ip, ttlLeft: Math.round(e.expires - now) };
    delete cache[name];
    return null;
  }
  function askRoot(name) {
    var tld = name.split('.').slice(-2).join('.');
    return { referral: tld, via: ZONES['.'].ns[tld] };
  }
  function askTld(name, tld) {
    var zone = name.split('.').slice(-3).join('.');
    return { referral: zone, via: ZONES[tld].ns[zone] };
  }
  function askAuth(name, zone, now) {
    var r = ZONES[zone].records[name];
    cache[name] = { ip: r.ip, expires: now + r.ttl };
    return { ip: r.ip, ttl: r.ttl };
  }
  global.Model = { cached: cached, askRoot: askRoot, askTld: askTld, askAuth: askAuth };
})(this);
