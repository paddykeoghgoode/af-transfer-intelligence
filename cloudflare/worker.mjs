// Fixed publisher list. Neither HTTP clients nor feed entries select fetch targets.
export const feeds = [
  ['The Peoples Person','https://thepeoplesperson.com/feed/','Manchester United'],
  ['arseblog.news','https://arseblog.news/category/transfers/feed/','Arsenal'],
  ['Chelsea News','https://chelsea.news/feed/','Chelsea'],
  ['thisisanfield.com','https://www.thisisanfield.com/feed/','Liverpool'],
  ['barcauniversal.com','https://barcauniversal.com/feed/','Barcelona'],
  ['madriduniversal.com','https://madriduniversal.com/feed/','Real Madrid'],
  ['The Guardian Transfer Window','https://www.theguardian.com/football/transfer-window/rss'],
  ['BBC Sport','https://feeds.bbci.co.uk/sport/football/teams/manchester-united/rss.xml','Manchester United'],
  ['Sport Witness','https://sportwitness.co.uk/feed/']
].map(([title,url,club]) => ({title,url,club,interval:club ? 5 : 15}))

const minute = 60000, windowMs = 4320 * minute, maxBytes = 524288
const entities = {amp:'&',lt:'<',gt:'>',quot:'"',apos:"'",nbsp:' '}
function clean(value) {
  return value.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g,'$1')
    .replace(/&(#x[\da-f]+|#\d+|\w+);/gi,(all,key) => {
      if (!key.startsWith('#')) return Object.hasOwn(entities,key) ? entities[key] : all
      const code = Number(key.slice(1).replace(/^x/i,'0x'))
      return code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : ''
    }).replace(/<[^>]{0,1000}>/g,' ').replace(/[<>]/g,'').replace(/\s+/g,' ').trim()
}
function field(block,name) {
  return clean(new RegExp('<(?:'+name+')(?:\\s[^>]*)?>([\\s\\S]*?)</(?:'+name+')>','i').exec(block)?.[1] || '')
}
function canonical(link,base) {
  if (!link || link.length > 1024) return
  try {
    const url = new URL(link,base)
    if (!/^https?:$/.test(url.protocol) || url.username || url.password) return
    url.hash = ''
    for (const key of [...url.searchParams.keys()])
      if (/^(utm_|fbclid$|gclid$)/i.test(key)) url.searchParams.delete(key)
    return url.href
  } catch { return }
}
async function reportId(value) {
  const digest = await crypto.subtle.digest('SHA-256',new TextEncoder().encode(value))
  return Array.from(new Uint8Array(digest,0,10),b=>b.toString(16).padStart(2,'0')).join('')
}

// Limited RSS 2 / Atom subset. Ignore article bodies and never resolve entities.
export async function parse(xml,feed,now) {
  xml = xml.replace(/<!--[\s\S]*?-->/g, "")
  if (/<!DOCTYPE|<!ENTITY/i.test(xml) || !/<(rss|feed)\b/i.test(xml) ||
      !/<\/(rss|feed)>\s*$/i.test(xml)) throw Error('invalid feed')
  const rows = new Map()
  let latest = 0, count = 0
  for (const match of xml.matchAll(/<(item|entry)\b[^>]*>([\s\S]*?)<\/\1>/gi)) {
    if (++count > 40) break
    const block = match[2].slice(0,24000)
    const title = field(block,'title').slice(0,350)
    const href = block.match(/<link\b[^>]*\bhref=["']([^"']+)["']/i)?.[1]
    const url = canonical(field(block,'link') || clean(href || ''),feed.url)
    const published = Date.parse(field(block,'pubDate|published|dc:date') || field(block,'updated'))
    if (!url || !title || !Number.isFinite(published) || published > now + 10*minute) continue
    latest = Math.max(latest,published)
    if (published < now-windowMs || /\b(live blog|match report|match preview|highlights)\b/i.test(title)) continue
    const transfer = /\b(transfers?|signs?|signing|signed|bid|loan|contract|linked with|in talks|move for|targeting|monitoring|interested in|set to join)\b/i.test(title)
    const clubs = feeds.filter(f=>f.club && title.toLowerCase().includes(f.club.toLowerCase())).map(f=>f.club)
    if (/\bman (utd|united)\b/i.test(title)) clubs.push('Manchester United')
    if (/\bbarça\b/i.test(title)) clubs.push('Barcelona')
    if (feed.club && (!clubs.length || transfer)) clubs.push(feed.club)
    if (!clubs.length && transfer) clubs.push('Other clubs')
    for (const club of new Set(clubs)) {
      const id = await reportId(url+club)
      const row = {id,title,url,club,date:new Date(published).toISOString(),source:feed.title,
        language:'English',publisher_domain:new URL(url).hostname.replace(/^www\./,''),
        author:field(block,'dc:creator|author').slice(0,100),kind:transfer?'transfer':'news'}
      const snippet = field(block,'description|summary').slice(0,320)
      if (transfer && snippet && snippet !== title)
        Object.assign(row,{snippet,snippet_type:'publisher_description'})
      rows.set(id,row)
    }
  }
  if (!latest) throw Error('no valid dated entries')
  return {latest,rows:[...rows.values()].sort((a,b)=>b.date.localeCompare(a.date))}
}

async function readFeed(response) {
  if (Number(response.headers.get('content-length')) > maxBytes) throw Error('oversize')
  const reader = response.body.getReader(), decoder = new TextDecoder()
  let bytes = 0, xml = ''
  while (true) {
    const {value,done} = await reader.read()
    if (done) return xml + decoder.decode()
    if ((bytes += value.byteLength) > maxBytes) {
      await reader.cancel()
      throw Error('oversize')
    }
    xml += decoder.decode(value,{stream:true})
  }
}

async function poll(db,feed,now,request) {
  const headers = {'User-Agent':'AFTransferPilot/1.0 (RSS reader)'}
  if (feed.etag) headers['If-None-Match'] = feed.etag
  if (feed.modified) headers['If-Modified-Since'] = feed.modified
  const controller = new AbortController()
  const timeout = setTimeout(()=>controller.abort(),8000)
  let response, parsed
  try {
    response = await request(feed.url,{headers,signal:controller.signal,redirect:'manual'})
    if (response.status === 304 && feed.ok) parsed = {latest:feed.latest,rows:[]}
    else {
      if (response.status !== 200) throw Error('HTTP '+response.status)
      parsed = await parse(await readFeed(response),feed,now)
    }
  } catch (error) {
    const delay = Math.min(360,feed.interval * 2 ** Math.min(7,(feed.failures||0)+1))
    await db.prepare(`INSERT INTO pilot_sources(url,due,checked,failures,error) VALUES(?,?,?,1,?)
      ON CONFLICT(url) DO UPDATE SET due=excluded.due,checked=excluded.checked,
      failures=failures+1,error=excluded.error`).bind(feed.url,now+delay*minute,now,error.message.slice(0,100)).run()
    return
  } finally { clearTimeout(timeout) }

  const candidates = parsed.rows.map(row=>[row.id,Date.parse(row.date),JSON.stringify(row)])
  const existing = new Map()
  if (candidates.length) {
    const {results} = await db.prepare(`SELECT id,payload FROM pilot_items WHERE id IN
      (SELECT value FROM json_each(?))`).bind(JSON.stringify(candidates.map(x=>x[0]))).all()
    for (const row of results) existing.set(row.id,row.payload)
  }
  const changes = candidates.filter(([id,,payload])=> {
    const old = existing.get(id)
    return !old || (old !== payload && JSON.parse(old).source === feed.title)
  })
  // Hold validators until the entire backlog is durable. A 304 must never hide pending rows.
  const statements = changes.slice(0,4).map(values=>db.prepare(`INSERT INTO pilot_items VALUES(?,?,?)
    ON CONFLICT(id) DO UPDATE SET published=excluded.published,payload=excluded.payload
    WHERE json_extract(payload,'$.source')=json_extract(excluded.payload,'$.source')
    AND payload<>excluded.payload`).bind(...values))
  const validator = (key,old)=>changes.length>4 ? null :
    response.status===304 ? old : response.headers.get(key)?.slice(0,512) || null
  statements.push(db.prepare(`INSERT INTO pilot_sources(url,due,checked,ok,latest,etag,modified)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET due=excluded.due,checked=excluded.checked,
    ok=excluded.ok,latest=excluded.latest,etag=excluded.etag,modified=excluded.modified,failures=0,error=NULL`)
    .bind(feed.url,now+feed.interval*minute,now,now,parsed.latest,
      validator('etag',feed.etag),validator('last-modified',feed.modified)))
  await db.batch(statements)
}

async function sources(db) {
  const {results} = await db.prepare('SELECT * FROM pilot_sources').all()
  return feeds.map(feed=>({...feed,...results.find(row=>row.url===feed.url)}))
}

export async function tick(env,now,request=fetch) {
  if (env.ENABLED !== 'true') return
  const db = env.DB
  const slot = Math.floor(now/minute)
  const lock = await db.prepare('UPDATE pilot_clock SET minute=? WHERE id=1 AND minute<?').bind(slot,slot).run()
  if (!lock.meta.changes) return
  await db.prepare(`DELETE FROM pilot_items WHERE rowid IN
    (SELECT rowid FROM pilot_items WHERE published<? ORDER BY published LIMIT 8)`).bind(now-windowMs).run()
  const due = (await sources(db)).filter(f=>!f.due || f.due<=now)
    .sort((a,b)=>(a.due||0)-(b.due||0) || a.interval-b.interval)
  await Promise.all(due.slice(0,2).map(feed=>poll(db,feed,now,request)))
}

const iso = value=>value ? new Date(value).toISOString() : null
export default {
  async scheduled(event,env) {
    await tick(env,Math.floor(event.scheduledTime/minute)*minute)
  },
  async fetch(request,env) {
    if (!env.EXPORT_TOKEN || request.headers.get('Authorization') !== 'Bearer '+env.EXPORT_TOKEN)
      return new Response('Unauthorised',{status:401})
    if (request.method !== 'GET' || new URL(request.url).pathname !== '/pilot/data.json')
      return new Response('Not found',{status:404})
    const now = Date.now(), states = await sources(env.DB)
    const {results} = await env.DB.prepare(`SELECT payload FROM pilot_items WHERE published>=?
      ORDER BY published DESC LIMIT 300`).bind(now-windowMs).all()
    const items = results.map(row=>JSON.parse(row.payload))
    const updated = iso(Math.max(...states.map(f=>f.ok||0)))
    const status = states.map(f=>({title:f.title,url:f.url,language:'English',
      status:f.failures?'failed':f.ok?'reachable':'pending',latest_entry:iso(f.latest),
      freshness:!f.latest?'unknown':f.latest>=now-windowMs?'recent':'stale',
      reports:items.filter(i=>i.source===f.title).length,last_checked:iso(f.checked),
      last_success:iso(f.ok),failure_detail:f.error||null}))
    return Response.json({demo:false,pilot:true,updated,items,sources:status},
      {headers:{'Cache-Control':'private, no-store'}})
  }
}
