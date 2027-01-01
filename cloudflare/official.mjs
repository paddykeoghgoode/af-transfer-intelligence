// Public first-team listings. Only publisher-dated links, never inferred availability.
export const official = [
  [
    "ARS",
    "www.arsenal.com",
    "https://www.arsenal.com/sitemaps/articles/1/sitemap.xml"
  ],
  [
    "AVL",
    "www.avfc.co.uk",
    "https://www.avfc.co.uk/sitemap.xml"
  ],
  [
    "BOU",
    "www.afcb.co.uk",
    "https://news.cms.web.gc.afcbournemouthservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "BRE",
    "www.brentfordfc.com",
    "https://www.brentfordfc.com/en/news"
  ],
  [
    "BHA",
    "www.brightonandhovealbion.com",
    "https://www.brightonandhovealbion.com/all-latest-news"
  ],
  [
    "CHE",
    "www.chelseafc.com",
    "https://www.chelseafc.com/en/sitemap.xml"
  ],
  [
    "COV",
    "www.ccfc.co.uk",
    "https://news.cms.web.gc.coventrycityfcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "CRY",
    "www.cpfc.co.uk",
    "https://www.cpfc.co.uk/news/"
  ],
  [
    "EVE",
    "www.evertonfc.com",
    "https://news.cms.web.gc.evertonfcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "FUL",
    "www.fulhamfc.com",
    "https://news.cms.web.gc.fulhamfcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "HUL",
    "www.wearehullcity.co.uk",
    "https://news.cms.web.gc.hullcityfcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "IPS",
    "www.itfc.co.uk",
    "https://news.cms.web.gc.ipswichtownfcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "LEE",
    "www.leedsunited.com",
    "https://www.leedsunited.com/en/news"
  ],
  [
    "LIV",
    "www.liverpoolfc.com",
    "https://www.liverpoolfc.com/sitemap-news.xml"
  ],
  [
    "MCI",
    "www.mancity.com",
    "https://www.mancity.com/news/mens"
  ],
  [
    "MUN",
    "www.manutd.com",
    "https://www.manutd.com/en/news/listing/mens-news"
  ],
  [
    "NEW",
    "www.newcastleunited.com",
    "https://www.newcastleunited.com/sitemaps/latest-news-sitemap.xml"
  ],
  [
    "NFO",
    "www.nottinghamforest.co.uk",
    "https://news.cms.web.gc.nffcservices.co.uk/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ],
  [
    "TOT",
    "www.tottenhamhotspur.com",
    "https://www.tottenhamhotspur.com/sitemap/news_1.xml"
  ],
  [
    "SUN",
    "www.safc.com",
    "https://news.cms.web.gc.safcservices.com/v2/search?page.size=24&page.number=1&sort=publishedDateTime%3Adesc"
  ]
]
const topics = [
  ['confirmed-lineups', /starting xi|confirmed (?:team|line[ -]?up)|how we line up/i],
  ['injury-news', /injur|fitness|suspension|availability|training update/i],
  ['press-conferences', /press conference|presser|full transcript|every word|faces the media/i],
  ['team-news', /team news|squad update|selection news/i],
  ['post-match', /post[ -]?match|reaction|match report/i],
  ['pre-match', /pre[ -]?match|preview|ahead of/i]
]
export function headlines([club,host,url],raw,now) {
  const links=new Map()
  function push(link,title,date){
    if (!link || typeof title!=='string' || typeof date!=='string' || !/^\d{4}-\d\d-\d\d/.test(date))return
    const ms=Date.parse(date)
    if (!Number.isFinite(ms)||ms>now||ms<now-2*86400000)return
    let u
    try { u=new URL(link,'https://'+host) } catch { return }
    if(u.origin!=='https://'+host || u.username || u.password ||
       !/^\/(en\/)?(news|media-article)\/[\w.%/-]+$/.test(u.pathname) || u.pathname.includes('..'))return
    title=title.replace(/<[^>]*>/g,' ').replace(/&amp;/g,'&').replace(/\s+/g,' ').trim()
    if(!title || title.length>250 || /\b(women\w*|ladies|academy|wsl|u-?\d+|under[- ]?\d+|youth|tickets?|hospitality|pl2|girls|legends|foundation|podcast|retro|transfer\w*)\b/i.test(title+' '+u.pathname))return
    const tags=topics.filter(([,re])=>re.test(title)).map(([k])=>k)
    if(!tags.length)return
    const href=u.origin+u.pathname
    links.set(href,{club,url:href,title,topics:tags,at:Math.floor(ms/1000),day_only:date.length===10})
  }
  if(url.includes('news.cms.web.gc.')){
    for(const {attributes:a} of JSON.parse(raw).data.slice(0,24)){
      if(a?.postStatus!=='Published'||a.showInFeed===false||a.showInFeed===0)continue
      const tags=a.tagsData?.squadTags||[]
      if(tags.length&&!tags.some(t=>/^(men['’]?s?( first)?( team)?|first team)$/i.test(t.name)))continue
      push(a.postSlug,a.postTitle,a.publishedDateTime)
    }
  }else{
    for(const [block] of raw.matchAll(/<url\b[^>]*>[\s\S]*?<\/url>/gi)){
      const get=k=>block.match(new RegExp('<'+k+'>([^]*?)</'+k+'>','i'))?.[1]?.replace(/<!\[CDATA\[|\]\]>/g,'').trim()
      push(get('loc'),get('news:title'),get('news:publication_date'))
    }
    const text=raw.replace(/&quot;/g,'"').replace(/\\"/g,'"').replace(/\\u002B/g,'+')
    for(const card of text.split(/"@type"\s*:\s*"NewsArticle"/).slice(1,41)){
      const get=k=>card.slice(0,1800).match(new RegExp('"'+k+'"\\s*:\\s*"([^"]+)"'))?.[1]
      push(get('url')||get('@id'),get('headline'),get('datePublished'))
    }
    if(club==='MUN')for(const card of text.split('"slug":"').slice(1,41)){
      const m=card.match(/^([\w-]+)","articleTitle":"([^"]+)"/)
      if(m)push('/en/news/'+m[1],m[2],card.slice(0,2000).match(/"publishDate":"([^"]+)"/)?.[1])
    }
    if(club==='BHA')for(const m of text.matchAll(/name[=:]"([^"]+)",(?:\w+\.)?slug[=:]"([\w-]+)",(?:\w+\.)?mediaType[=:]"Article".{0,1800}?publishDateTime[=:]"([^"]+)"/g))
      push('/media-article/'+m[2],m[1],m[3])
    for(const [block] of raw.matchAll(/<article\b[^>]*>[\s\S]*?<\/article>/gi)){
      const a=block.match(/<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/i)
      if(a)push(a[1],a[2],block.match(/<time\b[^>]*datetime=["']([^"']+)/i)?.[1])
    }
  }
  return [...links.values()].sort((a,b)=>b.at-a.at).slice(0,8)
}
