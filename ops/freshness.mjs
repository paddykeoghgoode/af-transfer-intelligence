// Scheduled handler only. Never expose a public dispatch endpoint.
export default {
  async scheduled(event, env) {
    const snapshot = await fetch("https://paddykeoghgoode.github.io/af-transfer-intelligence/data.json", {
      headers: { "Cache-Control": "no-cache" }
    }).then(async response => {
      if (!response.ok) throw Error("snapshot HTTP " + response.status);
      return Date.parse((await response.json()).updated);
    }).catch(error => { console.error(error.message); return NaN; });
    const age = (event.scheduledTime - snapshot) / 60000;
    console.log("Published snapshot age in minutes", age);
    if (age >= 0 && age < 10) return;
    const response = await fetch("https://api.github.com/repos/paddykeoghgoode/af-transfer-intelligence/dispatches", {
      method: "POST",
      headers: {
        Authorization: "Bearer " + env.GITHUB_TOKEN,
        "User-Agent": "AF-Freshness",
        "Content-Type": "application/json",
        Accept: "application/vnd.github+json"
      },
      body: JSON.stringify({ event_type: "af-collect-only" })
    });
    if (!response.ok) throw Error("GitHub dispatch HTTP " + response.status);
    if (!Number.isFinite(age) || age < 0 || age > 30)
      throw Error("Refresh requested but published snapshot is stale or invalid");
  }
};
