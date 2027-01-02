# Collection watchdog

After merging the workflows, run the Translate recent headlines workflow once and check that only translation-cache.json changes. The next collection applies cached titles before enrichment. Check remaining counts in the translation log.

From this directory use Wrangler with the intended Cloudflare account. Create a fine-grained GitHub token restricted to af-transfer-intelligence with Contents write for repository dispatch. Run `npx wrangler secret put GITHUB_TOKEN` and enter it at the prompt, then `npx wrangler deploy`. Never commit the token.

Watch Worker logs and configure failure notifications. Every five minutes the watchdog checks public clubs/edition.json (falling back to data.json) and requests af-collect-only when at least five minutes old or unreadable. An invalid timestamp or age of 30 minutes or more raises an error after dispatch. Verify a repository_dispatch run skips discovery, article enrichment and translator installation. Compare public updated with the run time after Pages deploy. This still depends on Actions runner availability. Disable the Worker cron to roll back. GitHub schedules remain active.
