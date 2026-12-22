# Kepler · Private JEE practice

The workspace instance uses Python, Flask, SQLite, Waitress and a bundled browser client. It stores papers, the answer bank, personal history and a local access code under the private, git-ignored `.private/` directory. Only the server can read that directory. Do not use a static file server from the project root. Do not share the environment snapshot or publish the papers, score histories, credentials, database or browser screenshots. The repository alone contains no question bank.

## Hosting

The full application requires a Python server and private persistent storage. The `docs/` directory is a separate static GitHub Pages launcher and pace timer. It accepts a personal Cloud preview URL in the URL fragment or through the connect form. It does not collect credentials or serve exam content. Publish only `main /docs` in repository Settings → Pages. Never commit a private address or a private data directory.

An authenticated Cloud preview is restricted to the environment owner. Invitations grant access within Kepler only. For other learners, use a private HTTPS application host they can reach, with the same server code, a persistent private volume and authorization to distribute the materials. Keep this deployment off any static host. Back up the volume before migrating it. A second server with a different database will have independent accounts and progress.

## Open the prepared site

The app listens on port 3000. If it has stopped, run `.venv/bin/python app.py` from `/workspace/JEE-CBT-Portal`. The hosted preview requires adding port 3000 under Edit Environment → HTTP Previews, then applying it to this chat. The runtime has no preview restart launcher. After sleep, restart the process manually if necessary. Use the owner email and the contents of the private file `.private/owner-access.txt`. Keep this file separate from the private ZIP. The original marks are accessible only to the account assigned the single owner row. Local and cloud copies have separate attempt histories.

For the hosted instance, store the exact HTTPS preview origin (scheme and host only) in `.private/public-origin` and restart Kepler if the link changes. Kepler uses that address to verify browser requests, set secure cookies and build Google callbacks even when the proxy changes the Host header. Leave this file out of local HTTP installations.

For an independent local installation, extract Kepler.zip and see LOCAL.md. That launcher uses only the loopback interface. The encrypted archive contains original scores and questions with an empty attempt database. Once extracted, use device-level disk encryption and keep the directory private.

## Account setup

The owner signs in with the original special code. Google sign-in cannot replace it. To add a guest, select **Settings → Invite a learner**, enter their Gmail address and give them the one-time invitation privately. They select **Create account** and set their own Kepler access code. Creating a new invitation replaces the previous invitation for the address. Each expires after 24 hours. This verifies possession of the invitation, without sending Gmail verification mail. Never ask for a Google password. Guests receive isolated attempts, settings and profiles. Only the owner receives the original marks and rank data.

Settings also supports a display name, resized photo and a session-only OpenAI key. No API key enters the synchronized preferences. The key clears on refresh or logout. In Analytics, select Main or Advanced to inspect the test ranks. The subject graph compares subject percentages across the learner's own papers. Choose **Entered ranks** to view separately entered scorecard ranks.

## Google sign-in and the AI provider

1. On your own Supabase project, enable the Google provider under Authentication → Providers. Register the Supabase callback URL displayed there in the Google OAuth client and enter the Google credentials **only** in Supabase. Add the exact Kepler root URL, including its trailing slash, to Authentication → URL Configuration → Redirect URLs.
2. Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in the server environment and restart the app. Use the project HTTPS URL and publishable key. No service role key is needed. The server must be allowed to reach the Supabase project host. A successful Google exchange requires a verified invited email and PKCE. Only existing guests can sign in this way. Use a dedicated HTTPS origin.
3. For coaching or AI selection, allow outbound HTTPS to `api.openai.com`. Enter a valid OpenAI key in Kepler only when prompted. Review the payload before sending. Provider usage may incur charges. The server discards the key after that request and saves only the resulting advice. The exam images, keys, candidate identifiers and private notes are excluded. A failed request leaves local scoring and local selection available.

The personal model fits recency weights separately for each exam and subject, starting from the supplied 22 chronological results. It updates on full attempts. A smoothed estimate of practice marks then adjusts sampling within difficulty bands. Challenge estimates use structural features only. Historical subject marks cannot identify past wrong questions. New attempts supply mistake, pace and revision data. Use Analytics for your 90-minute plan and Mistake book for 1, 3, 7 and 14-day reviews. This local training does not fine-tune a remote language model.

## Rebuild with authorized source files

The import is specific to these ALLEN exports and the supplied performance report. Use Python 3.10+ with venv, Poppler's pdftotext, Node.js and npm. Work in a private directory. Stop the server before replacing the active question bank. Back up the private directory first. Never run the trial import over an active bank.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci
npm run build
curl -fsSL https://nta.ac.in/img/NTA_logo.png -o static/nta.png
curl -fsSL https://jeeadv.ac.in/images/iitd_logo.png -o static/iitd.png
.venv/bin/python import_bank.py /path/to/private-inputs
.venv/bin/python extract_views.py /path/to/private-inputs
.venv/bin/python audit.py /path/to/private-inputs /path/to/private-audit
.venv/bin/python invite.py owner@example.com --owner
.venv/bin/python app.py
```

The IIT Delhi and NTA logos remain the property of their respective institutions. They are used for identification in the private simulation, excluded from Git and served locally when downloaded. The site is independent.

Use the actual report owner's email when initializing an empty installation. On the prepared instance the owner has already been provisioned. Additional authorized accounts can be created without the owner flag. Each receives access to the practice papers and an isolated history. Google OAuth is optional for invited guests. For production hosting, use HTTPS, an encrypted persistent volume, backups, a private host with authentication, server-side rate limits and an explicit invitation policy.

## Tests and source limitations

```sh
.venv/bin/python -m pip install pytest playwright
.venv/bin/python -m pytest -q
.venv/bin/python browser_check.py
.venv/bin/python layout_check.py
```

The Playwright suite uses a local Chromium executable and an isolated database. Captures stay under ignored test-results. The unit suite exercises provider success and failure using controlled responses. Live Supabase and OpenAI calls still require provider setup. The NTA January 2020 B.Tech mock instructions and the JEE Advanced 2026 archive were checked. The live Advanced practice provider denied access. The two exam shells follow familiar NTA and IIT/TCS practice patterns. Exact layouts, official marking policies and official timings remain unverified. Read Import-audit.md and Question-index.csv for per-paper and per-item details. A blank key or dispute is ungraded. A missing explanation alone does not remove a keyed question from scoring.

Deadline enforcement is server-side. The browser retains in-progress state on the device, prefetches question images in memory, and resynchronizes when connectivity returns. Reconnect before the deadline. If a tab is offline at expiry, only previously synchronized answers count. A fresh page load, login or uncached asset needs a connection. Active time measures focused, visible tab time, not eye tracking.
