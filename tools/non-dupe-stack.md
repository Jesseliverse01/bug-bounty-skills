# Non-dupe hunter stack (2026-12-25)
Rumus: permukaan tersembunyi + workflow spesifik + 2 akun/role + state transaksi aneh + chaining = C/H non-dupe.
Installed: jsluice, sourcemapper, waybackurls (~/go/bin); trufflehog 3.90.6, gitleaks 8.28.0 (/usr/local/bin); slither 0.11.6, clairvoyance, linkfinder (venv-tools); foundry (forge/anvil/cast) di ~/.foundry/bin; subfinder/httpx/gau/arjun/ffuf/amass.
Hidden-surface signals: /api/v1 alive while UI uses v2; admin/merchant/affiliate/support/internal; staging tied to prod data; mobile API; export/import/webhook/callback/debug endpoints.
Non-generic workflows to test: refund, payout, invite, approval, export, webhook, role-change.
SKIP-dupe: echidna/medusa (foundry covers), Burp-ext Autorize/authMatrix/turbo-intruder/smuggler, aderyn (slither covers), gitrob (trufflehog+gitleaks).
