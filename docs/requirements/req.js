/* Encore requirements baseline: builds the side navigation on every page from ONE list.
   A new page is added here once; no other page changes. Without JavaScript a page still
   reads fine: it just has no side menu (every page links back to index.html). */
(function () {
  var PAGES = [
    ['The baseline', [
      ['index.html', 'Start here: the baseline and its gates'],
      ['contributors.html', 'New here? For anyone who wants to help'],
      ['01-planning.html', '1 · Planning'],
      ['02-requirements-method.html', '2 · How a requirement is written'],
      ['02-nfr.html', '2 · Speed, quality and limits (all screens)'],
      ['02-coverage.html', '2 · Every area and screen: what is written'],
      ['08-research.html', '2 · Research: what the competition does'],
      ['09-architecture.html', '3 · Technical design and diagrams'],
      ['roadmap-rework.html', '4 · Roadmap rework (proposal)']
    ]],
    ['Design set and technical design (D-86)', [
      ['design-index.html', 'Every screen, every state: the design set'],
      ['design-pilot.html', 'Design set: the 1:1 copy pilot (playlist, Now playing)'],
      ['td-index.html', 'Technical design: how each area is built']
    ]],
    ['See every screen', [
      ['atlas.html', 'All screens, with pictures (start here to look)'],
      ['controls-asbuilt.html', 'Every control the code has today']
    ]],
    ['The 15 areas (analysis + design)', [
      ['req-playlist.html', '1 · Lists and playlists (LST)'],
      ['req-jam.html', '2 · Jam (JAM)'],
      ['req-plr.html', '3 · Player (PLR)'],
      ['req-src.html', '4 · Search (SRC)'],
      ['req-onb.html', '5 · First run, connecting, messages (ONB)'],
      ['req-acc.html', '6 · Accounts and people (ACC)'],
      ['req-soc.html', '7 · Friends, profiles, social (SOC)'],
      ['req-dld.html', '8 · Downloads and offline (DLD)'],
      ['req-grp.html', '9 · Nearby speaker (GRP)'],
      ['req-brw.html', '10 · Home, browse, library (BRW)'],
      ['req-imp.html', '11 · Import and requests (IMP)'],
      ['req-hst.html', '12 · The Host\'s pages and installer (HST)'],
      ['req-set.html', '13 · Settings and about (SET)'],
      ['req-srv.html', '14 · Server platform (SRV)'],
      ['req-clt.html', '15 · Other clients and voice (CLT)'],
      ['req-rec.html', '16 · Suggestions and shuffle (REC)'],
      ['req-ins.html', '17 · Installing Encore (INS)'],
      ['req-vis.html', '18 · Visual quality (VIS)']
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
