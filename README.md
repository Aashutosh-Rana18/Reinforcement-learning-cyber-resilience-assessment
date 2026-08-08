# CyberResilience

The local application stores private assessment notes and shows service health. A label is plain text. Saving one never contacts a target. The repository also contains an older reinforcement learning experiment. The web service has no execution worker, trained model or verified training results.

![Dashboard from a local session](docs/dashboard.png)

[Account access](docs/login.png) · [Mobile records view](docs/records.png) · [Streamlit monitor](docs/health.png)

## Run locally

Use Python 3.14, Node.js 24 or 26, npm and Git. The commands below use PowerShell on Windows. On macOS or Linux use `python3.14` to create the environment and replace `.venv\Scripts\python.exe` with `.venv/bin/python`. The first install requires internet access.

```powershell
git clone https://github.com/Aashutosh-Rana18/Reinforcement-learning-cyber-resilience-assessment.git
cd Reinforcement-learning-cyber-resilience-assessment
python -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements-web.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv\Scripts\python.exe backend_api.py
```

Open [the local app](http://127.0.0.1:5000/). If you see service metadata, check that `frontend/dist/index.html` exists. Rebuild after changing the frontend. For live React development, run `npm --prefix frontend run dev` with the API on port 5000.

1. Enter your email and a 12–256 character password. Choose **Register**.
2. Save the one-time setup key in an authenticator app using a time-based six-digit code and a 30-second interval. Keep the setup key private. No email is sent. There is no key recovery flow.
3. Choose **Login**, enter the current code and select **Verify OTP**. Wait for a new code if you just used one. A challenge lasts five minutes and permits five attempts.
4. Open **Records**, enter a label and choose **Save record**. Reload to check persistence. **Archive** retains the row. **Logout** revokes the current token when the API is reachable.

For the optional read-only monitor, run in a second terminal from the repository root.

```powershell
.venv\Scripts\python.exe -m streamlit run dashboard.py --server.address 127.0.0.1 --server.headless true
```

Open [the monitor](http://127.0.0.1:8501/) and select **Refresh**. Stop each process with Ctrl+C.

## Architecture

```mermaid
flowchart LR
    Browser[React browser UI] -->|same origin| API[Flask API]
    Monitor[Streamlit] -->|GET /health| API
    API -->|accounts, sessions, notes| DB[(Local SQLite)]
    Auth[Authenticator app] -->|user enters code| Browser
    API -->|status and pong only| Socket[Socket.IO client]
```

- `backend_api.py` contains HTTP handlers, JWT session checks, TOTP verification and Socket.IO status events.
- `records_store.py` initializes the schema on first storage access and manages connections. Only the owner can list, read or archive a record.
- `frontend/src/` contains the React login, dashboard and record views. Vite writes assets to `frontend/dist/`.
- `dashboard.py` reads health from the configured API with a three-second timeout.
- `tests/`, [TESTING.md](TESTING.md) and `.github/workflows/local.yml` cover the local application and offline tests.
- `rl_agents/`, `environment/`, `training/`, `real_tools/`, `state_representation/`, `use_tool.py` and `engine_bridge.py` belong to the legacy experiment. Keep them separate from the web app.

## Configuration

No .env is required. Optionally copy `.env.example` to `.env` in the repository root. Existing process variables take precedence.

Variable | Default | Purpose
---|---|---
JWT_SECRET | Random per startup | A persistent private signing key of at least 32 characters keeps valid sessions across restarts. Leave blank for local development.
DATABASE | instance/records.sqlite3 | Writable SQLite file. Keep its directory private and outside the frontend build.
API_PORT | 5000 | Loopback Flask port. A nonempty PORT overrides it.
API_BASE_URL | http://127.0.0.1:5000 | Streamlit health service. Set this to the matching local URL when changing ports.

SQLite holds the password hashes, authenticator seeds, challenges, active sessions and notes. The database is unencrypted. Protect local files and backups. Earlier in-memory accounts cannot be migrated. Register again after upgrading. The old sample signing keys must be retired if ever used.

## HTTP reference

Send JSON request bodies. Protected endpoints require `Authorization: Bearer <token>`. JWTs expire after one hour. The UI uses tab session storage. The service allows 60 requests per minute per address per endpoint and limits JSON bodies to 16 KiB.

Method and path | Access | Input and result
---|---|---
GET / | Public | HTML for browsers with a built UI, JSON service info for API clients
GET /login and /attacks | Public shell | React routes, data requests require authentication
GET /health | Public | Checks storage, returns status, mode, version and UTC time or 503
POST /api/auth/register | Public | email, password → user_id and one-time totp_secret, 409 on duplicate
POST /api/auth/login | Public | email, password → challenge
POST /api/auth/verify-otp | Public | challenge, otp as a six-digit string → token
POST /api/auth/logout | Protected | Revoke the current session
POST /api/attacks | Protected | target_url is a historical field name for a text label of up to 512 characters → attack_id
GET /api/attacks | Protected | limit from 1 to 100, default 50, newest first
GET /api/attacks/{id} | Protected | Owned record or 404
DELETE /api/attacks/{id} | Protected | Idempotent archive, internal status stopped
GET /api/attacks/{id}/metrics and /vulnerabilities | Protected | Owned record only. Measurement fields return null when unavailable
GET /api/analytics/payload-effectiveness | Protected | Unavailable, effectiveness is null
POST /api/real/assess | Protected | 501, no work scheduled

Socket.IO sends a public status event on connect and replies to ping with pong. No record details are broadcast. The local server has no application-specific CLI flags.

## Verification

Build the UI first. Run these commands from the repository root. On Windows with Microsoft Edge installed, use `$env:BROWSER_CHANNEL="msedge"` in place of the Chromium installation command.

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pip check
.venv\Scripts\python.exe -m playwright install chromium
.venv\Scripts\python.exe -m pytest -q
npm --prefix frontend audit
.venv\Scripts\python.exe -m pip_audit
```

The development dependencies include PyTorch for the original unit tests. CI uses a CPU wheel. `pip-audit` separately reports [a moderate Pillow advisory](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) in the Streamlit and plotting dependency tree. No patched release was listed on 25 December 2026. This app has no image upload or ImageMath processing path.

## Limits

This is a local development service. No roles, hosted persistence guarantee, password recovery, live training dashboard or assessment worker are provided. The legacy Docker training image, Compose file and Render deployment have no end-to-end validation here. The original requirements.txt and setup.py describe the older stack. Use the web and development manifests above for the supported local path.

The original source includes a DQN, replay buffer and environment linked to external programs. Its declared dimensions are 32 inputs and 12 actions. There is no published baseline score or model checkpoint to reproduce. The offline checks exercise tensor math and serialization only. They establish no live assessment or policy performance claims.
