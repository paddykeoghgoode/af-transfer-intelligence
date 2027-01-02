const test = require('node:test')
const assert = require('node:assert/strict')
for (const age of [0,4.99,5,29,30,NaN]) {
  test('watchdog at age ' + age, async t => {
    const worker = (await import('../ops/freshness.mjs')).default
    let requests = 0
    const scheduledTime = Date.UTC(2027,0,1)
    t.mock.method(global,'fetch',async (url,options) => {
      if (options.method === 'POST') {
        assert.deepEqual(JSON.parse(options.body),{event_type:'af-collect-only'})
        requests++
        return new Response(null,{status:204})
      }
      if (age===0 && url.endsWith('edition.json')) return new Response(null,{status:404})
      return Response.json({updated:new Date(scheduledTime-age*60000)})
    })
    const run = worker.scheduled({scheduledTime},{GITHUB_TOKEN:'test'})
    if (age<30) await run
    else await assert.rejects(run,/stale or invalid/)
    assert.equal(requests,age<5?0:1)
  })
}
