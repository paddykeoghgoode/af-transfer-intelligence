// Scheduled only. The D1 collector runs independently of GitHub Pages.
const site = 'https://paddykeoghgoode.github.io/af-transfer-intelligence/'
async function timestamp(path) {
  const response = await fetch(site + path, {
    headers: {'Cache-Control': 'no-cache'}, signal: AbortSignal.timeout(12000)
  })
  if (!response.ok) throw Error('snapshot HTTP ' + response.status)
  const updated = Date.parse((await response.json()).updated)
  if (!Number.isFinite(updated)) throw Error('invalid snapshot date')
  return updated
}

export default {
  async scheduled(event, env) {
    const snapshot = await timestamp('clubs/edition.json')
      .catch(() => timestamp('data.json'))
      .catch(error => { console.error(error.message); return NaN })
    const age = (event.scheduledTime - snapshot) / 60000
    console.log('Published snapshot age in minutes', age)
    if (age >= 0 && age < 5) return
    if (!env.GITHUB_TOKEN) throw Error('Missing watchdog secret')
    const response = await fetch('https://api.github.com/repos/paddykeoghgoode/af-transfer-intelligence/dispatches', {
      method: 'POST',
      headers: {
        Authorization: 'Bearer ' + env.GITHUB_TOKEN,
        'User-Agent': 'AF-Freshness',
        'Content-Type': 'application/json',
        Accept: 'application/vnd.github+json'
      },
      body: JSON.stringify({event_type: 'af-collect-only'}),
      signal: AbortSignal.timeout(12000)
    })
    if (!response.ok) throw Error('GitHub dispatch HTTP ' + response.status)
    console.log('Requested af-collect-only', event.scheduledTime)
    if (!Number.isFinite(age) || age < 0 || age >= 30)
      throw Error('Refresh requested but published snapshot is stale or invalid')
  }
}
