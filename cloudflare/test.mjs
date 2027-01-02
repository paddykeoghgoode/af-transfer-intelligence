import {test} from 'node:test'
import assert from 'node:assert/strict'
import {DatabaseSync} from 'node:sqlite'
import {readFileSync} from 'node:fs'
import {spawnSync} from 'node:child_process'
import {createHash} from 'node:crypto'
import worker,{tick,feeds,parse} from './worker.mjs'

const now = Date.now(), minute = 60000
function fixture() {
  const sql = new DatabaseSync(':memory:')
  sql.exec(readFileSync(new URL('schema.sql',import.meta.url),'utf8'))
  const DB = {
    prepare(query) {
      const stmt = sql.prepare(query)
      let params = []
      return {
        bind(...args) { params=args; return this },
        run:()=>({meta:stmt.run(...params)}),
        all:()=>({results:stmt.all(...params)})
      }
    },
    batch(stmts) {
      sql.exec('BEGIN')
      try { stmts.forEach(s=>s.run()); sql.exec('COMMIT') }
      catch(e) { sql.exec('ROLLBACK'); throw e }
    }
  }
  return {sql,DB,ENABLED:'true',EXPORT_TOKEN:'test'}
}
const feed = (n=1,title='Manchester United interested in signing a striker') =>
  '<rss><channel>'+Array.from({length:n},(_,i)=>'<item><title><![CDATA['+title+
  ']]></title><link>https://example.org/'+i+'?utm_source=abc#top</link><pubDate>'+
  new Date(now-i*minute).toUTCString()+'</pubDate></item>').join('')+'</channel></rss>'
const get = env=>worker.fetch(new Request('https://pilot.example/pilot/data.json',{headers:{Authorization:'Bearer test'}}),env)

test('disabled by default, three priority sources, duplicate minute ignored, retry isolated',async()=>{
  const env = fixture(), seen=[]
  const request = async url=>{
    seen.push(url)
    return url===feeds[0].url ? new Response('',{status:503}) : new Response(feed())
  }
  await tick({},now,request)
  await Promise.all([tick(env,now,request),tick(env,now,request)])
  assert.deepEqual(seen,feeds.slice(0,3).map(f=>f.url))
  const data = await (await get(env)).json()
  assert.equal(data.sources[0].status,'failed')
  assert.equal(data.sources[1].status,'reachable')
  assert.equal(env.sql.prepare('SELECT due FROM pilot_sources WHERE failures=1').get().due,now+10*minute)
  for(let i=1;i<Math.ceil(feeds.length/3);i++) await tick(env,now+i*minute,request)
  assert.equal(new Set(seen).size,feeds.length)
})

test('backlog, validators, 304, corrections, expiry and protected export',async()=>{
  const env=fixture()
  env.sql.exec('UPDATE pilot_clock SET minute=0')
  const ask = async (time,handler)=>{
    await tick(env,time,async(url,options)=>url===feeds[0].url ? handler(options.headers) : new Response('',{status:503}))
    return (await (await get(env)).json()).items
  }
  for(const f of feeds.slice(1)) env.sql.prepare('INSERT OR REPLACE INTO pilot_sources(url,due) VALUES(?,?)').run(f.url,now+5e8)
  const reply=()=>new Response(feed(6),{headers:{etag:'v1'}})
  assert.equal((await ask(now,reply)).length,4)
  // Keep the focus on one publisher after the first poll.
  for(const f of feeds.slice(1)) env.sql.prepare('INSERT OR REPLACE INTO pilot_sources(url,due) VALUES(?,?)').run(f.url,now+5e8)
  let headers
  assert.equal((await ask(now+5*minute,h=>{headers=h;return reply()})).length,6)
  assert.equal(headers['If-None-Match'],undefined)
  const rows=await ask(now+10*minute,h=>{headers=h;return new Response(null,{status:304})})
  assert.equal(headers['If-None-Match'],'v1')
  assert.equal(rows.length,6)
  assert.equal(rows[0].id,createHash('sha256').update('https://example.org/0Manchester United').digest('hex').slice(0,20))
  const corrected=await ask(now+15*minute,()=>new Response(feed(1,'Manchester United sign striker')))
  assert.equal(corrected[0].title,'Manchester United sign striker')
  assert.equal(corrected.length,6)
  assert.equal((await worker.fetch(new Request('https://pilot.example/pilot/data.json'),env)).status,401)
  await ask(now+4*86400000,()=>new Response('bad'))
  assert.equal(env.sql.prepare('SELECT count(*) n FROM pilot_items').get().n,6)
  await ask(now+31*86400000,()=>new Response('bad'))
  assert.equal(env.sql.prepare('SELECT count(*) n FROM pilot_items').get().n,0)
})

test('Atom, related clubs, unsafe and oversized feeds',async()=>{
  const atom='<feed><entry><link href="https://example.org/test"/><title>Arsenal bid for Chelsea striker</title><updated>'+new Date(now).toISOString()+'</updated></entry></feed>'
  assert.deepEqual((await parse(atom,feeds[6],now)).rows.map(x=>x.club),['Arsenal','Chelsea'])
  await assert.rejects(parse('<!DOCTYPE rss>'+atom,feeds[0],now))
  await assert.rejects(parse(atom.replace('https://example.org/test','javascript:test'),feeds[0],now))
  const env=fixture()
  await tick(env,now,async()=>new Response('x'.repeat(524289)))
  assert.equal((await (await get(env)).json()).sources[0].failure_detail,'oversize')
})

test('existing Python snapshot builder consumes the Worker output',async()=>{
  const env=fixture()
  await tick(env,now,async()=>new Response(feed(1,'Manchester United interested in signing Jean-Philippe Mateta')))
  const result=spawnSync('python3',['-c',`
import tempfile, json, sys
from pathlib import Path
from cloudflare.export import export
with tempfile.TemporaryDirectory() as d:
    export(json.load(sys.stdin),Path(d))
    rows=json.loads((Path(d)/'data.json').read_text())['items']
    assert any('Jean-Philippe Mateta' in row.get('possible_players',[]) for row in rows), rows[0]
    assert json.loads((Path(d)/'clubs/manchester-united.json').read_text())['items']
`],{input:await (await get(env)).text(),cwd:new URL('../',import.meta.url),encoding:'utf8'})
  assert.equal(result.status,0,result.stderr)
})

test('United backup still produces a report when the main source fails and XML ends with a cache comment', async()=>{
  const backup = feeds.find(f=>f.title==='BBC Sport')
  const parsed = await parse(feed(1,'Striker linked with January move')+'<!-- cached -->',backup,now)
  assert.equal(parsed.rows[0].club,'Manchester United')
  assert.equal(backup.interval,5)
})

test('all league desks, European language labels, cross-club aliases and bounded schedule',async()=>{
  const teams=JSON.parse(spawnSync('python3',['-c','import json,league_desks;print(json.dumps([r[0] for r in league_desks.SECTIONS]))'],{cwd:new URL('../',import.meta.url),encoding:'utf8'}).stdout)
  assert.equal(teams.length,20)
  for(const name of teams) assert.ok(feeds.some(f=>f.club===name),name)
  assert.equal(new Set(feeds.map(f=>f.url)).size,feeds.length)
  assert.ok(feeds.reduce((sum,f)=>sum+1/f.interval,0)<3.8)
  const spanish=feeds.find(f=>f.title==='Fichajes')
  const {rows}=await parse(feed(1,'Fichaje de Man City y Spurs'),spanish,now)
  assert.deepEqual(rows.map(x=>x.club),['Manchester City','Tottenham'])
  assert.ok(rows.every(r=>r.kind==='transfer' && r.language==='Spanish'))
  const env=fixture()
  await tick(env,now,async url=>new Response(feed(10).replaceAll('example.org',new URL(url).hostname)))
  assert.equal(env.sql.prepare('SELECT count(*) n FROM pilot_items').get().n,8)
})

test('private export pages keep equal timestamps and reject malformed cursors',async()=>{
  const env=fixture()
  const put=env.sql.prepare('INSERT INTO pilot_items VALUES(?,?,?)')
  for(let i=0;i<605;i++){
    const id=i.toString(16).padStart(20,'0')
    put.run(id,now-Math.floor(i/400),JSON.stringify({id}))
  }
  const page=cursor=>worker.fetch(new Request('https://pilot.example/pilot/data.json?cursor='+cursor,
    {headers:{Authorization:'Bearer test'}}),env)
  const a=await (await get(env)).json()
  const b=await (await page(a.next_cursor)).json()
  const c=await (await page(b.next_cursor)).json()
  assert.deepEqual([a.items.length,b.items.length,c.items.length],[300,300,5])
  assert.equal(new Set([...a.items,...b.items,...c.items].map(r=>r.id)).size,605)
  assert.equal(c.next_cursor,null)
  assert.equal((await page('bad')).status,400)
})

import {official,headlines} from './official.mjs'
const delta=(env,args='')=>worker.fetch(new Request('https://pilot.example/pilot/changes'+args,
  {headers:{Authorization:'Bearer test'}}),env)
test('exclude archived items from live edition and page corrections by ingestion order',async()=>{
  const env=fixture()
  const put=env.sql.prepare('INSERT INTO pilot_items VALUES(?,?,?)')
  put.run('old',now-5*86400000,JSON.stringify({id:'old'}))
  assert.equal((await (await get(env)).json()).items.length,0)
  for(let i=0;i<305;i++)put.run(String(i),now,JSON.stringify({id:String(i)}))
  const a=await (await delta(env,'?after=0')).json()
  assert.equal(a.more,true)
  const b=await (await delta(env,'?after='+a.next)).json()
  assert.equal(b.items.length,6)
  assert.equal(b.more,false)
  assert.equal((await delta(env,'?after=-2')).status,400)
  assert.equal((await worker.fetch(new Request('https://pilot.example/pilot/changes'),env)).status,401)
})
test('official listings keep only dated club articles, never a speaker or a player status',()=>{
  assert.equal(official.length,20)
  const source=official.find(([club])=>club==='EVE')
  const item={postTitle:'Team news ahead of Leeds',postSlug:'/news/everton-preview',publishedDateTime:new Date(now).toISOString(),postStatus:'Published'}
  const data=[{}, {postSlug:'https://example.net/news/foo'}, {publishedDateTime:''},{postTitle:'Women’s team news'}].map(x=>({attributes:{...item,...x}}))
  const items=headlines(source,JSON.stringify({data}),now)
  assert.equal(items.length,1)
  assert.ok(items[0].topics.includes('team-news'))
  assert.equal(items[0].players,undefined)
})
test('bounded production cycle, active sources and budget guard',async()=>{
  const env={...fixture(),FAST_POLL:'true',OFFICIAL_NEWS:'true'}
  let calls=0
  await tick(env,now,async()=>{calls++;return new Response(feed(10))})
  assert.equal(calls,5)
  assert.ok(env.sql.prepare('SELECT count(*) n FROM pilot_items').get().n<=8)
  const data=await (await delta(env)).json()
  assert.equal(data.news.length,1)
  env.sql.prepare("UPDATE af_runtime SET payload=? WHERE name='usage'").run(JSON.stringify({...data.usage,writes:89000}))
  assert.equal((await delta(env)).status,429)
})

test('production rotation covers all publishers and all official clubs within the request cap',async()=>{
  const env={...fixture(),FAST_POLL:'true',OFFICIAL_NEWS:'true'}
  const seen=new Set()
  assert.equal(feeds.length,63)
  for(let i=0;i<20;i++){
    let calls=0
    await tick(env,now+i*minute,async url=>{
      calls++
      seen.add(url)
      return new Response(feed())
    })
    assert.ok(calls<=5)
  }
  assert.ok(feeds.every(f=>seen.has(f.url)))
  assert.equal(env.sql.prepare('SELECT count(*) n FROM af_runtime WHERE length(name)=3').get().n,20)
})

import {publisherRequest} from './worker.mjs'
test('same publisher redirects only, one hop and no forwarded validators',async()=>{
  for(const [location,ok] of [['https://www.example.org/rss',true],['/rss',true],['http://example.org/',false],['https://evil.example.org',false],['https://example.org:8080',false]]){
    const calls=[]
    const run=()=>publisherRequest('https://example.org/feed',{headers:{'User-Agent':'reader','If-None-Match':'a'},redirect:'manual'},async(u,o)=>{
      calls.push(o)
      return new Response(null,{status:308,headers:{location}})
    })
    if(ok){
      await run()
      assert.equal(calls.length,2)
      assert.deepEqual(calls[1].headers,{'User-Agent':'reader'})
    }else{
      await assert.rejects(run)
      assert.equal(calls.length,1)
    }
  }
})

import {matchRoute,rosterLookup} from './routes.mjs'
test('live matches require one fresh unique full name and explicit buyer',()=>{
  const roster={club:'Everton F.C.',players:['Jarrad Branthwaite'],observed_at:new Date(now).toISOString()}
  const buyers=new Map([['man utd','Manchester United'],['everton','Everton']])
  const match=(title,body='',data=[roster],author='')=>matchRoute(title,body,author,now,rosterLookup(data),buyers)
  const title='Man Utd are reportedly prepared to make a move to sign Everton defender Jarrad Branthwaite'
  assert.equal(match(title).from_club,'Everton')
  assert.equal(match('New target',title).to_club,'Manchester United')
  assert.equal(match(title,'',[roster,{...roster,club:'Liverpool'}]),undefined)
  assert.equal(match(title,'',[{...roster,observed_at:new Date(now-8*86400000).toISOString()}]),undefined)
  assert.equal(match(title,'',[roster],'Jarrad Branthwaite'),undefined)
  for(const line of [title+'?',title+' as replacement',title+' but player refuses',title.replace('Jarrad ',''),'Everton want to sign Jarrad Branthwaite','Man Utd monitor Jarrad Branthwaite fitness'])
    assert.equal(match(line),undefined)
})

import {replayMappings} from './worker.mjs'
import {setup,state} from './runtime.mjs'
test('versioned replay emits changes once, respects limits and retracts obsolete routes',async()=>{
  const {DB,sql}=fixture()
  await setup(DB)
  const names=rosterLookup([{club:'Manchester United',players:['Amad Diallo'],observed_at:new Date(now).toISOString()}])
  const put=sql.prepare('INSERT INTO pilot_items VALUES(?,?,?)')
  for(const [id,title] of ['AC Milan make move to sign Amad Diallo from Chelsea',
    'AC Milan make move to sign Amad Diallo from Manchester United',
    'AC Milan want to sign Amad Diallo','AC Milan in talks to sign Amad Diallo'].entries()){
    put.run(String(id),now,JSON.stringify({title,kind:'transfer',language:'English',date:new Date(now).toISOString()}))
  }
  const seq=()=>sql.prepare('SELECT max(rowid) AS n FROM pilot_items').get().n
  await replayMappings(DB,now,names)
  assert.equal(seq(),6)
  await replayMappings(DB,now,names)
  assert.equal(seq(),7)
  assert.equal((await state(DB,'mapping')).done,true)
  await replayMappings(DB,now,names)
  assert.equal(seq(),7)
  await replayMappings(DB,now,names,100)
  assert.equal(seq(),7)
  await replayMappings(DB,now,new Map(),101)
  await replayMappings(DB,now,new Map(),101)
  assert.equal(seq(),10)
  assert.equal(sql.prepare("SELECT count(*) n FROM pilot_items WHERE json_extract(payload,'$.to_club') IS NOT NULL").get().n,0)
})
test('publisher talks bind to a matching seller, with denials and rivals excluded',()=>{
  const roster=rosterLookup([{club:'Manchester United',players:['Amad Diallo'],observed_at:new Date(now).toISOString()}])
  const match=summary=>matchRoute('Milan transfer update',summary,'',now,roster,new Map([['ac milan','AC Milan']]))
  const story='By: Oliver Fisher AC Milan have made contact with Manchester United to discuss the feasibility of a deal for Amad Diallo, Fabrizio Romano reports.'
  assert.equal(match(story).to_club,'AC Milan')
  assert.equal(match(story.replace('Manchester United','Chelsea')),undefined)
  assert.equal(match(story+' Reports denied.'),undefined)
})
