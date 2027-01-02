import {state,setup,reserve,officialTick,changes} from './runtime.mjs'
import squads from '../wiki-roster.json' with {type:'json'}
import {matchRoute,rosterLookup} from './routes.mjs'
let roster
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
  ['Sport Witness','https://sportwitness.co.uk/feed/'],
  ["BBC Sport Aston Villa", "https://feeds.bbci.co.uk/sport/football/teams/aston-villa/rss.xml", "Aston Villa", 18],
  ["BBC Sport Bournemouth", "https://feeds.bbci.co.uk/sport/football/teams/afc-bournemouth/rss.xml", "Bournemouth", 18],
  ["BBC Sport Brentford", "https://feeds.bbci.co.uk/sport/football/teams/brentford/rss.xml", "Brentford", 18],
  ["BBC Sport Brighton", "https://feeds.bbci.co.uk/sport/football/teams/brighton-and-hove-albion/rss.xml", "Brighton", 18],
  ["BBC Sport Coventry City", "https://feeds.bbci.co.uk/sport/football/teams/coventry-city/rss.xml", "Coventry City", 18],
  ["BBC Sport Crystal Palace", "https://feeds.bbci.co.uk/sport/football/teams/crystal-palace/rss.xml", "Crystal Palace", 18],
  ["BBC Sport Everton", "https://feeds.bbci.co.uk/sport/football/teams/everton/rss.xml", "Everton", 18],
  ["BBC Sport Fulham", "https://feeds.bbci.co.uk/sport/football/teams/fulham/rss.xml", "Fulham", 18],
  ["BBC Sport Hull City", "https://feeds.bbci.co.uk/sport/football/teams/hull-city/rss.xml", "Hull City", 18],
  ["BBC Sport Ipswich Town", "https://feeds.bbci.co.uk/sport/football/teams/ipswich-town/rss.xml", "Ipswich Town", 18],
  ["BBC Sport Leeds United", "https://feeds.bbci.co.uk/sport/football/teams/leeds-united/rss.xml", "Leeds United", 18],
  ["BBC Sport Manchester City", "https://feeds.bbci.co.uk/sport/football/teams/manchester-city/rss.xml", "Manchester City", 18],
  ["BBC Sport Newcastle United", "https://feeds.bbci.co.uk/sport/football/teams/newcastle-united/rss.xml", "Newcastle United", 18],
  ["BBC Sport Nottingham Forest", "https://feeds.bbci.co.uk/sport/football/teams/nottingham-forest/rss.xml", "Nottingham Forest", 18],
  ["BBC Sport Sunderland", "https://feeds.bbci.co.uk/sport/football/teams/sunderland/rss.xml", "Sunderland", 18],
  ["BBC Sport Tottenham", "https://feeds.bbci.co.uk/sport/football/teams/tottenham-hotspur/rss.xml", "Tottenham", 18],
  ["Football Italia", "https://football-italia.net/feed/", null, 45, "English"],
  ["Get French Football News Transfers", "https://www.getfootballnewsfrance.com/category/transfers/feed/", null, 45, "English"],
  ["Get German Football News Transfers", "https://www.getfootballnewsgermany.com/category/transfers/feed/", null, 45, "English"],
  ["Get Italian Football News Transfers", "https://www.getfootballnewsitaly.com/category/transfers/feed/", null, 45, "English"],
  ["getfootballnewsspain.com", "https://www.getfootballnewsspain.com/category/transfers/feed/", null, 45, "English"],
  ["Fichajes", "https://www.fichajes.net/rss.xml", null, 45, "Spanish"],
  ["TuttoMercatoWeb", "https://www.tuttomercatoweb.com/rss/", null, 45, "Italian"],
  ["Voetbal Primeur", "https://www.voetbalprimeur.nl/rss.xml", null, 45, "Dutch"],
  ["Turkish Football", "https://turkish-football.com/feed/", null, 45, "English"],
  ["Voetbalprimeur Belgium", "https://www.voetbalprimeur.be/rss.xml", null, 45, "Dutch"],
  ["Maisfutebol", "https://maisfutebol.iol.pt/rss.xml", null, 45, "Portuguese"],
  ["Foot Mercato", "https://www.footmercato.net/flux-rss", null, 45, "French"],
  ["FCB Inside", "https://fcbinside.de/feed/", "Bayern Munich", 45, "German"],
  ["Football Espana", "https://www.football-espana.net/feed", null, 45, "English"],
  ["footballscotland.co.uk", "https://www.footballscotland.co.uk/?service=rss", null, 45, "English"],
  ["Kicker", "https://newsfeed.kicker.de/news/fussball", null, 45, "German"],
  ["Transfermarkt de", "https://www.transfermarkt.de/rss/news", null, 45, "German"],
  ["Transfermarkt it", "https://www.transfermarkt.it/rss/news", null, 45, "Italian"],
  ["Transfermarkt es", "https://www.transfermarkt.es/rss/news", null, 45, "Spanish"],
  ["Transfermarkt pt", "https://www.transfermarkt.pt/rss/news", null, 45, "Portuguese"],
  // Additional regional and national desks share the existing four production slots.
  ["Manchester Evening News MUFC Transfers","https://www.manchestereveningnews.co.uk/all-about/manchester-united-transfer-news?service=rss","Manchester United",24],
  ["Manchester Evening News City Transfers","https://www.manchestereveningnews.co.uk/all-about/manchester-city-transfer-news?service=rss","Manchester City",24],
  ["Liverpool Echo LFC Transfers","https://www.liverpoolecho.co.uk/all-about/liverpool-fc-transfer-news?service=rss","Liverpool",24],
  ["Liverpool Echo Everton Transfers","https://www.liverpoolecho.co.uk/all-about/everton-fc-transfer-news?service=rss","Everton",24],
  ["Teamtalk","https://www.teamtalk.com/feed",null,24],
  ["CaughtOffside","https://www.caughtoffside.com/feed/",null,24],
  ["Football Insider","https://www.footballinsider247.com/feed/",null,24],
  ["Football365","https://www.football365.com/feed",null,24],
  ["Inside Futbol","https://insidefutbol.com/feed/",null,24],
  ["The Hard Tackle","https://thehardtackle.com/feed/",null,24],
  ["The Chelsea Chronicle","https://www.thechelseachronicle.com/feed/","Chelsea",24],
  ["Goodison News","https://www.goodisonnews.com/feed/","Everton",24],
  ["Football FanCast","https://www.footballfancast.com/feed/",null,24],
  ["Now Arsenal","https://www.nowarsenal.com/feed/","Arsenal",24],
  ["MOT Leeds News","https://motleedsnews.com/feed/","Leeds United",24],
  ["Sports Mole","https://sportsmole.co.uk/football/rss.xml",null,24],
  ["FootballTransfers","https://footballtransfers.com/feed/",null,24],
  ["Stretty News","https://strettynews.com/feed/","Manchester United",24]
].map(([title,url,club,interval=club ? 5 : 15,language='English']) => ({title,url,club,interval,language}))

const clubNames = [...new Set(feeds.map(f=>f.club).filter(Boolean).concat([
  'Juventus','Inter Milan','AC Milan','Roma','Napoli','Lazio','Atalanta','Borussia Dortmund',
  'Bayer Leverkusen','RB Leipzig','Atletico Madrid','Sevilla','Valencia','Villarreal','Real Sociedad',
  'Paris Saint-Germain','Marseille','Lyon','Monaco','Benfica','Porto','Sporting CP','Ajax','PSV',
  'Feyenoord','Celtic','Rangers','Galatasaray','Fenerbahce'
]))]
const aliases = new Map(clubNames.map(c=>[c.toLowerCase(),c]))
for (const [alias,club] of Object.entries({
  'man city':'Manchester City',spurs:'Tottenham',newcastle:'Newcastle United',leeds:'Leeds United',
  ipswich:'Ipswich Town',coventry:'Coventry City',psg:'Paris Saint-Germain',bayern:'Bayern Munich',
  dortmund:'Borussia Dortmund','atlético madrid':'Atletico Madrid','fenerbahçe':'Fenerbahce'
})) aliases.set(alias,club)
const buyers = new Map([...aliases,['southampton','Southampton'],['tottenham hotspur','Tottenham'],['man utd','Manchester United'],['man united','Manchester United']])
const clubsPattern = new RegExp('\\b('+[...aliases.keys()].sort((a,b)=>b.length-a.length).join('|')+')\\b','gi')
const foreignMove = /\b(?:fichaj\w*|traspaso\w*|cedido|mercato|transfert\w*|prêt|calciomercato|prestito|cessione|ingaggio|wechsel\w*|verpflicht\w*|leihe|overstap|huurtransfer|transferência|contrata\w*|empréstimo|bonservis|kiralık)\b/iu

const archiveMs=30*86400000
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
    const snippet = field(block,'description|summary').slice(0,320)
    const author = field(block,'dc:creator|author').slice(0,100)
    const route = feed.language==='English' && matchRoute(title,snippet,author,now,roster??=rosterLookup(squads),buyers)
    const transfer = !!route || foreignMove.test(title) || /\b(transfers?|signs?|signing|signed|bid|loan|contract|linked with|in talks|move for|targeting|monitoring|interested in|set to join)\b/i.test(title)
    const clubs = Array.from(title.matchAll(clubsPattern),m=>aliases.get(m[0].toLowerCase()))
    if (/\bman (utd|united)\b/i.test(title)) clubs.push('Manchester United')
    if (/\bbarça\b/i.test(title)) clubs.push('Barcelona')
    if(route)clubs.push(route.to_club)
    if (feed.club && (!clubs.length || transfer)) clubs.push(feed.club)
    if (!clubs.length && transfer) clubs.push('Other clubs')
    for (const club of new Set(clubs)) {
      const id = await reportId(url+club)
      const row = {id,title,url,club,date:new Date(published).toISOString(),source:feed.title,
        language:feed.language,publisher_domain:new URL(url).hostname.replace(/^www\./,''),
        author,kind:transfer?'transfer':'news'}
      if(route)Object.assign(row,route)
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

export async function publisherRequest(url,options,request) {
  const first=await request(url,options)
  if (![301,302,307,308].includes(first.status)) return first
  const location=first.headers.get('Location')
  if (!location) return first
  const target=new URL(location,url)
  const host=u=>u.hostname.replace(/^www\./,'')
  if (target.protocol!=='https:' || target.port || target.username || target.password ||
      host(target)!==host(new URL(url)) || target.href===url)
    throw Error('Rejected publisher redirect')
  await first.body?.cancel()
  // One redirect only, with the original timeout and no forwarded validators.
  return request(target.href,{...options,redirect:'manual',headers:{'User-Agent':options.headers['User-Agent']}})
}

async function poll(db,feed,now,request,limit) {
  const headers = {'User-Agent':'AFTransferPilot/1.0 (RSS reader)'}
  if (feed.etag) headers['If-None-Match'] = feed.etag
  if (feed.modified) headers['If-Modified-Since'] = feed.modified
  const controller = new AbortController()
  const timeout = setTimeout(()=>controller.abort(),8000)
  let response, parsed
  try {
    response = await publisherRequest(feed.url,{headers,signal:controller.signal,redirect:'manual'},request)
    if (response.status === 304 && feed.ok) parsed = {latest:feed.latest,rows:[]}
    else {
      if (response.status !== 200) throw Error('HTTP '+response.status)
      parsed = await parse(await readFeed(response),feed,now)
    }
  } catch (error) {
    const delay = Math.min(90,feed.interval * 2 ** Math.min(7,(feed.failures||0)+1))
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
  const statements = changes.slice(0,limit).map(values=>db.prepare(`INSERT INTO pilot_items VALUES(?,?,?)
    ON CONFLICT(id) DO UPDATE SET rowid=(SELECT max(rowid)+1 FROM pilot_items),published=excluded.published,payload=excluded.payload
    WHERE json_extract(payload,'$.source')=json_extract(excluded.payload,'$.source')
    AND payload<>excluded.payload`).bind(...values))
  const validator = (key,old)=>changes.length>limit ? null :
    response.status===304 ? old : response.headers.get(key)?.slice(0,512) || null
  // Accelerate publishers with a backlog or recent transfer activity. Let quiet feeds rest.
  const hot=parsed.rows.some(r=>r.kind==='transfer' && Date.parse(r.date)>now-15*minute)
  const wait=changes.length>limit?2:hot?Math.min(5,feed.interval):
    parsed.latest<now-6*3600000?Math.min(60,feed.interval*2):feed.interval
  statements.push(db.prepare(`INSERT INTO pilot_sources(url,due,checked,ok,latest,etag,modified)
    VALUES(?,?,?,?,?,?,?) ON CONFLICT(url) DO UPDATE SET due=excluded.due,checked=excluded.checked,
    ok=excluded.ok,latest=excluded.latest,etag=excluded.etag,modified=excluded.modified,failures=0,error=NULL`)
    .bind(feed.url,now+wait*minute,now,now,parsed.latest,
      validator('etag',feed.etag),validator('last-modified',feed.modified)))
  await db.batch(statements)
}

async function sources(db) {
  const {results} = await db.prepare('SELECT * FROM pilot_sources').all()
  return feeds.map(feed=>({...feed,...results.find(row=>row.url===feed.url)}))
}

// Increment when matching semantics change. Walk the pre-deployment rows
// backwards so advancing rowid for the WP changes feed cannot create a loop.
export const mappingVersion = 2
export async function replayMappings(db,now,names,version=mappingVersion){
  const progress=await state(db,'mapping')
  if(progress.version===version && progress.done)return
  const before=progress.version===version?progress.before:Number.MAX_SAFE_INTEGER
  const rows=(await db.prepare('SELECT rowid AS seq,payload FROM pilot_items WHERE rowid<? ORDER BY rowid DESC LIMIT 40').bind(before).all()).results
  const writes=[]
  let cursor=before
  for(const {seq,payload} of rows){
    cursor=seq
    const row=JSON.parse(payload)
    if(row.language!=='English' || row.kind!=='transfer' || Date.parse(row.date)<now-archiveMs)continue
    if(row.relationship_evidence && row.relationship_evidence!=='direct_squad_match')continue
    const route=matchRoute(row.title,row.snippet||'',row.author||'',now,names,buyers)
    if(!route && !row.relationship_evidence)continue
    if(route && Object.keys(route).every(k=>route[k]===row[k]))continue
    for(const k of ['player_candidate','from_club','to_club','squad_observed','relationship_evidence'])delete row[k]
    Object.assign(row,route)
    writes.push(db.prepare('UPDATE pilot_items SET rowid=(SELECT max(rowid)+1 FROM pilot_items),payload=? WHERE rowid=? AND payload=?')
      .bind(JSON.stringify(row),seq,payload))
    if(writes.length===2)break
  }
  const done=rows.length<40 && (!rows.length || cursor===rows.at(-1).seq)
  writes.push(db.prepare("INSERT INTO af_runtime VALUES('mapping',?) ON CONFLICT(name) DO UPDATE SET payload=excluded.payload")
    .bind(JSON.stringify({version,before:cursor,done})))
  await db.batch(writes)
}

export async function tick(env,now,request=fetch) {
  if (env.ENABLED !== 'true') return
  const db = env.DB
  const slot = Math.floor(now/minute)
  const lock = await db.prepare('UPDATE pilot_clock SET minute=? WHERE id=1 AND minute<?').bind(slot,slot).run()
  if (!lock.meta.changes) return
  await setup(db)
  if(!await reserve(db,now,true))return
  if(env.OFFICIAL_NEWS==='true')await officialTick(db,slot,now,request,readFeed)
  await db.prepare(`DELETE FROM pilot_items WHERE rowid IN
    (SELECT rowid FROM pilot_items WHERE published<? ORDER BY published LIMIT 8)`).bind(now-archiveMs).run()
  const due = (await sources(db)).filter(f=>!f.due || f.due<=now)
    .sort((a,b)=>(a.due||0)-(b.due||0) || a.interval-b.interval)
  // At most eight report mutations, including when a fourth catch-up slot is used.
  const batch = due.slice(0,env.FAST_POLL==='true'?4:3)
  await Promise.all(batch.map((feed,i)=>poll(db,feed,now,request,
    batch.length===4 ? 2 : batch.length < 3 ? 4 : i === slot%3 ? 2 : 3)))
  if(slot%2===0)await replayMappings(db,now,roster??=rosterLookup(squads))
}

const iso = value=>value ? new Date(value).toISOString() : null
export default {
  async scheduled(event,env) {
    await tick(env,Math.floor(event.scheduledTime/minute)*minute)
  },
  async fetch(request,env) {
    if (!env.EXPORT_TOKEN || request.headers.get('Authorization') !== 'Bearer '+env.EXPORT_TOKEN)
      return new Response('Unauthorised',{status:401})
    const url=new URL(request.url)
    if(request.method==='GET' && url.pathname==='/pilot/changes'){
      const db=env.DB, now=Date.now()
      await setup(db)
      if(!await reserve(db,now,false))return new Response('Daily budget reached',{status:429})
      return changes(db,url.searchParams,now,await sources(db))
    }
    if (request.method !== 'GET' || url.pathname !== '/pilot/data.json')
      return new Response('Not found',{status:404})
    const cursor = new URL(request.url).searchParams.get('cursor')
    if (cursor !== null && !/^[0-9]{13}:[a-f0-9]{20}$/.test(cursor))
      return new Response('Invalid cursor',{status:400})
    const now = Date.now(), states = await sources(env.DB)
    const [before,id] = cursor ? cursor.split(':') : [Number.MAX_SAFE_INTEGER,'']
    const {results} = await env.DB.prepare(`SELECT published,id,payload FROM pilot_items
      WHERE published>=? AND (published,id)<(?,?)
      ORDER BY published DESC,id DESC LIMIT 301`).bind(now-windowMs,Number(before),id).all()
    const last = results[299]
    const next_cursor = results.length>300 ? last.published+':'+last.id : null
    const items = results.slice(0,300).map(row=>JSON.parse(row.payload))
    const updated = iso(Math.max(...states.map(f=>f.ok||0)))
    const status = states.map(f=>({title:f.title,url:f.url,language:f.language,
      status:f.failures?'failed':f.ok?'reachable':'pending',latest_entry:iso(f.latest),
      freshness:!f.latest?'unknown':f.latest>=now-windowMs?'recent':'stale',
      reports:items.filter(i=>i.source===f.title).length,last_checked:iso(f.checked),
      last_success:iso(f.ok),failure_detail:f.error||null}))
    return Response.json({demo:false,pilot:true,updated,items,next_cursor,sources:status},
      {headers:{'Cache-Control':'private, no-store'}})
  }
}
