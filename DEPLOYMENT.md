# Deploying to Render: step-by-step for beginners

Goal: a public `https://….onrender.com` link for your faculty and interviewers.

> **Honest summary first**
> * Your app **cannot run on Render's Free plan** (or the 512 MB Starter plan). PyTorch + YOLO use about
>   **490 MB just sitting idle** and **~670 MB while analysing** (measured). It needs the **1 CPU / 2 GB plan**.
> * Cost (Render's published prices): **$25/month** for the 2 GB service + **$1.25/month** for a 5 GB disk
>   (disks cost $0.25 per GB per month). Billing is prorated by the second, so you can **delete the service
>   after your viva/interviews** and stop paying.
> * A persistent disk is **only available on paid plans**. That is why the paid plan is required for
>   keeping your database and uploads across restarts.

---

## 1. What I changed

### Modified files
| File | What changed and why |
|---|---|
| `app.py` | Added the module-level `app = create_app()` that Gunicorn needs (this was the error: *Failed to find attribute 'app'*). Added HTTPS proxy handling, recovery of jobs interrupted by a restart, background model preloading, an **optional** site password, and a friendlier 500 message. `python app.py` still works locally. |
| `config.py` | Server-safe Ultralytics settings (never auto-installs packages), `MAX_VIDEO_SECONDS` limit, protection against a damaged `settings.json`, and `safe_error()` so server file paths never reach the browser. |
| `detection/detector.py` | If Settings says GPU `0` but the server has none, it now falls back to CPU instead of crashing every analysis. |
| `risk_engine/risk_model.py` | The Random Forest file (11.7 MB) was re-read from disk for **every incident**. Now cached. If it ever fails to load, it is now **logged** instead of silently switching to rule-based scoring. |
| `services/upload_service.py` | Rejects videos longer than `MAX_VIDEO_SECONDS` (and deletes them). |
| `services/incident_service.py`, `routes/main_routes.py` | Error text shown in the browser no longer contains server paths. |
| `routes/api_routes.py` | `/api/health` also reports whether the storage is writable. |
| `requirements.txt` | Pinned to the exact versions you developed with; `opencv-python-headless`; Gunicorn pinned. |
| `.gitignore` | **Fixed a deployment-breaking bug:** it ignored `models/**/*.pt` and `*.joblib`, so your AI models would never have reached GitHub. Now they are included; `.env`, `venv`, local DB, uploads and `.DS_Store` are excluded. |
| `.env.example` | Updated, no secrets. |
| `tests/conftest.py` | One line so tests don't start background loading. |
| `README.md` | Link to this guide. |

### New files
| File | Purpose |
|---|---|
| `render.yaml` | Tells Render everything (plan, disk, env vars, commands) so you click almost nothing. |
| `build.sh` | The build command: installs CPU-only PyTorch, your requirements, headless OpenCV, then checks the model files exist. |
| `gunicorn.conf.py` | Gunicorn settings. **1 worker + 4 threads** (required: analysis jobs run in the web process). |
| `requirements-dev.txt` | Adds `pytest` for local testing. |
| `tests/test_deployment.py` | 11 new tests for the changes above. |
| `DEPLOYMENT.md` | This guide. |

Nothing was removed. UI, templates, agents, YOLO, ByteTrack and the Random Forest are unchanged.

---

## 2. What I tested (and what I could not)

Tested by running the app under **production Gunicorn** with the same environment variables as Render, a
separate "disk" folder, real images and real videos:

| # | Check | Result |
|---|---|---|
| 1 | Startup with `gunicorn app:app` | ✅ (original code failed here, reproduced) |
| 2–3 | Dashboard + all 12 pages | ✅ all HTTP 200 |
| 4 | Image upload | ✅ 4 real photos analysed (1.5–3 s each) |
| 5 | Video upload | ✅ 6 s clip in 6 s; 20 s clip in 26 s (single CPU core) |
| 6 | YOLO PPE detection (`ppe_best.pt`) | ✅ real detections of helmets, vests, gloves, boots, goggles and their "no_" classes |
| 7 | ByteTrack worker tracking | ✅ persistent worker IDs across frames |
| 8 | Risk score | ✅ `method: random forest` (not the fallback) |
| 9–10 | LangGraph 5-agent workflow, recommendations, notifications | ✅ (template recommendations; High-risk raised a notification) |
| 11 | Incident history, filters, detail, status change | ✅ |
| 12 | PDF + CSV reports | ✅ valid PDF with evidence images; CSV opens |
| 13 | Persistence | ✅ stopped and restarted the server: all 64 incidents, workers, evidence and reports survived |
| 14 | `/api/health` | ✅ |
| – | Annotated video plays in browsers | ✅ H.264/yuv420p, Range requests (seeking) work |
| – | Security | ✅ 413 for oversize, bad/fake files rejected, cross-site writes blocked, path traversal blocked, no server paths in errors |
| – | Crash mid-analysis | ✅ job is marked *failed* after restart instead of hanging |
| – | Automated tests | ✅ **59 passed** (your 48 + 11 new) |

**Not tested, you should know:**
* **The real Render build and the public URL.** I have no access to your GitHub or Render, so no live URL
  exists yet. I could not even reach PyTorch's CPU download server from my sandbox; I tested with an
  equivalent CPU-only PyTorch 2.15 build instead. `build.sh` fails loudly at the exact failing step if
  something differs, so any problem will be visible in the logs.
* **Python version.** You developed on 3.10.12; I tested on **3.12** and set Render to 3.12.
* **The OpenAI (LLM) path with a real key.** No key was provided. It is covered by your unit tests with a
  fake model, and falls back to templates automatically.

---

## 3. Step by step

### Step A: Get the project
1. Download and **unzip** `construction-safety-monitoring.zip` into a **new, empty folder**
   (not on top of your old project folder).

### Step B: Put it on GitHub
1. Create a free account at <https://github.com> and click **New repository**.
   Name: `construction-safety-monitoring`. Choose **Private** (Render can still read it). Do **not** tick
   "Add a README". Click **Create repository**.
2. Install Git (<https://git-scm.com/downloads>). Open a terminal inside the unzipped folder and run
   (replace `YOUR-USERNAME`):

```bash
git init
git add .
git status
```
   **Check the list:** you must see `models/yolo/ppe_best.pt` and `models/risk/risk_model.joblib`, and you
   must **not** see `.env` or `venv`. Then:

```bash
git commit -m "Deployment-ready construction safety monitoring"
git branch -M main
git remote add origin https://github.com/YOUR-USERNAME/construction-safety-monitoring.git
git push -u origin main
```
   When asked to log in, use your GitHub username and a **Personal Access Token** as password
   (GitHub → Settings → Developer settings → Personal access tokens), or install *GitHub Desktop*
   which handles login for you.
   > Don't use the website's "upload files" button: it limits you to about 100 files per upload, and this
   > project has 98 files plus folders.

### Step C: Create the service on Render (Blueprint, easiest)
1. Sign up at <https://render.com> (use "Sign in with GitHub"). Add a payment card (required for paid plans).
2. Click **New +** → **Blueprint**.
3. Connect your GitHub account, select the `construction-safety-monitoring` repository, click **Connect**.
4. Render reads `render.yaml` and shows: web service, plan **1c-2g** ($25/mo), disk **safety-data 5 GB**.
   Click **Deploy Blueprint**.

### Step C (alternative): manual setup
**New +** → **Web Service** → pick the repo, then set exactly:

| Field | Value |
|---|---|
| Language / Runtime | **Python 3** |
| Region | Singapore |
| Branch | `main` |
| Build Command | `bash build.sh` |
| Start Command | `gunicorn app:app -c gunicorn.conf.py` |
| Instance type | **1 CPU / 2 GB** (`standard`) |
| Health Check Path | `/api/health` |

Under **Advanced → Add Disk**: Name `safety-data`, Mount Path `/var/data`, Size `5` GB.

Environment variables (**Advanced → Environment Variables**):

| Key | Value | Why |
|---|---|---|
| `PYTHON_VERSION` | `3.12` | Render's default (3.14) is too new for the ML libraries |
| `SAFETY_DATA_DIR` | `/var/data` | Stores database, uploads, reports on the disk |
| `MAX_UPLOAD_MB` | `50` | Upload size limit |
| `MAX_VIDEO_SECONDS` | `60` | Keeps one visitor from blocking the CPU |
| `PRELOAD_MODELS` | `1` | Loads AI models at startup |
| `WEB_THREADS` | `4` | |
| `LLM_MODEL` | `gpt-4o-mini` | Only used if you add a key |

Optional (add only in the Render dashboard, **never** in GitHub):
* `OPENAI_API_KEY`: enables LLM-written recommendations. Without it, built-in templates are used.
* `BASIC_AUTH_PASSWORD` (+ optional `BASIC_AUTH_USER`, default `admin`): puts a login in front of the whole
  site. The health check stays open. See "Security" below before deciding.

### Step D: Watch the deployment
1. Open your service → **Logs**. The first build downloads PyTorch and takes several minutes.
2. Success looks like these lines, in order:
   * `==> Build finished`
   * `Listening at: http://0.0.0.0:10000`
   * `YOLO model ready: ppe_best.pt (12 classes, device=cpu)`
   * `Risk model: Random Forest loaded`
3. The status turns **Live** and your URL appears at the top: `https://construction-safety-monitoring-xxxx.onrender.com`.

### Step E: Test the public URL
1. Open `<your-url>/api/health`. You should see `"status":"ok"`, `"model_found":true`, `"risk_model":true`, `"storage":"ok"`.
2. Open the home page, click through every menu item.
3. **Upload → Image**: use `data/sample_videos/sample_site.jpg` from the project. Wait a few seconds, then see
   Incidents, Recommendations, Notifications.
4. **Upload → Video**: use `data/sample_videos/20sec.mp4` (about 30–60 s to process).
5. **Reports** → download PDF and CSV.
6. Persistence check: Render dashboard → **Manual Deploy → Restart service**, reload the site. Your data is still there.

---

## 4. Fixing common errors

| What you see in the logs / browser | Cause and fix |
|---|---|
| `MISSING MODEL FILE: models/yolo/ppe_best.pt` | The weights didn't reach GitHub. Run `git add -f models` then commit and push. |
| Build fails near `download.pytorch.org` | Temporary network problem. Click **Manual Deploy → Clear build cache & deploy**. |
| `A CUDA build of PyTorch was installed` | Step 1 of `build.sh` didn't run. Confirm Build Command is exactly `bash build.sh`. |
| `Failed to find attribute 'app'` | Start Command must be `gunicorn app:app -c gunicorn.conf.py` and you must be using this corrected `app.py`. |
| `libGL.so.1: cannot open shared object file` | The non-headless OpenCV is installed. Use `bash build.sh`; don't install `opencv-python` yourself. |
| `Ran out of memory` / service restarts during analysis | You are on a plan under 2 GB. Switch to **1 CPU / 2 GB**. |
| Wrong Python / strange install errors | Add `PYTHON_VERSION` = `3.12`, then **Clear build cache & deploy**. |
| Health check failing / "Deploy timed out" | Open Logs and read the first error. Check the disk is attached at `/var/data`. |
| Analysis says **failed: The application stopped during analysis** | The service restarted/redeployed during an analysis. Delete the entry and upload again. |
| "Video is 81 s long…" | By design (`MAX_VIDEO_SECONDS`). Trim the video or raise the variable. |
| "File is larger than 50 MB" | By design (`MAX_UPLOAD_MB`). |
| Recommendations say *rule-based template* | Normal without an API key. Add `OPENAI_API_KEY` to enable the LLM. |
| Page takes long the first time after a deploy | The models are loading (up to a minute). Paid services don't sleep. |

---

## 5. Limits you should know about (plan and design)

* **One instance only.** A disk ties the service to a single instance, and the analysis queue lives in the
  web process. This is the correct setup for SQLite.
* **Short downtime on every deploy**, and an analysis that is running during a deploy/restart is lost
  (it is marked failed). Don't redeploy right before a demo.
* **Analysis is one job at a time.** On 1 CPU a 20 s clip took ~26 s in my test; a long queue means waiting.
  Real Render speed may differ.
* **The disk can be enlarged but not shrunk.** Uploads and result videos accumulate. Use the delete buttons
  on the Monitoring page.
* **"All incidents" PDF is heavy** (about 18 MB with 64 incidents because it embeds evidence photos). For
  demos, download a single-incident PDF or the CSV.
* **Back up what matters:** download the CSV/PDF reports yourself; don't rely only on the disk.
* **Tracking quality:** on a crowded 20 s test clip the tracker assigned many different worker IDs (54).
  This is detector/tracker behaviour in your pipeline, not a deployment issue, but expect it in demos with
  crowded footage.

## 6. Security

* No secrets are in the code or the zip. Your `.env` was **not** included. (I checked: it contained no API key.)
* **Anyone with the link can upload, change Settings and delete data**: the app has no login. For a public
  link shared widely, set `BASIC_AUTH_PASSWORD` and give the password to your faculty. Otherwise anyone
  who finds the URL can use your CPU time.
* Uploads are checked for allowed type, real decodability, size and (on Render) duration. Evidence and result
  files are served only from their own folders; path traversal was tested and blocked.
* If you ever put a real API key in a file or chat, **revoke it and create a new one**.
