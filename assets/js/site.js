/* Asia Budget Stays — small, dependency-free site script.
   1. Light / dark theme toggle (stores choice in localStorage)
   2. Home page: search, area filter chips, sort, live result count
*/
(function () {
  'use strict';

  var root = document.documentElement;

  // ---------- 1. Theme toggle ----------
  var toggle = document.querySelector('[data-theme-toggle]');
  if (toggle) {
    var mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;

    var currentTheme = function () {
      var attr = root.getAttribute('data-theme');
      if (attr === 'dark' || attr === 'light') return attr;
      return mq && mq.matches ? 'dark' : 'light';
    };

    toggle.addEventListener('click', function () {
      var next = currentTheme() === 'dark' ? 'light' : 'dark';
      root.setAttribute('data-theme', next);
      try { localStorage.setItem('abs-theme', next); } catch (err) { /* private mode */ }
      toggle.setAttribute(
        'aria-label',
        next === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'
      );
    });
  }

  // ---------- 2. Home page hotel finder ----------
  var grid = document.getElementById('hotel-grid');
  if (!grid) return;

  var cards = Array.prototype.slice.call(grid.querySelectorAll('.hotel-card'));
  var search = document.getElementById('hotel-search');
  var sort = document.getElementById('hotel-sort');
  var count = document.getElementById('result-count');
  var empty = document.getElementById('empty-state');
  var chips = Array.prototype.slice.call(document.querySelectorAll('.chip[data-area]'));
  var state = { area: 'all', q: '' };

  function applyFilters() {
    var terms = state.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var shown = 0;

    cards.forEach(function (card) {
      var okArea = state.area === 'all' || card.getAttribute('data-area') === state.area;
      var haystack = (card.getAttribute('data-search') || '') + ' ' + card.textContent.toLowerCase();
      var okQuery = terms.every(function (t) { return haystack.indexOf(t) !== -1; });
      var show = okArea && okQuery;
      card.hidden = !show;
      if (show) shown += 1;
    });

    if (count) {
      count.textContent = 'Showing ' + shown + ' of ' + cards.length + ' stays';
    }
    if (empty) empty.hidden = shown !== 0;
  }

  function sortCards(mode) {
    var get = function (card, key) { return parseFloat(card.getAttribute(key)) || 0; };
    var sorted = cards.slice().sort(function (a, b) {
      var av, bv;
      if (mode === 'price') { av = get(a, 'data-price'); bv = get(b, 'data-price'); }
      else if (mode === 'score') { av = -get(a, 'data-score'); bv = -get(b, 'data-score'); }
      else if (mode === 'walk') { av = get(a, 'data-walk'); bv = get(b, 'data-walk'); }
      else { av = get(a, 'data-rank'); bv = get(b, 'data-rank'); }
      if (av !== bv) return av - bv;
      return get(a, 'data-rank') - get(b, 'data-rank');
    });
    sorted.forEach(function (card) { grid.appendChild(card); });
  }

  function selectArea(area) {
    state.area = area;
    chips.forEach(function (chip) {
      chip.setAttribute('aria-pressed', chip.getAttribute('data-area') === area ? 'true' : 'false');
    });
    applyFilters();
  }

  chips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      selectArea(chip.getAttribute('data-area'));
    });
  });

  if (search) {
    search.addEventListener('input', function () {
      state.q = search.value || '';
      applyFilters();
    });
  }

  if (sort) {
    sort.addEventListener('change', function () {
      sortCards(sort.value);
    });
  }

  // Deep link: index.html?area=disney  (used by area cards elsewhere)
  try {
    var params = new URLSearchParams(window.location.search);
    var areaParam = (params.get('area') || '').replace(/[^a-z0-9-]/g, '');
    if (areaParam && document.querySelector('.chip[data-area="' + areaParam + '"]')) {
      selectArea(areaParam);
    } else {
      applyFilters();
    }
  } catch (err) {
    applyFilters();
  }
})();
