# Collection watchdog

After merging the workflows, run the Translate recent headlines workflow once and check that only translation-cache.json changes. The next collection applies cached titles before enrichment. Check remaining counts in the translation log.

From this directory use Wrangler with the intended Cloudflare account. Create a fine-grained GitHub token restricted to af-transfer-intelligence with Contents write for repository dispatch. Run `npx wrangler secret put GITHUB_TOKEN` and enter it at the prompt, then `npx wrangler deploy`. Never commit the token.

Watch Worker logs and configure failure notifications. Every ten minutes the Worker checks public data.json and requests af-collect-only when at least ten minutes old or unreadable. An invalid timestamp or age over 30 minutes raises an error after dispatch. Verify a repository_dispatch run skips discovery, article enrichment and translator installation. Compare public updated with the run time after Pages deploy. This still depends on Actions runner availability. Disable the Worker cron to roll back. GitHub schedules remain active.
