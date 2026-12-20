const test = require('node:test');
const assert = require('node:assert/strict');
const { build, titleHasName, articleKey } = require('../profiles.js');

const row = (id, fields = {}) => ({
  id, kind: 'transfer', title: 'João Cancelo linked with Arsenal', club: 'Arsenal',
  url: 'https://example.com/report', source: 'Example Football', publisher_domain: 'example.com',
  date: '2026-01-03T10:00:00Z', language: 'Portuguese', possible_players: ['João Cancelo'], ...fields
});
test('deduplicates club-tagged copies and normalises spelling', () => {
  const idx = build([
    row('1'),
    row('2', {club: 'Barcelona', url:'https://www.example.com/report/?utm_source=test', source:'Example Transfers'}),
    row('3', {club: 'Barcelona', url:'https://other.example/report', source:'Other', title:'Joao Cancelo signs?', possible_players:['Joao Cancelo'], language:'English', date:'2026-01-04T10:00:00Z'}),
  ], ['João Cancelo']);
  const p = idx.get('Joao Cancelo');
  assert.equal(idx.profiles.length, 1);
  assert.equal(p.name, 'João Cancelo');
  assert.equal(p.reportCount, 2);
  assert.equal(p.publisherCount, 2);
  assert.deepEqual(p.clubs, [{name:'Barcelona',count:2},{name:'Arsenal',count:1}]);
  assert.deepEqual(p.languages,['English','Portuguese']);
  assert.equal(p.latest.source, 'Other');
  assert.equal(p.earliest.source, 'Example Football');
  assert.equal(p.earliest.sources.size, 2);
  assert.deepEqual(idx.namesFor(row('2')), ['João Cancelo']);
});
test('rejects news, non-player labels, reporters and candidates absent from headlines', () => {
  const idx = build([
    row('1',{title:'Fabrizio Romano: Man Utd linked with João Cancelo', possible_players:['Fabrizio Romano','Man Utd','João Cancelo','Fictional Player']}),
    row('2',{kind:'news',title:'João Cancelo injury update',url:'https://example.com/news'}),
    row('3',{title:'Reporter Morgan Smith reports on transfer',author:'Morgan Smith',possible_players:['Morgan Smith'],url:'https://example.com/report2'}),
  ],['João Cancelo']);
  assert.deepEqual(idx.profiles.map(p=>p.name), ['João Cancelo']);
  assert.equal(idx.profiles[0].reportCount, 1);
});
test('matches full names across translations without substring matches', () => {
  assert.equal(titleHasName('Joao Cancelo agrees a move','João Cancelo'),true);
  assert.equal(titleHasName('Bendouane Nouari','Nouar'),false);
  assert.equal(titleHasName('Holly O’Neill joins','Holly O\'Neill'),true);
  assert.equal(articleKey('https://www.example.com/story/?utm_source=a&b=2&a=1#headline'),'example.com/story?a=1&b=2');
  assert.equal(articleKey('javascript:alert(1)'),'');
  const idx=build([row('1',{title:'Oferta por el jugador',title_en:'Bid for João Cancelo',possible_players:[]})],['João Cancelo']);
  assert.equal(idx.profiles.length,1);
});
test('historical names exclude reviewed staff/club labels and merge a known alias',()=>{
  const idx=build([
    row('1',{title:'Fabrizio Romano: De Bruyne deal update',possible_players:['De Bruyne','Fabrizio Romano']}),
    row('2',{url:'https://other.example/story',title:'Kevin De Bruyne linked with Arsenal',possible_players:['Kevin De Bruyne']}),
    row('3',{url:'https://other.example/coach',title:"Gigi Becali's transfer comments on Stade Rennais",possible_players:["Gigi Becali's","Stade Rennais"]}),
    row('4',{url:'https://other.example/source',title:'Coach Morgan Smith discusses transfer',possible_players:['Morgan Smith']})
  ],['Kevin De Bruyne']);
  assert.deepEqual(idx.profiles.map(p=>p.name),['Kevin De Bruyne']);
  assert.equal(idx.profiles[0].reportCount,2);
});
