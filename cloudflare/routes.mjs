// Only direct assertions about one unambiguous full roster name qualify.
// Feed ownership and article tags never establish either side of a move.
const key = s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim()
const exclude=/\b(?:deny|denied|denies|not|no|never|former|previously|rejected|unlikely|should|urged|must|might|could|would|if|alternative|replacement|agent|loan|return|contract|failed|withdrawn|dismissed|rumours dismissed|roundup|live|against|instead|without|ruled out|knocked back|turned down|won t|isn t|last summer|last year|injury|fitness|recovery|report card|denial|dismiss|reject|rejects|staying|stays|refuse|refuses|refused|shut down|blow|returning|recall|ends interest|miss out|last season|ago|previous|hopes dashed)\b/
const intent=/^(?:(?:are|is|have|has|reportedly|now|also) ){0,3}(?:want to sign|in talks to sign|keen to (?:sign|land)|interested in(?: signing)?|looking to sign|eyeing|targeting|closing in on|prepared to make a move to sign|open(?:ed)? talks to sign|make (?:a )?move (?:for|to sign)|submit(?:ted)? (?:an? )?(?:offer|bid) for|step up|want)\b/
const role=/^(?:(?:attacking|defensive|central) )?(?:midfielder|striker|defender|forward|winger|goalkeeper|left back|right back|centre back|attacker)$/
export function rosterLookup(squads){
  const names=new Map()
  for(const {club,players,observed_at} of Object.values(squads)){
    if(!club || !Array.isArray(players))continue
    for(const name of players){
      const k=key(name)
      if(!k.includes(' '))continue
      names.set(k,names.has(k)?null:{name,club:club.replace(/ (?:A\.)?F\.C\.$/,''),seen:observed_at})
    }
  }
  return names
}

export function matchRoute(title,summary,author,now,names,buyers){
  if(/[?]/.test(title+summary) || exclude.test(key(title+' '+summary)))return
  const lines=[key(title),key(summary.split(/[.!?]/)[0]).replace(/^by [a-z]+ [a-z]+ /,'')]
  if(!lines.some(line=>/\b(?:want|talks|keen|interested|looking|eyeing|targeting|closing|prepared|open|opened|make|submit|submitted|step|contact|discussions|agreement)\b/.test(line)))return
  const people=new Set()
  for(const line of lines){
    const words=line.split(' ')
    for(let i=0;i<words.length;i++)for(let j=i+2;j<=Math.min(i+5,words.length);j++){
      const k=words.slice(i,j).join(' ')
      if(names.has(k))people.add(k)
    }
  }
  if(people.size!==1)return
  const [k]=people, person=names.get(k)
  if(!person || key(author)===k || !(Date.parse(person.seen)<=now && Date.parse(person.seen)>=now-7*86400000))return
  const targets=new Set()
  for(const line of lines){
    const idx=(' '+line+' ').indexOf(' '+k+' ')
    if(idx<0)continue
    const before=line.slice(0,idx).trim(), after=line.slice(idx+k.length).trim()
    for(const [alias,buyer] of buyers){
      if(!before.startsWith(alias+' '))continue
      const phrase=before.slice(alias.length+1)
      const origin=key(person.club)
      if([key(buyer),alias].includes(origin) || buyers.get(origin)===buyer)continue
      if(after.startsWith('from ') && after!=='from '+origin && buyers.get(after.slice(5))!==person.club)continue
      if((phrase==='have made contact with '+origin+' to discuss the feasibility of a deal for' && (!after || after==='fabrizio romano reports')) ||
         (phrase==='have reportedly reached a preliminary agreement with' && /^s representatives(?: reports [a-z ]+)?$/.test(after)) ||
         (phrase.startsWith('allegedly open discussions regarding a potential deal for '+origin+' ') && role.test(phrase.split(origin+' ').at(-1)) && !after)){
        targets.add(buyer)
        continue
      }
      const verb=phrase.match(intent)?.[0]
      if(!verb || (verb.endsWith('step up') && !after.startsWith('interest')) || (verb.endsWith('want') && !after.startsWith('as club ')))continue
      if(/^(?:s |to |deal off|rules out|refuses|rejects|will |as a replacement)/.test(after))continue
      const descriptor=phrase.slice(verb.length).trim()
      if(descriptor && descriptor!==origin && !role.test(descriptor) &&
          !(descriptor.startsWith(origin+' ') && role.test(descriptor.slice(origin.length+1))))continue
      targets.add(buyer)
    }
  }
  if(targets.size===1)return {player_candidate:person.name,from_club:person.club,to_club:[...targets][0],
    squad_observed:person.seen,relationship_evidence:'direct_squad_match'}
}
