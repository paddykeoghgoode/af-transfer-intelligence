/* Report-derived profiles. No biographical or transfer-status claims are inferred. */
(function (root) {
  'use strict';
  const excluded = new Set(('transfer transfers mercato news report reports latest exclusive united city football club clubs premier league serie real madrid milan sport sports summer winter january december according former coach manager deal deals star target update manchester arsenal chelsea liverpool england france italy spain germany brazil portugal argentina scotland ireland wales world cup champions europa athletic afc fc cf sc international national daily evening morning today breaking official confirmed confirmed signing signs signed sign loan move agreement offers player players goalkeeper defender midfielder striker winger forward new york north south footballer mercato calciomercato equipo equipo mercato temporada actualité actualites noticias fichajes contratacion mercato rumours rumor rumour rumours rumors transfermarkt sky sports man utd first second third last next canadian american british french spanish german italian brazilian portuguese irish dutch belgian turkish african kenyan indian japanese in on at for from with to the of by as an a is are has have after before through into over plus says said sees makes made wants will can could may might reportedly calcio calciomercato nuevo nueva nuovo nuova notizie noticias reportaje actualidad mercato stade liga profesional ligue legia calcio infortunio l\'infortunio attacker fake targets stronger chemistry transferplan stadio stadion select selection hints hint plans squad potential starting lineup ratcliffe glazer glazers sir urges urge tipped relegation survival verdict shortlist replacement enquiry enquiries inquiry negotiations opportunity terminated unimpressed christmas eve promise failed dismal grim realities'.split(' ')));
  const nonPlayerNames = [
    'Fabrizio Romano','David Ornstein','Matteo Moretto','Gianluca Di Marzio','Florian Plettenberg','Ben Jacobs',
    'Gigi Becali','Giovanni Becali','Okan Buruk','García Plaza','Luis García Plaza','Roberto De Zerbi',
    'Mauricio Pochettino','Kim Hellberg','Andoni Iraola','Shaun Maloney','Jakob Poulsen',
    'Stade Rennais','Legia Warszawa','Cruz Azul','Liga Profesional','Манчестер Юнайтед','Il Franchi',
    'Sir Jim Ratcliffe','Jim Ratcliffe','Ian Wright','David Beckham','Sir Alex Ferguson','Alex Ferguson',
    'Roy Keane','Rio Ferdinand','Alan Shearer','Micah Richards','Mark Goldbridge','Jorge Mendes',
    'Mikel Arteta','Ruben Amorim','Erik ten Hag','Luis Enrique','Jose Mourinho','Potential Starting'
  ];
  // A deliberately short set of distinctive, known aliases, not automatic surname matching.
  const aliases = {'De Bruyne':'Kevin De Bruyne','Van Dijk':'Virgil van Dijk'};
  const normalize = value => String(value || '').normalize('NFD')
    .replace(/\p{M}/gu, '').replace(/[’‘]/g, "'").replace(/[‐‑–]/g, '-')
    .toLowerCase().trim().replace(/\s+/g, ' ');
  const articleKey = url => {
    try {
      const u = new URL(url);
      if (u.protocol !== 'https:') return '';
      for (const k of [...u.searchParams.keys()]) if (/^utm_|^(fbclid|gclid)$/i.test(k)) u.searchParams.delete(k);
      u.searchParams.sort();
      return u.hostname.replace(/^www\./, '') + u.pathname.replace(/\/$/, '') + u.search;
    } catch { return ''; }
  };
  const hostFor = row => {
    // Prefer the article host (not the label of an individual RSS endpoint).
    try { return new URL(row.url).hostname.replace(/^www\./, ''); }
    catch { return String(row.publisher_domain || row.source || 'Unknown publisher'); }
  };
  const rowKey = row => row.id || articleKey(row.url);
  const namePattern = name => {
    const query = normalize(name).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return query ? new RegExp('(?:^|[^\\p{L}\\p{N}])' + query + '(?:$|[^\\p{L}\\p{N}])', 'u') : null;
  };
  const titleHasName = (title, name) => Boolean(namePattern(name)?.test(normalize(title)));
  const plausible = (name, blocked) => {
    const key = normalize(name);
    const words = key.split(' ');
    return words.length >= 2 && words.length <= 4 && key.length <= 70 &&
      /^[\p{L}]+(?:[-' ][\p{L}]+)*$/u.test(key) &&
      !words.some(w => excluded.has(w)) && !blocked.has(key);
  };
  const descending = (a, b) => Date.parse(b.date) - Date.parse(a.date);
  const byCount = (a, b) => b.count - a.count || a.name.localeCompare(b.name);
  function build(items, curated = []) {
    const known = new Map(curated.map(name => [normalize(name), name]));
    const patterns = curated.map(name => [name, namePattern(name)]);
    const aliasKeys = new Map();
    for(const [alias,full] of Object.entries(aliases)) {
      if(known.has(normalize(full))){
        patterns.push([known.get(normalize(full)),namePattern(alias)]);
        aliasKeys.set(normalize(alias),normalize(full));
      }
    }
    const blocked = new Set(items.flatMap(r => [r.club, r.source, r.league, r.author]).filter(Boolean).map(normalize));
    for (const name of nonPlayerNames) blocked.add(normalize(name));
    const profiles = new Map(), byRow = new Map();
    for (const row of items) {
      if (row.kind !== 'transfer' || !row.title || !Number.isFinite(Date.parse(row.date))) continue;
      const article = articleKey(row.url);
      if (!article) continue;
      const title = row.title + ' ' + (row.title_en || '');
      const normalizedTitle = normalize(title);
      const candidates = new Map();
      for (const [name, pattern] of patterns) if (pattern?.test(normalizedTitle)) candidates.set(normalize(name), name);
      for (const candidate of Array.isArray(row.possible_players) ? row.possible_players : []) {
        if(typeof candidate!=='string') continue;
        const name=candidate.replace(/[’']s$/i,'');
        if (!plausible(name, blocked) || !titleHasName(title, name)) continue;
        const id = aliasKeys.get(normalize(name)) || normalize(name);
        // Prefer a complete curated name over a partial heuristic match.
        if ([...candidates.keys()].some(n => n !== id && (' ' + n + ' ').includes(' ' + id + ' '))) continue;
        // Do not label explicit staff/source mentions as newly detected players.
        const titleKey=normalizedTitle,nameKey=normalize(name);
        if(['coach','manager','agent','journalist','reporter','president','owner','entrenador','allenatore','entraineur'].some(role=>titleKey.includes(role+' '+nameKey))) continue;
        candidates.set(id, known.get(id) || name);
      }
      byRow.set(rowKey(row), [...candidates.keys()]);
      for (const [id, name] of candidates) {
        if (!profiles.has(id)) profiles.set(id, {id, name, curated: known.has(id), articles: new Map()});
        const p = profiles.get(id);
        if (!p.curated && name.localeCompare(p.name) < 0) p.name = name;
        let report = p.articles.get(article);
        if (!report) {
          report = {url: row.url, title: row.title, title_en: row.title_en, date: row.date,
            source: row.source || hostFor(row), publisher: hostFor(row), language: row.language || 'Unknown', first_seen:row.first_seen,
            author: row.author || '', country: row.country || 'Unknown', clubs: new Set(), leagues: new Set(), sources: new Set(), rowIds: new Set()};
          p.articles.set(article, report);
        }
        // Merge multiple club-tagged copies of the same article without inflating counts.
        if (row.first_seen && (!report.first_seen || Date.parse(row.first_seen)<Date.parse(report.first_seen))) report.first_seen=row.first_seen;
        report.sources.add(row.source || hostFor(row));
        if (row.id) report.rowIds.add(row.id);
        if (row.club && row.club !== 'Other clubs') report.clubs.add(row.club);
        if (row.league && row.league !== 'Other / unclassified') report.leagues.add(row.league);
      }
    }
    const result = [];
    for (const p of profiles.values()) {
      const reports = [...p.articles.values()].sort(descending);
      const clubs = new Map(), publishers = new Map(), languages = new Set(), leagues = new Set();
      for (const report of reports) {
        for (const c of report.clubs) clubs.set(c, (clubs.get(c) || 0) + 1);
        for (const l of report.leagues) leagues.add(l);
        const pub = publishers.get(report.publisher) || {name: report.source, domain: report.publisher, count: 0};
        pub.count++;
        publishers.set(report.publisher, pub);
        languages.add(report.language);
      }
      result.push({id:p.id, name:p.name, curated:p.curated, reports,
        reportCount:reports.length, publisherCount:publishers.size,
        publishers:[...publishers.values()].sort(byCount), languages:[...languages].sort(), leagues:[...leagues].sort(),
        clubs:[...clubs].map(([name,count]) => ({name,count})).sort(byCount),
        earliest:reports[reports.length - 1], latest:reports[0]});
    }
    result.sort((a,b) => b.reportCount-a.reportCount || b.publisherCount-a.publisherCount ||
      Date.parse(b.latest.date)-Date.parse(a.latest.date) || a.name.localeCompare(b.name));
    const map = new Map(result.map(p => [p.id, p]));
    return {profiles: result, get: name => map.get(normalize(name)), namesFor: row =>
      (byRow.get(rowKey(row)) || []).map(id => map.get(id)?.name).filter(Boolean)};
  }
  const api = {build, normalize, articleKey, titleHasName};
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.AFProfiles = api;
})(typeof globalThis !== 'undefined' ? globalThis : this);
