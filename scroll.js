(function () {
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var duration = 120;

  function find(hash) {
    if (!hash || hash === "#") return null;
    var id = decodeURIComponent(hash.slice(1));
    return document.getElementById(id);
  }

  function scrollInset(el) {
    var margin = parseFloat(getComputedStyle(el).scrollMarginTop);
    if (margin) return margin;
    var root = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop);
    return root || 0;
  }

  function destination(el) {
    var box = el;
    var heading = el.closest("header.entete-chapitre, h1, h2, h3");
    if (heading && !el.matches("a.bekker-page, a.renvoi-note, a.ref-bekker")) {
      box = heading;
    }
    return box.getBoundingClientRect().top + window.scrollY - scrollInset(el);
  }

  function scrollToEl(el) {
    var top = Math.max(0, destination(el));
    if (reduce) {
      window.scrollTo(0, top);
      return;
    }
    var start = window.scrollY;
    var change = top - start;
    if (Math.abs(change) < 2) return;
    var t0 = performance.now();
    function frame(now) {
      var t = Math.min(1, (now - t0) / duration);
      var eased = 1 - Math.pow(1 - t, 3);
      window.scrollTo(0, start + change * eased);
      if (t < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
  }

  function scrollToHash() {
    var el = find(location.hash);
    if (el) scrollToEl(el);
  }

  window.addEventListener("hashchange", scrollToHash);
  if (location.hash) {
    requestAnimationFrame(scrollToHash);
  }

  document.addEventListener("click", function (event) {
    var link = event.target.closest("a[href]");
    if (!link) return;
    var url = new URL(link.href, location.href);
    if (url.pathname !== location.pathname || !url.hash) return;
    var el = find(url.hash);
    if (!el) return;
    event.preventDefault();
    history.pushState(null, "", url.hash);
    scrollToEl(el);
  }, true);
})();
