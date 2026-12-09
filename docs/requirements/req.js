/* Encore requirements baseline: builds the side navigation on every page from ONE list.
   A new page is added here once; no other page changes. Without JavaScript a page still
   reads fine: it just has no side menu (every page links back to index.html). */
(function () {
  var PAGES = [
    ['The baseline', [
      ['index.html', 'Start here: the baseline and its gates'],
      ['01-planning.html', '1 · Planning'],
      ['02-requirements-method.html', '2 · How a requirement is written'],
      ['02-nfr.html', '2 · Speed, quality and limits (all screens)'],
      ['02-coverage.html', '2 · Every area and screen: what is written']
    ]],
    ['Written areas (analysis + design)', [
      ['req-playlist.html', 'Playlists and long lists (REQ-LST)'],
      ['req-jam.html', 'Jam: adding music and the Jam page (REQ-JAM)']
    ]],
    ['The other phases', [
      ['03-design-method.html', '3 · Design: how a screen is specified'],
      ['04-implementation-rules.html', '4 · Implementation rules'],
      ['05-test-strategy.html', '5 · Testing'],
      ['06-integration-release.html', '6 · Integration and release'],
      ['07-maintenance.html', '7 · Maintenance'],
      ['traceability.html', 'Traceability: requirement to test']
    ]]
  ];
  var here = (location.pathname.split('/').pop() || 'index.html');
  var nav = document.createElement('nav');
  nav.className = 'side';
  var html = '<div class="brand">Encore requirements</div><div class="ver">Baseline draft 0.1 · nothing is approved yet</div>';
  PAGES.forEach(function (g) {
    html += '<h4>' + g[0] + '</h4>';
    g[1].forEach(function (p) {
      html += '<a href="' + p[0] + '"' + (p[0] === here ? ' class="here"' : '') + '>' + p[1] + '</a>';
    });
  });
  html += '<h4>Elsewhere</h4><a href="../README.md">Documentation map</a><a href="../design/00-screen-inventory.md">Screen inventory (S-nn)</a>';
  nav.innerHTML = html;
  var layout = document.querySelector('.layout');
  if (layout) layout.insertBefore(nav, layout.firstChild);
})();
