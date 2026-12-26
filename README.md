# Lakshya · Private JEE practice

The workspace instance uses Python, Flask, SQLite, Waitress and a bundled browser client. It stores papers, the answer bank, personal history and a local access code under the private, git-ignored `.private/` directory. Only the server can read that directory. Do not use a static file server from the project root. Do not share the environment snapshot or publish the papers, score histories, credentials, database or browser screenshots. The repository alone contains no question bank.

## Hosting

The [public Lakshya demo](https://aeris722.github.io/JEE-CBT-Portal/) contains a practice timer and a fictional learner’s charts. Its content security policy disables API connections. Only the five reviewed files from `docs/` belong on the `gh-pages` branch. The public page never requests credentials, real scores or papers. The full application requires a private Python server and persistent storage.

An authenticated Cloud preview is restricted to the environment owner. Invitations grant access within Lakshya only. For other learners, use a private HTTPS application host they can reach, with the same server code, a persistent private volume and authorization to distribute the materials. Keep this deployment off any static host. Back up the volume before migrating it. A second server with a different database will have independent accounts and progress.

## Separate, invitation-only learner site

The learner site has its own database and administrator. Anonymous visitors see a login form. Only invited learners can register. Never use the personal owner code, database, private ZIP or performance report for this deployment. Only transfer materials you are authorized to share.

1. In the prepared private workspace, run `.venv/bin/python publish_bank.py` once to prepare a unique activation key. Keep `.private/transfer-key.txt` private.
2. Choose a host below. In its private service variables, supply `LAKSHYA_TRANSFER_KEY` from the file, `LAKSHYA_ADMIN_EMAIL` for the administrator and a **new**, separate 16–128 character `LAKSHYA_ADMIN_CODE`. Never put these values in the public repository or a chat.
3. Wait for the new HTTPS origin to show “Waiting for the administrator to finish setup.” From the prepared workspace run `.venv/bin/python publish_bank.py --send https://YOUR-SERVICE.up.railway.app` using the approved origin. The script verifies the activation key before sending question images, worked solutions, test metadata including answer keys and exam logos over HTTPS. The default transfer creates empty history. To preload the original owner's results for their account, append `--with-owner-history`. This option checks that the new administrator matches the original owner before uploading anything. Invited learners start with empty histories. Setup routes close after import. Remove the three setup secrets from the hosting environment after verifying sign-in and persistence. Protect and back up the disk.
4. Sign in to the learner site with the new administrator code. Open **Settings → Invite a learner**, enter their Gmail address, and privately send the single-use link. They can choose a private code or generate one. Links expire in 24 hours. In **Learner access**, cancel pending invitations or pause a learner to revoke all of their sessions. Restoring access preserves work and requires a fresh login.

### Railway Free

1. In [New Project](https://railway.com/new), choose **Deploy from GitHub repo**, select this repository and use the `main` branch. Use one service with the included Dockerfile. Disable automatic deployments if you want to review changes before deploying.
2. Right-click the project canvas, add a **Volume** to the service and set the mount path to `/data`. In **Settings → Networking**, select **Generate Domain**. If prompted for a target port, choose 3000 and set the service variable `PORT=3000`.
3. Open **Variables → RAW Editor**. Add `RAILWAY_RUN_UID=0` and the three private setup variables from step 2 above. Deploy the changes. If the page says “Setup is pending,” follow the instructions on that page and deploy the changed settings. During setup, the service prepares a private folder on the volume and drops privileges to UID 1000 before serving traffic. It stores accounts and papers in `/data/lakshya/learners`. Keep the volume attached across deployments.
4. Complete steps 3 and 4 above. Save your admin code privately before removing the temporary setup variables. Keep `RAILWAY_RUN_UID` and any configured `PORT`.

Check [Railway's current Free plan and trial terms](https://docs.railway.com/pricing/free-plan). When the trial ends, choose Free and redeploy if prompted. Free services sleep when idle and pause if monthly credits run out. Watch volume usage as attempts accumulate. Limited trials can restrict outbound Gemini calls. Local practice and scoring still work.

### Other hosts

[Deploy to Render](https://render.com/deploy?repo=https://github.com/aeris722/JEE-CBT-Portal) requests a **paid** web service and a 1 GB persistent disk in Singapore. Check pricing before approving.

On another Docker host, provide the same setup variables, `LAKSHYA_ORIGIN` set to the exact HTTPS origin, and `LAKSHYA_DATA_DIR` set to a new subdirectory of a persistent volume writable by UID 1000. Use the supplied Dockerfile, a single instance, HTTPS termination, and a proxy that accepts 4 MiB uploads. The readiness endpoint is `/healthz`. The setup process never overwrites a populated workspace.

The full deployment can be tested locally without sending data off the computer. Build with `docker build -t lakshya-private:learners .` and run `.venv/bin/python check_sharing.py` in the prepared workspace. Add `--railway` to simulate the Railway environment with a 500 MB memory limit.

## Private production deployment

The included `Dockerfile` builds the client and the Waitress service. The build context allowlist excludes all user records, exam files, database files, secrets and screenshots. The image runs as UID 1000. The Compose service uses a read-only root filesystem, a local health check and a private data mount. Never publish that mount.

1. On the private host, prepare the data and identification logos using the authorized import steps below or restore a private backup while the service is stopped. Use a single writer for the SQLite volume. Set the exact HTTPS origin in the data directory’s `public-origin` file. The UID 1000 service account needs read and write access to the private directory and read access to the two logos.
2. Run `docker compose config -q` and `docker compose up -d --build`. The default data directory is `./.private`. Override it with `LAKSHYA_DATA` if needed. The service binds to loopback port 3100, configurable with `LAKSHYA_PORT`. Check it with `curl -fsS http://127.0.0.1:3100/api/config`.
3. Place the service behind an authenticated HTTPS reverse proxy with a stable hostname. Preserve the request origin and cookies. Keep the SQLite volume encrypted, restrict backups and monitor the health check. The restart policy applies on a running Docker host and cannot keep a sleeping Cloud preview awake.

## Open the prepared site

The app listens on port 3000. If it has stopped, run `.venv/bin/python app.py` from `/workspace/JEE-CBT-Portal`. The hosted preview requires adding port 3000 under Edit Environment → HTTP Previews, then applying it to this chat. The runtime has no preview restart launcher. After sleep, restart the process manually if necessary. Use the owner email and the contents of the private file `.private/owner-access.txt`. Keep this file separate from the private ZIP. The original marks are accessible only to the account assigned the single owner row. Local and cloud copies have separate attempt histories.

For the hosted instance, store the exact HTTPS preview origin (scheme and host only) in `.private/public-origin` and restart Lakshya if the link changes. Lakshya uses that address to verify browser requests, set secure cookies and build Google callbacks even when the proxy changes the Host header. Leave this file out of local HTTP installations.

For an independent local installation, extract Lakshya.zip and see LOCAL.md. That launcher uses only the loopback interface. The encrypted archive contains original scores and questions with an empty attempt database. Once extracted, use device-level disk encryption and keep the directory private.

## Account setup

The owner signs in with the original special code. Google sign-in cannot replace it. To add a guest, select **Settings → Invite a learner**, enter their Gmail address and give them the one-time invitation privately. They select **Create account** and set their own Lakshya access code. Creating a new invitation replaces the previous invitation for the address. Each expires after 24 hours. This verifies possession of the invitation, without sending Gmail verification mail. Never ask for a Google password. Guests receive isolated attempts, settings and profiles. Only the owner receives the original marks and rank data.

In **Settings → Google Gemini**, save a key to your account, replace it or remove it. Keys are encrypted in SQLite using a separate Fernet key on the persistent volume. Protect the entire volume, including `gemini.fernet`, when backing up or restoring the site. The server decrypts a key to make Gemini requests. A saved key remains available across page refreshes and sign-ins. In Analytics, select Main or Advanced to inspect the test ranks. The subject graph compares subject percentages across the learner's own papers. Choose **Entered ranks** to view separately entered scorecard ranks.

## Google sign-in and the AI provider

1. On your own Supabase project, enable the Google provider under Authentication → Providers. Register the Supabase callback URL displayed there in the Google OAuth client and enter the Google credentials **only** in Supabase. Add the exact Lakshya root URL, including its trailing slash, to Authentication → URL Configuration → Redirect URLs.
2. Set `SUPABASE_URL` and `SUPABASE_PUBLISHABLE_KEY` in the server environment and restart the app. Use the project HTTPS URL and publishable key. No service role key is needed. The server must be allowed to reach the Supabase project host. A successful Google exchange requires a verified invited email and PKCE. Only existing guests can sign in this way. Use a dedicated HTTPS origin.
3. For coaching or AI selection, allow outbound HTTPS to `generativelanguage.googleapis.com`. Create a dedicated Gemini key in [Google AI Studio](https://aistudio.google.com/apikey). Enter it only in the private Settings panel or the per-request dialog. The backend calls Gemini 3.1 Flash-Lite using the API key header and does not follow redirects. Review the payload before sending. Provider usage may incur charges. Uncheck **Save this key to my account** for a single request. The analysis shows evidence calculated by Lakshya alongside Gemini’s interpretation, one adjustment to try and a way to measure the result. Earlier plain-text feedback stays readable until you refresh the analysis. The exam images, keys, candidate identifiers and private notes are excluded. A failed request leaves local scoring and local selection available.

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
.venv/bin/python layout_check.py --width 1280 --height 720
.venv/bin/python layout_check.py --width 390 --height 844
```

The Playwright suite uses a local Chromium executable and an isolated database. Captures stay under ignored test-results. The unit suite exercises provider success and failure using controlled responses. Live Supabase and Gemini calls still require provider setup. The NTA January 2020 B.Tech mock instructions and the JEE Advanced 2026 archive were checked. The live Advanced practice provider denied access. The two exam shells follow familiar NTA and IIT/TCS practice patterns. Exact layouts, official marking policies and official timings remain unverified. Read Import-audit.md and Question-index.csv for per-paper and per-item details. A blank key or dispute is ungraded. A missing explanation alone does not remove a keyed question from scoring.

Deadline enforcement is server-side. The browser retains in-progress state on the device, prefetches question images in memory, and resynchronizes when connectivity returns. Reconnect before the deadline. If a tab is offline at expiry, only previously synchronized answers count. A fresh page load, login or uncached asset needs a connection. Active time measures focused, visible tab time, not eye tracking.
