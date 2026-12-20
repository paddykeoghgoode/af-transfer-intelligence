const test=require('node:test');
const assert=require('node:assert/strict');
const { merge, within, months, load, empty }=require('../history.js');
const { build }=require('../profiles.js');
const row=(id,fields={})=>({id,kind:'transfer',title:'João Cancelo linked with Arsenal',club:'Arsenal',
 url:'https://example.com/transfers/report',source:'Example',date:'2026-12-20T10:00:00Z',
 possible_players:['João Cancelo'],...fields});
test('retains older archived reports and deduplicates live overlap',()=>{
 const old=row('old',{url:'https://example.com/transfers/old',date:'2026-10-10T10:00:00Z'});
 const archived=row('archive',{title_en:'Joao Cancelo linked with Arsenal',first_seen:'2026-12-20T11:00:00Z'});
 const current=row('live',{url:'https://www.example.com/transfers/report/?utm_source=feed'});
 const rows=merge([current],[old,archived]);
 assert.equal(rows.length,2);
 assert.equal(rows[0].id,'live'); assert.equal(rows[0].title_en,archived.title_en);
 const p=build(rows,['João Cancelo']).profiles[0];
 assert.equal(p.reportCount,2); assert.equal(p.earliest.url,old.url);
 assert.equal(p.latest.first_seen,archived.first_seen);
 assert.equal(within(rows,'30','2026-12-20T21:00:00Z').length,1);
 assert.equal(within(rows,'90','2026-12-20T21:00:00Z').length,2);
 assert.deepEqual(months(p.reports),[{month:'2026-10',count:1},{month:'2026-11',count:0},{month:'2026-12',count:1}]);
});
test('fetches changed shards once and validates the manifest',async()=>{
 const hash='a'.repeat(64), other='b'.repeat(64);
 const old=row('1'), fresh=row('2',{url:'https://other.example/transfers/report'});
 let version=hash, requests=[];
 const fetcher=async url=>{
   requests.push(url);
   if(url==='history/index.json')return {ok:true,json:async()=>({schema_version:1,updated:'2026-12-20T21:00:00Z',
     rows:1,months:[{file:'2026-12.json',sha256:version,rows:1}]})};
   return {ok:true,json:async()=>({items:[version===hash?old:fresh]})}
 };
 const first=await load(fetcher,empty());
 assert.equal(first.items[0].id,'1');
 requests=[];
 const same=await load(fetcher,first);
 assert.equal(same.items[0].id,'1');assert.deepEqual(requests,['history/index.json']);
 version=other;
 const next=await load(fetcher,same);
 assert.equal(next.items[0].id,'2');
 assert.equal(requests.filter(x=>x.startsWith('history/2026')).length,1);
 await assert.rejects(load(async()=>({ok:true,json:async()=>({schema_version:1,rows:1,updated:'2026-12-20T21:00:00Z',
  months:[{file:'../bad.json',sha256:hash,rows:1}]})})),/Invalid archive shard/);
 assert.equal(await load(async()=>({status:404,ok:false})),null);
});
