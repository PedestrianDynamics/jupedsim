// SPDX-License-Identifier: LGPL-3.0-or-later
/* toc.js — scroll-spy for the right-hand "On this page" column. Marks the
   link of the section the reader is in with aria-current="location": the
   last entry whose heading has passed the line anchors land on (below the
   sticky bar). At the end of the page, where short closing sections cannot
   reach that line, the entry named by the URL hash wins if it is on screen,
   otherwise the last entry. The marked link is kept in view inside the
   column's own scroll box. */
(function () {
  var HEADINGS = 'h1,h2,h3,h4,h5,h6';

  function init() {
    var nav = document.getElementById('TableOfContents');
    if (!nav) return;
    var box = nav.closest('.book-toc');
    var items = [];
    nav.querySelectorAll('a[href^="#"]').forEach(function (a) {
      var id = a.getAttribute('href').slice(1);
      // "#" is the page title entry: the top of the page, always passed.
      if (!id) { items.push({ link: a, id: '', el: null }); return; }
      try { id = decodeURIComponent(id); } catch (e) { /* keep the raw id */ }
      var t = document.getElementById(id);
      if (!t) return;
      // Sphinx puts the id on the <section>; measure its heading.
      var el = t.matches(HEADINGS + ',dt') ? t : t.querySelector(HEADINGS) || t;
      items.push({ link: a, id: id, el: el });
    });
    if (!items.length) return;

    var current = null;
    var queued = false;

    // Where anchors land: the headings' scroll-margin-top (layout.css).
    function line() {
      for (var i = 0; i < items.length; i++) {
        if (items[i].el) {
          return (parseFloat(getComputedStyle(items[i].el).scrollMarginTop) || 0) + 4;
        }
      }
      return 0;
    }

    function pick() {
      var y = line();
      var doc = document.documentElement;
      var found = null;
      var i;
      if (window.innerHeight + window.scrollY >= doc.scrollHeight - 2 && window.scrollY > 0) {
        var hash = location.hash.slice(1);
        try { hash = decodeURIComponent(hash); } catch (e) { /* keep the raw hash */ }
        for (i = 0; i < items.length; i++) {
          if (!items[i].el || items[i].id !== hash) continue;
          var top = items[i].el.getBoundingClientRect().top;
          if (top > y && top < window.innerHeight) return items[i];
        }
        return items[items.length - 1];
      }
      for (i = 0; i < items.length; i++) {
        if (!items[i].el || items[i].el.getBoundingClientRect().top <= y) found = items[i];
      }
      return found;
    }

    function reveal(link) {
      if (!box || box.scrollHeight <= box.clientHeight) return;
      var b = box.getBoundingClientRect();
      var l = link.getBoundingClientRect();
      if (l.top < b.top) box.scrollTop -= b.top - l.top + 8;
      else if (l.bottom > b.bottom) box.scrollTop += l.bottom - b.bottom + 8;
    }

    function update() {
      queued = false;
      var next = pick();
      if (next === current) return;
      if (current) current.link.removeAttribute('aria-current');
      current = next;
      if (current) {
        current.link.setAttribute('aria-current', 'location');
        reveal(current.link);
      }
    }

    function schedule() {
      if (queued) return;
      queued = true;
      requestAnimationFrame(update);
    }

    window.addEventListener('scroll', schedule, { passive: true });
    window.addEventListener('resize', schedule);
    window.addEventListener('hashchange', schedule);
    // Late layout shifts: images, MathJax, notebook outputs.
    window.addEventListener('load', schedule);
    update();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
