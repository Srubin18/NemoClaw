# Deploying ORBIT — AI Automation Scan

Get the scan live on a real URL (e.g. `scan.example.co.za`) this week, cheaply.
Everything runs from the `Dockerfile` in this repo — the same image works on
all three paths below.

The container listens on **port 8000** and serves:

- `/` — the audit wizard
- `/api/scan` — scoring + PDF generation
- `/report/<id>.pdf` — report download

Pick **one** path:

| Path | Cost (approx.) | Effort | Custom domain | Best for |
|------|----------------|--------|---------------|----------|
| A. Render.com | Free tier or ~$7/m Starter | Lowest | Yes (free TLS) | Fastest to live |
| B. Railway | ~$5/m usage-based | Low | Yes (free TLS) | Simple, nice logs |
| C. Bare VPS (Hetzner/Afrihost) | ~€4–6/m (R80–R120) | Medium | Yes (Caddy auto-TLS) | Cheapest long-term, full control |

---

## Path A — Render.com (Dockerfile deploy)

Render builds your Dockerfile and gives you HTTPS out of the box.

1. Push this repo to GitHub (private is fine).
2. Sign up at render.com → **New** → **Web Service** → connect the repo.
3. Settings:
   - **Language/Runtime:** Docker (Render auto-detects the `Dockerfile`)
   - **Region:** Frankfurt (closest to South Africa)
   - **Instance type:** Free to test; **Starter (~$7/m)** for real traffic
4. Click **Create Web Service**. First build takes a few minutes (apt + pip).
5. You get a URL like `https://orbit-scan.onrender.com` — test the full flow
   including the PDF download.
6. Custom domain: service → **Settings → Custom Domains** → add
   `scan.example.co.za`. Render shows you a CNAME target. At your DNS host
   (e.g. Afrihost/Cloudflare/xneelo), add:

   ```text
   CNAME  scan  →  orbit-scan.onrender.com
   ```

   Render issues the TLS certificate automatically once DNS propagates.

**Free-tier caveats:** the free instance sleeps after 15 minutes idle (first
visitor waits ~30–60 s for cold start) and the filesystem is wiped on every
deploy/restart. Fine for demos; use Starter for anything you send to clients.

---

## Path B — Railway

1. Push the repo to GitHub.
2. railway.com → **New Project** → **Deploy from GitHub repo** → pick the repo.
   Railway detects the `Dockerfile` and builds it.
3. After the first deploy: service → **Settings → Networking** →
   **Generate Domain**. When prompted for the port, enter **8000**
   (or set the `PORT` handling aside — the container binds 8000 via
   `gunicorn.conf.py`).
4. Test at the generated `*.up.railway.app` URL.
5. Custom domain: **Settings → Networking → Custom Domain** → enter
   `scan.example.co.za` → add the CNAME Railway shows you at your DNS host.
   TLS is automatic.

**Cost:** usage-based; a small always-on service like this typically lands
around $5/month on the Hobby plan. No sleep-on-idle like Render free.

---

## Path C — Bare VPS (Hetzner or Afrihost) with Docker + Caddy

Cheapest long-term and fully yours. Hetzner CX22 (~€4/m, Falkenstein) or an
Afrihost/local VPS if you want ZA hosting and rand billing.

### 1. Provision the server

- Ubuntu 24.04 LTS, smallest instance (2 GB RAM is plenty).
- SSH in as root, create a user, basic hardening:

```bash
adduser orbit && usermod -aG sudo orbit
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw enable
```

### 2. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
usermod -aG docker orbit
```

### 3. DNS first (so TLS works immediately)

At your DNS host, point the subdomain at the server's IP:

```text
A  scan  →  <your-server-IPv4>
```

Wait for `dig scan.example.co.za` to return the IP before step 5.

### 4. Build and run the app container

```bash
git clone <your-repo-url> scanengine && cd scanengine
docker build -t orbit-scan .
docker run -d --name orbit-scan --restart unless-stopped \
  -p 127.0.0.1:8000:8000 \
  orbit-scan
```

Note `127.0.0.1:` — the app is only reachable via Caddy, not directly.

### 5. Caddy for HTTPS (automatic Let's Encrypt)

```bash
docker run -d --name caddy --restart unless-stopped \
  --network host \
  -v caddy_data:/data -v caddy_config:/config \
  caddy:2 caddy reverse-proxy \
    --from scan.example.co.za \
    --to 127.0.0.1:8000
```

That's it — Caddy obtains and renews the TLS certificate automatically.
Visit `https://scan.example.co.za`.

For anything more than one site, switch to a `Caddyfile`:

```text
scan.example.co.za {
    reverse_proxy 127.0.0.1:8000
}
```

### 6. Updating

```bash
cd scanengine && git pull
docker build -t orbit-scan . && docker rm -f orbit-scan
docker run -d --name orbit-scan --restart unless-stopped \
  -p 127.0.0.1:8000:8000 orbit-scan
```

---

## Adding ANTHROPIC_API_KEY later (AI interview layer)

The next layer (conversational AI interview) reads `ANTHROPIC_API_KEY` from
the environment. Nothing in the current image needs it, so you can add it any
time without rebuilding:

- **Render:** service → **Environment** → add `ANTHROPIC_API_KEY` → Save
  (triggers a redeploy).
- **Railway:** service → **Variables** → add `ANTHROPIC_API_KEY` → deploy.
- **VPS:** pass it at run time — never bake it into the image:

  ```bash
  docker run -d --name orbit-scan --restart unless-stopped \
    -p 127.0.0.1:8000:8000 \
    -e ANTHROPIC_API_KEY=sk-ant-... \
    orbit-scan
  ```

  Or keep it in a root-only file and use `--env-file /etc/orbit/env`.

Do not commit the key to git, and don't put it in the Dockerfile.

When you switch the interview layer to LIVE mode, also add the SDK to
`requirements.txt` (it's a lazy optional import today, so it's not in the
image yet):

```text
anthropic>=0.84
```

Then rebuild/redeploy.

---

## Persistent storage for /tmp/scans (generated PDFs)

Generated reports are written to `/tmp/scans` and indexed in an in-memory
dict (`SCANS` in `webapp.py`). This means **reports do not survive a restart,
redeploy, or scale-out** — the download link is valid only while the same
process that generated it is alive.

**Recommendation for v1: accept ephemerality.** The flow is
"run scan → download PDF immediately", so losing old PDFs on restart costs
nothing — the user just re-runs the 10-minute scan. The UI already handles it
("Report expired — run the scan again.").

If you later want reports to persist (e.g. emailed links that work days
later):

- **VPS:** mount a volume — `docker run ... -v orbit_scans:/tmp/scans ...`.
  Note the volume alone is not enough: the in-memory `SCANS` index also
  resets on restart, so `webapp.py` would need to fall back to checking the
  file on disk for a given id.
- **Render:** attach a Persistent Disk (Starter plan+) mounted at
  `/tmp/scans`. Same in-memory-index caveat applies.
- **Railway:** add a Volume mounted at `/tmp/scans`. Same caveat.
- **Better long-term:** upload PDFs to object storage (Cloudflare R2 /
  Backblaze B2 — both have free tiers) and serve signed URLs. Do this when
  the WhatsApp channel lands.

Also note: `gunicorn.conf.py` deliberately runs **1 worker process with 8
threads**. With 2+ worker processes the in-memory `SCANS` dict is per-worker,
and the PDF download request can hit a worker that never saw the scan —
tested locally: with `workers = 2` the report link 404s about half the time
even though the PDF is on disk. Don't raise `workers` until `webapp.py`
falls back to checking `/tmp/scans` on disk for unknown ids.

---

## Quick local smoke test

```bash
docker build -t orbit-scan .
docker run --rm -p 8000:8000 orbit-scan
# open http://localhost:8000, run a scan, download the PDF
```
