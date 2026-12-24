/* troid's visit count: Vercel Web Analytics, no cookies. Before anything is sent, the address loses its fragment (the
   desk's inputs) and every query value except the utm_ tags. */
(function () {
  "use strict";
  window.va = window.va || function () { (window.vaq = window.vaq || []).push(arguments); };
  function clean(u) {
    try {
      var a = new URL(u), q = new URLSearchParams();
      a.searchParams.forEach(function (v, k) { if (/^utm_(source|medium|campaign|content|term)$/.test(k)) q.append(k, v); });
      return a.origin + a.pathname + (q.toString() ? "?" + q : "");
    } catch (e) { return null; }
  }
  window.va("beforeSend", function (e) { var u = clean(e.url); return u ? Object.assign({}, e, { url: u }) : null; });
  if (location.hostname !== "troid.ai") return;
  var s = document.createElement("script"); s.defer = true; s.src = "/_vercel/insights/script.js"; document.head.appendChild(s);
})();
