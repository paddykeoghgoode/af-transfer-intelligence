# Cloudflare transfer pilot

The linked Worker is af-transfer-intelligence. The repository root wrangler.jsonc is the deployment configuration. Cloudflare builds main with npx wrangler deploy. PR previews have collection switched off and no D1 binding. The production cron runs every minute on the linked Worker. The existing static dashboard still loads GitHub's data.json. The private pilot endpoint uses /pilot/data.json. The Worker never writes to GitHub or WordPress.

## Existing account setup

1. Open Workers & Pages → af-transfer-intelligence → Settings. Check the DB binding points to af-transfer-intelligence and the trigger is * * * * * after deployment. The D1 schema has been applied. Do not create another database or Worker.
2. For private HTTP exports add EXPORT_TOKEN as a **Secret** under Runtime variables and secrets. Generate a new random password of at least 32 characters in a password manager and keep it there. Never use your Cloudflare password, API key or sign-in URL. The endpoint stays closed without this secret. Collection works independently.
3. For local comparison install Node 24, Git and Python 3.12. In PowerShell run the following.

```powershell
git clone https://github.com/paddykeoghgoode/af-transfer-intelligence.git
cd af-transfer-intelligence
node --test cloudflare/test.mjs
cd cloudflare
```

For a separate local sandbox only, cloudflare/wrangler.toml defaults to disabled and uses a placeholder database ID. Use local Wrangler emulation with --local for D1. Never point a test database at the live binding.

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
  Invoke-WebRequest "$worker/pilot/data.json" -Headers @{Authorization="Bearer $token"} -OutFile pilot.tmp -MaximumRedirection 0
  python -c "import sys; from export import export, ROOT; import json; export(json.load(open('pilot.tmp',encoding='utf-8')), ROOT/'out')"
} finally {
  Remove-Variable token,secret
  Remove-Item pilot.tmp -ErrorAction SilentlyContinue
}
```

Inspect out/data.json and out/clubs/manchester-united.json. Empty or stale inputs fail before export. A 401 means the secret is missing or incorrect. A 3xx publisher error means the fixed URL needs reviewing. Large or malformed feeds are skipped. The pilot recognises common RSS and Atom fields, uses multilingual keyword rules and covers the 20 Premier League desks plus selected European clubs. Existing Python logic builds the club files. Full enrichment, player history and article extraction remain on GitHub.

## Limits and rollback

- One D1 clock update admits one scheduled run per minute. At most three feeds per run, five-minute priority, fifteen-minute general, eighteen-minute additional Premier League and forty-five-minute European intervals, oldest due first. Failed feeds back off up to six hours. Each request has eight seconds and 512 KiB. Up to 40 entries are considered per feed and up to eight changed club rows saved across the batch. A busy feed may lose older entries before catch-up.
- At most 11,520 article inserts or updates and 11,520 expired article deletions per day, plus clock and checkpoint writes. Index writes count separately. D1 usage is shared across the account. Exports read up to 300 recent rows, so use them sparingly. The clock limits scheduled work only. This is not an account spending cap.
- Watch Workers metrics for CPU errors and D1 usage for at least 24 hours. Free cron CPU is 10 ms. Local tests use Node and SQLite, so only live metrics establish fit. Check each publisher succeeds, compare URLs, dates, duplicates and multi-club stories with GitHub. Keep production unchanged during validation.
- To pause, set ENABLED to the string "false" in the root wrangler.jsonc and redeploy. Remove the trigger as well by setting crons = [] if desired. Keep D1 for diagnosis. No WordPress rollback is needed.

[Workers limits](https://developers.cloudflare.com/workers/platform/limits/) · [D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/) · [Cron triggers](https://developers.cloudflare.com/workers/configuration/cron-triggers/)

## AttackingFootball.com integration

GitHub hosts the source. Cloudflare Builds deploys the main branch. The scheduled Worker reads RSS directly from publishers, writes D1 and serves an authenticated rolling snapshot at https://af-transfer-intelligence.attackingfootball.workers.dev/pilot/data.json. The public /data.json is a different file packaged from GitHub during builds. The pilot has 45 configured sources including 20 added European feeds, not the complete GitHub catalogue.

Keep the production club feeds in place. For a shadow comparison, run the private fetch described above on a trusted server. In WordPress use a background job with wp_remote_get, a fixed HTTPS endpoint, zero redirects and Authorization set to Bearer followed by the secret from a server environment variable. Never embed the token in the theme, JavaScript, query string or a public settings page. Check for HTTP 200, pilot=true, updated within 15 minutes, nonempty items and recent successful source timestamps. Compare canonical URLs by club and date with GitHub in a separate cache. Never overwrite live snapshots on failure.

The first 300-row page is a sample. Run `python3 cloudflare/export.py --fetch` on a trusted host with AFCH_CLOUDFLARE_EXPORT_TOKEN in its environment to follow private cursors across the retained window. Before public use, run the normal Python enrichment and club snapshot builder and compare player IDs, classifications and coverage. Switch the plugin only to validated club JSON with a last-good GitHub fallback. No automatic cutover is configured.
