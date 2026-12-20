/* Lazy-loading monthly transfer archive, kept separate from the live news wire. */
(function (root) {
  'use strict';
  const profiles = typeof module !== 'undefined' && module.exports ? require('./profiles.js') : root.AFProfiles;
  const keyFor = r => {
    const key = profiles.articleKey(r.url);
    return key ? key + '|' + (r.club || 'Other clubs') : '';
  };
  const time = value => Date.parse(value);
  function merge(live, archived) {
    const rows = new Map();
    for (const row of [...archived, ...live]) {
      if (row.kind !== 'transfer' || !Number.isFinite(time(row.date))) continue;
      const key = keyFor(row);
      if (!key) continue;
      const prior = rows.get(key) || {};
      const next = {...prior, ...Object.fromEntries(Object.entries(row).filter(([,v]) =>
        v !== undefined && v !== null && v !== '' && (!Array.isArray(v) || v.length)))};
      if (Array.isArray(prior.possible_players) && row.title===prior.title && (!row.title_en||row.title_en===prior.title_en)) next.possible_players=prior.possible_players;
      for (const field of ['date', 'first_seen']) {
        const dates = [prior[field], row[field]].filter(v=>Number.isFinite(time(v)));
        if (dates.length) next[field] = dates.sort((a,b)=>time(a)-time(b))[0];
      }
      rows.set(key, next);
    }
    return [...rows.values()].sort((a,b)=>time(b.date)-time(a.date));
  }
  function within(rows, range, anchor) {
    if (range === 'all') return rows;
    const days = Number(range), end = time(anchor);
    if (!Number.isFinite(days) || days <= 0 || !Number.isFinite(end)) return rows;
    return rows.filter(r => time(r.date) >= end-days*86400000 && time(r.date) <= end+600000);
  }
  function months(reports) {
    const counts = new Map();
    for (const r of reports) {
      const t = time(r.date);
      if (!Number.isFinite(t)) continue;
      const month = new Date(t).toISOString().slice(0,7);
      counts.set(month,(counts.get(month)||0)+1);
    }
    const keys=[...counts.keys()].sort();
    if (!keys.length) return [];
    const result=[];
    const d=new Date(keys[0]+'-01T00:00:00Z');
    while(d.toISOString().slice(0,7)<=keys.at(-1)&&result.length<8){
      const month=d.toISOString().slice(0,7);
      result.push({month,count:counts.get(month)||0});d.setUTCMonth(d.getUTCMonth()+1);
    }
    return result;
  }
  const empty = () => ({manifest:null, shards:new Map(), items:[]});
  async function load(fetcher, previous=empty()) {
    const response = await fetcher('history/index.json', {cache:'no-cache'});
    if (response.status === 404) return null;
    if (!response.ok) throw Error('Archive index unavailable');
    const manifest = await response.json();
    if (manifest.schema_version !== 1 || !Array.isArray(manifest.months) || manifest.months.length>8 ||
        !Number.isInteger(manifest.rows) || manifest.rows<0 || manifest.rows>30000 ||
        !Number.isFinite(time(manifest.updated)))
      throw Error('Unsupported archive manifest');
    const shards = new Map();
    const seen = new Set();
    for (const month of manifest.months) {
      if (!/^\d{4}-(0[1-9]|1[0-2])\.json$/.test(month.file) || !/^[a-f0-9]{64}$/.test(month.sha256) ||
          seen.has(month.file) || !Number.isInteger(month.rows) || month.rows<0 || month.rows>30000)
        throw Error('Invalid archive shard');
      seen.add(month.file);
    }
    // A changed month is fetched only once per content hash; unaffected months stay in memory.
    await Promise.all(manifest.months.map(async month => {
      const cached = previous.shards.get(month.file);
      if (cached?.sha256 === month.sha256) {shards.set(month.file,cached);return}
      const r = await fetcher('history/'+month.file+'?v='+month.sha256, {cache:'force-cache'});
      if (!r.ok) throw Error('Archive month unavailable: '+month.file);
      const data = await r.json();
      if (!Array.isArray(data.items) || data.items.length!==month.rows) throw Error('Archive month row count mismatch');
      shards.set(month.file,{sha256:month.sha256,items:data.items});
    }));
    const items = manifest.months.flatMap(m=>shards.get(m.file).items);
    if (items.length!==manifest.rows) throw Error('Archive row count mismatch');
    return {manifest,shards,items};
  }
  const api={merge,within,months,load,empty};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(root)root.AFHistory=api;
})(typeof globalThis!=='undefined'?globalThis:this);
