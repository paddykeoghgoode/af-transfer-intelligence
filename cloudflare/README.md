# Cloudflare transfer pilot

The existing GitHub collector and WordPress feeds remain live. This separately deployed Worker uses a dedicated D1 database and a private workers.dev endpoint. It never writes to GitHub or WordPress. Merging this directory does not deploy it.

## Set up from Windows PowerShell

1. Open https://dash.cloudflare.com/ directly. Select the account for Attacking Football. Check Workers & Pages is on Free and check available D1 capacity. Stop if a paid upgrade is requested, or if a Worker or database with these names already exists. No domain, route, DNS, firewall, R2 or queue setup is needed.
2. Install Node 24, Git and Python 3.12 if needed. Clone the repo or use an up-to-date checkout. Run these commands in PowerShell. Wrangler opens a browser for Cloudflare authorisation. Confirm the account shown by whoami before creating anything.

```powershell
git clone https://github.com/paddykeoghgoode/af-transfer-intelligence.git
cd af-transfer-intelligence
node --test cloudflare/test.mjs
cd cloudflare
npx wrangler@4 login
npx wrangler@4 whoami
npx wrangler@4 d1 create af-transfer-intelligence --config wrangler.toml
```

3. Decline any offer to automatically edit the config. Copy the returned database UUID into a local config. Replace only REPLACE_WITH_PILOT_DATABASE_ID. Leave ENABLED false.

```powershell
Copy-Item wrangler.toml wrangler.local.toml
notepad wrangler.local.toml
npx wrangler@4 d1 execute af-transfer-intelligence --config wrangler.local.toml --remote --file schema.sql
npx wrangler@4 deploy --config wrangler.local.toml
npx wrangler@4 secret put EXPORT_TOKEN --config wrangler.local.toml
```

4. At the secret prompt paste a new random password from a password manager (at least 32 characters). Save it privately. Never use your Cloudflare password, API key or login URL. Note the deployed workers.dev URL. If prompted to register a workers.dev subdomain, use a free available name for the account.
5. In Workers & Pages open af-transfer-collector. Check binding DB points to af-transfer-intelligence, the secret is present and the cron is `* * * * *`. Edit wrangler.local.toml to set `ENABLED = "true"` and run the deploy command again. The cron can take several minutes to propagate.

## Verify the first collection

After ten minutes use the D1 console for af-transfer-intelligence.

```sql
SELECT url,datetime(checked/1000,'unixepoch') AS checked_utc,
       datetime(ok/1000,'unixepoch') AS success_utc,failures,error
FROM pilot_sources ORDER BY checked DESC;
SELECT COUNT(*) AS reports,datetime(MAX(published)/1000,'unixepoch') AS newest FROM pilot_items;
```

To generate comparable local snapshots, run the following in the cloudflare directory. Enter the deployed https URL without a trailing slash. The token prompt is masked.

```powershell
$worker = Read-Host "Worker base URL"
$secret = Read-Host "Export token" -AsSecureString
$token = [System.Net.NetworkCredential]::new("", $secret).Password
try {
  Invoke-WebRequest "$worker/data.json" -Headers @{Authorization="Bearer $token"} -OutFile pilot.tmp -MaximumRedirection 0
  python -c "import sys; from export import export, ROOT; import json; export(json.load(open('pilot.tmp',encoding='utf-8')), ROOT/'out')"
} finally {
  Remove-Variable token,secret
  Remove-Item pilot.tmp -ErrorAction SilentlyContinue
}
```

Inspect out/data.json and out/clubs/manchester-united.json. Empty or stale inputs fail before export. A 401 means the secret is missing or incorrect. A 3xx publisher error means the fixed URL needs reviewing. Large or malformed feeds are skipped. The pilot recognises common RSS and Atom fields, uses simple English headline rules and only matches the six priority clubs by name. Existing Python logic builds the club files. Full enrichment, player history and article extraction remain on GitHub.

## Limits and rollback

- One D1 clock update admits one scheduled run per minute. At most two feeds per run, five-minute priority and fifteen-minute general intervals, oldest due first. Failed feeds back off up to six hours. Each request has eight seconds and 512 KiB. Up to 40 entries are considered per feed and four changed club rows saved per poll. A busy feed may lose older entries before catch-up.
- At most 11,520 article inserts or updates and 11,520 expired article deletions per day, plus clock and checkpoint writes. Index writes count separately. D1 usage is shared across the account. Exports read up to 300 recent rows, so use them sparingly. The clock limits scheduled work only. This is not an account spending cap.
- Watch Workers metrics for CPU errors and D1 usage for at least 24 hours. Free cron CPU is 10 ms. Local tests use Node and SQLite, so only live metrics establish fit. Check each publisher succeeds, compare URLs, dates, duplicates and multi-club stories with GitHub. Keep production unchanged during validation.
- To pause, set ENABLED back to false in wrangler.local.toml and redeploy. Remove the trigger as well by setting crons = [] if desired. Keep D1 for diagnosis. No WordPress rollback is needed.

[Workers limits](https://developers.cloudflare.com/workers/platform/limits/) · [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/) · [Cron triggers](https://developers.cloudflare.com/workers/configuration/cron-triggers/)
