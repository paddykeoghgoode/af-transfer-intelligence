/* A dependency-free DOM interaction smoke test. Not a browser layout test. */
const test=require('node:test');
const assert=require('node:assert/strict');
const vm=require('node:vm');
const fs=require('node:fs');
const path=require('node:path');
const root=path.join(__dirname,'..');

class Element {
  constructor(tag,text='') {
    this.tagName=tag.toUpperCase(); this._text=String(text); this.children=[];
    this.value=''; this.className=''; this.style={}; this.isConnected=true; this.attributes={};
    this.classList={remove:n=>{this.className=this.className.split(' ').filter(x=>x!==n).join(' ')}};
  }
  get textContent(){return this._text+this.children.map(c=>c.textContent).join(' ')}
  set textContent(v){this._text=String(v);this.children=[]}
  append(...nodes){this.children.push(...nodes)}
  replaceChildren(...nodes){this.children=nodes;this._text='';if(this.tagName==='SELECT')this.value=nodes[0]?.value??''}
  get options(){return this.children}
  querySelector(tag){return descendants(this).find(x=>x.tagName===tag.toUpperCase())||null}
  setAttribute(k,v){this.attributes[k]=v}
}
const descendants=e=>e.children.flatMap(c=>[c,...descendants(c)]);
function click(root,label){
  const button=descendants(root).find(x=>x.tagName==='BUTTON'&&x.textContent===label);
  assert.ok(button,'Missing button: '+label);button.onclick();
}
const wait=()=>new Promise(resolve=>setImmediate(resolve));

test('live wire stays recent while profiles can browse old reports and publisher filters',async()=>{
  const storage=new Map(), requested=[];
  const ids=Object.fromEntries(['nav','heading','q','lang','country','league','publisher','shuffle','randomsource','fresh','saved','translation','explore','status','cards'].map(id=>[id,new Element(['lang','country','league','publisher'].includes(id)?'select':'div')]));
  const row=(id,fields={})=>({id,title:'João Cancelo linked with Arsenal',club:'Arsenal',country:'United Kingdom',
    league:'Premier League',kind:'transfer',source:'Live Football',language:'English',url:'https://example.com/transfers/live',
    date:'2026-12-20T12:00:00Z',possible_players:['João Cancelo'],...fields});
  const old=row('old',{title:'October transfer report: João Cancelo',url:'https://older.example/transfers/october',
    date:'2026-10-10T12:00:00Z',first_seen:'2026-10-10T15:00:00Z',source:'Archive Football',language:'French',country:'France'});
  const onlyOld=row('historic',{title:'Anis Hadj Moussa transfer report',url:'https://older.example/transfers/november',
    date:'2026-11-18T12:00:00Z',source:'Archive Football',language:'French',country:'France',possible_players:['Anis Hadj Moussa']});
  const data={demo:false,updated:'2026-12-20T20:00:00Z',items:[row('live')],sources:[]};
  const manifest={schema_version:1,updated:data.updated,rows:2,articles:2,first_published:old.date,last_published:onlyOld.date,
    months:[{file:'2026-11.json',rows:1,sha256:'a'.repeat(64)},{file:'2026-10.json',rows:1,sha256:'b'.repeat(64)}]};
  const sandbox={console,URL,Option:function(text,value){const e=new Element('option',text);e.value=value;return e},
    document:{getElementById:id=>ids[id],createElement:tag=>new Element(tag)},
    localStorage:{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v)},setInterval:()=>{},
    fetch:async url=>{
      requested.push(url);
      const value=url==='data.json'?data:url==='history/index.json'?manifest:url.startsWith('history/2026-11')?{items:[onlyOld]}:{items:[old]};
      return {ok:true,json:async()=>value};
    }};
  vm.createContext(sandbox);
  for(const name of ['profiles.js','history.js'])vm.runInContext(fs.readFileSync(path.join(root,name),'utf8'),sandbox);
  const inline=fs.readFileSync(path.join(root,'index.html'),'utf8').split('<script>').at(-1).split('</script>')[0];
  vm.runInContext(inline,sandbox);
  await wait();
  assert.deepEqual(requested,['data.json']);
  assert.doesNotMatch(ids.cards.textContent,/October transfer report/);
  click(ids.nav,'Players');await wait();await wait();
  assert.equal(ids.cards.children.filter(x=>x.className==='player-card').length,2);
  assert.match(ids.cards.children[0].textContent,/João Cancelo/);
  assert.match(ids.explore.textContent,/2 archived articles/);
  click(ids.cards.children[0],'View profile');
  assert.match(ids.explore.textContent,/Unique reports\s+2/);
  assert.match(ids.explore.textContent,/Oct 2026/);
  assert.match(ids.explore.textContent,/Nov 2026/);
  assert.match(ids.cards.textContent,/October transfer report/);
  assert.match(ids.status.textContent,/2 reports in timeline/);
  const range=descendants(ids.explore).find(x=>x.id==='history-range');
  assert.ok(range);
  range.value='30';range.onchange();
  assert.doesNotMatch(ids.cards.textContent,/October transfer report/);
  assert.match(ids.status.textContent,/1 reports in timeline/);
  const all=descendants(ids.explore).find(x=>x.id==='history-range');
  all.value='all';all.onchange();
  assert.ok(ids.publisher.options.some(x=>x.value==='Archive Football'));
  ids.publisher.value='Archive Football';ids.publisher.onchange();
  assert.match(ids.cards.textContent,/October transfer report/);
  assert.match(ids.status.textContent,/1 reports in timeline/);
  click(ids.explore,'Follow player');
  assert.equal(JSON.parse(storage.get('af-player-pins'))[0],'João Cancelo');
  click(ids.nav,'Latest');
  assert.equal(ids.publisher.value,'');
  assert.doesNotMatch(ids.cards.textContent,/October transfer report/);
  assert.match(ids.cards.textContent,/João Cancelo/);
});
