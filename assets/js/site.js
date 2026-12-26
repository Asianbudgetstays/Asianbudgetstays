/* Asia Budget Stays — small, dependency-free site script.
   1. Light / dark theme toggle (stores choice in localStorage)
   2. Home page hotel finder: city chips, area chips (per city), search, sort,
      live result count, deep links (?city=seoul&area=haeundae#stays)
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
  var cityChips = Array.prototype.slice.call(document.querySelectorAll('.chip-city[data-city]'));
  var areaWrap = document.getElementById('area-chips');
  var areaChips = areaWrap ? Array.prototype.slice.call(areaWrap.querySelectorAll('.chip[data-area]')) : [];
  var cityNames = {};
  cityChips.forEach(function (chip) {
    cityNames[chip.getAttribute('data-city')] = (chip.childNodes[0] && chip.childNodes[0].textContent || '').trim();
  });
  var state = { city: 'all', area: 'all', q: '' };

  function syncAreaChips() {
    if (!areaWrap) return;
    // Show the area row only when a single city is selected; hide chips of other cities.
    areaWrap.hidden = state.city === 'all';
    areaChips.forEach(function (chip) {
      var c = chip.getAttribute('data-city');
      var isAll = chip.getAttribute('data-area') === 'all';
      chip.hidden = !isAll && c !== state.city;
      chip.setAttribute('aria-pressed', chip.getAttribute('data-area') === state.area ? 'true' : 'false');
    });
  }

  function applyFilters() {
    var terms = state.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
    var shown = 0;

    cards.forEach(function (card) {
      var okCity = state.city === 'all' || card.getAttribute('data-city') === state.city;
      var okArea = state.area === 'all' || card.getAttribute('data-area') === state.area;
      var haystack = (card.getAttribute('data-search') || '') + ' ' + card.textContent.toLowerCase();
      var okQuery = terms.every(function (t) { return haystack.indexOf(t) !== -1; });
      var show = okCity && okArea && okQuery;
      card.hidden = !show;
      if (show) shown += 1;
    });

    if (count) {
      var label = state.city === 'all' ? '' : ' in ' + (cityNames[state.city] || state.city);
      count.textContent = 'Showing ' + shown + ' of ' + cards.length + ' stays' + label;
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
      else { av = get(a, 'data-order'); bv = get(b, 'data-order'); }
      if (av !== bv) return av - bv;
      return get(a, 'data-order') - get(b, 'data-order');
    });
    sorted.forEach(function (card) { grid.appendChild(card); });
  }

  function selectCity(city) {
    state.city = city;
    state.area = 'all';
    cityChips.forEach(function (chip) {
      chip.setAttribute('aria-pressed', chip.getAttribute('data-city') === city ? 'true' : 'false');
    });
    syncAreaChips();
    applyFilters();
  }

  function selectArea(area) {
    state.area = area;
    syncAreaChips();
    applyFilters();
  }

  cityChips.forEach(function (chip) {
    chip.addEventListener('click', function () {
      selectCity(chip.getAttribute('data-city'));
    });
  });

  areaChips.forEach(function (chip) {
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

  // Deep links: index.html?city=seoul&area=haeundae#stays
  try {
    var params = new URLSearchParams(window.location.search);
    var cityParam = (params.get('city') || '').replace(/[^a-z0-9-]/g, '');
    var areaParam = (params.get('area') || '').replace(/[^a-z0-9-]/g, '');
    if (cityParam && document.querySelector('.chip-city[data-city="' + cityParam + '"]')) {
      selectCity(cityParam);
      if (areaParam && document.querySelector('#area-chips .chip[data-area="' + areaParam + '"]')) {
        selectArea(areaParam);
      }
    } else {
      syncAreaChips();
      applyFilters();
    }
  } catch (err) {
    syncAreaChips();
    applyFilters();
  }
})();
