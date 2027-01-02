import {official,headlines} from './official.mjs'
const day=86400000
// One small row per club plus the rolling daily totals. No change to existing feed tables.
const initialized=new WeakSet()
export async function setup(db){
  if(initialized.has(db))return
  await db.prepare('CREATE TABLE IF NOT EXISTS af_runtime (name TEXT PRIMARY KEY, payload TEXT NOT NULL)').run()
  initialized.add(db)
}
export async function state(db,key){
  const row=(await db.prepare('SELECT payload FROM af_runtime WHERE name=?').bind(key).all()).results[0]
  return row?JSON.parse(row.payload):{}
}
async function save(db,key,value){
  await db.prepare('INSERT INTO af_runtime VALUES(?,?) ON CONFLICT(name) DO UPDATE SET payload=excluded.payload')
    .bind(key,JSON.stringify(value)).run()
}
export async function officialTick(db,slot,now,request,readFeed){
  const source=official[slot%official.length]
  const key=source[0]
  let data
  try{
    const response=await request(source[2],{redirect:'manual',signal:AbortSignal.timeout(8000)})
    if(response.status!==200)throw Error('HTTP '+response.status)
    const items=headlines(source,await readFeed(response),now)
    data={checked:now,success:now,items}
  }catch(e){
    data={...await state(db,key),checked:now,error:/^HTTP \d{3}$|^oversize$/.test(e.message)?e.message:'listing unavailable'}
  }
  await save(db,key,data)
}
export async function allowance(db,now){
  const date=Math.floor(now/day)
  let usage=await state(db,'usage')
  if(usage.date!==date)usage={date,requests:0,writes:0,reads:0,cycles:0,imports:0}
  return usage
}
// Upper-bound reservations for this collector, not account-wide billing figures.
export async function reserve(db,now,poll){
  const usage=await allowance(db,now)
  const next={date:usage.date,requests:usage.requests+(poll?9:1),writes:usage.writes+(poll?(Math.floor(now/60000)%2===0?61:54):2),
    reads:usage.reads+(poll?1500:650),cycles:usage.cycles+Number(poll),imports:usage.imports+Number(!poll)}
  if(next.requests>15000||next.writes>89000||next.reads>4000000)return false
  await save(db,'usage',next)
  return true
}
export async function changes(db,query,now,states){
  const after=query.get('after')
  if(after!==null && !/^\d{1,15}$/.test(after))return new Response('Bad cursor',{status:400})
  const cap=300
  const rows=after===null ?
    (await db.prepare('SELECT rowid AS seq,payload FROM pilot_items ORDER BY rowid DESC LIMIT 300').all()).results.reverse():
    (await db.prepare('SELECT rowid AS seq,payload FROM pilot_items WHERE rowid>? ORDER BY rowid LIMIT 301').bind(Number(after)).all()).results
  const page=rows.slice(0,cap)
  const sources=states.map(f=>({title:f.title,checked:f.checked||0,ok:f.ok||0,failures:f.failures||0,
    next:f.due||0,latest:f.latest||0,error:f.error||''}))
  const news=(await db.prepare("SELECT name,payload FROM af_runtime WHERE length(name)=3").all()).results
    .map(r=>({club:r.name,...JSON.parse(r.payload)}))
  return Response.json({schema:2,updated:Math.max(...sources.map(f=>f.ok)),sources,
    items:page.map(r=>JSON.parse(r.payload)),next:page.at(-1)?.seq??Number(after),more:rows.length>cap,
    usage:await allowance(db,now),news},{headers:{'Cache-Control':'private, no-store'}})
}
