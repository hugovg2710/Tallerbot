---
name: blink-deployment-structure
description: How to create a standard deployment structure (cloudbuild, Dockerfiles, shell scripts, requirements, .gcloudignore/.dockerignore) for GCP Cloud Run services. Make sure to use this skill whenever the user wants to setup deployment, deploy a service, add Dockerfiles, setup cloud build, work on a .gcloudignore or .dockerignore, debug what the build context uploads, or deploy to Cloud Run.
---

# Cloud Functions — Deployment Skills

This is the deployment playbook for GCP Cloud Run services in this workspace. It contains templates, CMD patterns, checklists, and troubleshooting for deploying services.

---

## Deployment Structure

Many services use a standardized deployment structure that allows easy (re)deployment from a local IDE. The structure consists of 10 files:

| File | Purpose |
|------|---------|
| `cloudbuild_prod.yaml` | Cloud Build configuration for production |
| `cloudbuild_test.yaml` | Cloud Build configuration for test |
| `deployment_prod.sh` | Shell script to deploy to production |
| `deployment_test.sh` | Shell script to deploy to test |
| `Dockerfile.prod` | Docker image definition for production |
| `Dockerfile.test` | Docker image definition for test |
| `requirements_prod.txt` | Python dependencies for production |
| `requirements_test.txt` | Python dependencies for test |
| `.gcloudignore` | What is **uploaded** to Cloud Build |
| `.dockerignore` | What `COPY . .` puts **into the image** |

> **The last two are not interchangeable and must never be copied into one another.** See [Build context](#build-context-gcloudignore-and-dockerignore) — getting this wrong either fails the build outright or, worse, ships an image missing runtime assets.

### Deployment Workflow

```
1. Make code changes (main.py, other files)
2. Update requirements if needed (requirements_prod.txt, requirements_test.txt)
3. Update environment variables in deployment scripts if needed
4. Deploy to test: sh deployment_test.sh
5. Verify in test environment
6. Deploy to production: sh deployment_prod.sh
```

> **Note**: Always create both prod and test configurations simultaneously when setting up a new service.

---

## Templates

### Decision: Artifact Registry Required?

Before using templates, check if the project needs **Artifact Registry** access for private `blink-utils-*` packages:

1. Check `requirements.txt` or `requirements_prod.txt` for packages starting with `blink-utils-*`
2. Check `main.py` imports for `from blink_utils_*` or `import blink_utils_*`

**If blink-utils packages are found** → Use [Templates WITH Artifact Registry](#templates-with-artifact-registry)  
**If NO blink-utils packages** → Use [Templates WITHOUT Artifact Registry](#templates-without-artifact-registry-simple)

### Available blink-utils packages:
- `blink-utils-logger` - Logging utilities
- `blink-utils-bq-helper` - BigQuery helper (BigQueryHelper class)
- `blink-utils-llm-pricing` - LLM cost calculation (LLMCostCalculator)
- `blink-utils-llm-completion` - LLM completion wrapper (get_completion function)

---

## Templates WITHOUT Artifact Registry (Simple)

Use these templates when the project does **NOT** use any `blink-utils-*` packages.

### cloudbuild_prod.yaml

```yaml
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - build
      - '-f'
      - Dockerfile.prod
      - '-t'
      - europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME
      - '.'
images:
  - europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME
```

### cloudbuild_test.yaml

```yaml
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - build
      - '-f'
      - Dockerfile.test
      - '-t'
      - europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME
      - '.'
images:
  - europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME
```

### deployment_prod.sh

```bash
#!/usr/bin/env bash
set -euo pipefail

gcloud auth configure-docker europe-west1-docker.pkg.dev

gcloud config set project projectml-345114 \
  && gcloud builds submit --config cloudbuild_prod.yaml \
    && gcloud run deploy SERVICE_NAME \
    --image=europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME \
    --execution-environment=gen2 \
    --timeout=3600 \
    --cpu=1 \
    --memory=512Mi \
    --min-instances=0 \
    --set-env-vars=GCP_PROJECT_ID="projectml-345114",\
LOG_NAME="SERVICE_NAME",\
LOG_LEVEL="INFO" \
    --region=europe-west1 \
    --project=projectml-345114 \
    --allow-unauthenticated \
  && gcloud run services update-traffic SERVICE_NAME --to-latest
```

### deployment_test.sh

```bash
#!/usr/bin/env bash
set -euo pipefail

gcloud auth configure-docker europe-west1-docker.pkg.dev

gcloud config set project projectml-test \
  && gcloud builds submit --config cloudbuild_test.yaml \
    && gcloud run deploy SERVICE_NAME \
    --image=europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME \
    --execution-environment=gen2 \
    --timeout=3600 \
    --cpu=1 \
    --memory=512Mi \
    --min-instances=0 \
    --set-env-vars=GCP_PROJECT_ID="projectml-test",\
LOG_NAME="SERVICE_NAME",\
LOG_LEVEL="INFO" \
    --region=europe-west1 \
    --project=projectml-test \
    --allow-unauthenticated \
  && gcloud run services update-traffic SERVICE_NAME --to-latest
```

### Dockerfile.prod / Dockerfile.test

```dockerfile
FROM python:3.13-slim

ENV PYTHONUNBUFFERED True
ENV APP_HOME /app
ENV PORT 8080
ENV PYTHONPATH="${PYTHONPATH}:/app"

WORKDIR $APP_HOME

COPY requirements_prod.txt .
RUN pip install --no-cache-dir -r requirements_prod.txt

COPY . .

EXPOSE $PORT
CMD ["functions-framework", "--target=FUNCTION_NAME", "--port=8080"]
```

> **Note**: For `Dockerfile.test`, change `requirements_prod.txt` to `requirements_test.txt`

### requirements_prod.txt / requirements_test.txt

Pin them. See [Pinning dependencies](#pinning-dependencies) below for how — it is a two-file
pattern (`requirements.in` edited by hand, `requirements_*.txt` generated and fully pinned),
not a list of package names typed from memory.

---

## Pinning dependencies

**Pin every version, including transitive dependencies.** An unpinned `fastapi` means today's
build and next month's build install different code, so a deploy that suddenly breaks is
unattributable — the image changed without the repo changing.

The repo currently has both styles, and they are not equally good:

| Style | Example | Verdict |
|---|---|---|
| Floors on direct deps (`fastapi>=0.115.0`) | `ai-grader-service` | Reproducible only by luck |
| Fully pinned, transitive included | `speech-service`, `help-agent-rag` | **Use this** |

### The two-file pattern

A fully-pinned file answers "what will be installed" but loses "what did we actually ask for":
nobody can tell which 11 of 53 lines are intentional. So keep both.

**`requirements.in`** — direct dependencies only, edited by hand, no versions:

```
fastapi
gunicorn
uvicorn[standard]
google-cloud-storage
google-genai
```

**`requirements_prod.txt` / `requirements_test.txt`** — generated, fully pinned, with `# via`
annotations showing what pulled each transitive package in:

```bash
uv pip compile requirements.in --python-version 3.13 --no-header -o requirements_prod.txt
cp requirements_prod.txt requirements_test.txt   # identical when there are no blink-utils
```

Match `--python-version` to the base image in the Dockerfile, or the resolution can pick
wheels the image cannot install.

**Resolve against PyPI as it is today.** Do not copy pins from an existing service to save a
step — that inherits another service's upgrade debt and quietly pins a new service to old
libraries. Regenerate whenever `requirements.in` changes.

With blink-utils, keep the `--extra-index-url` line at the top of the generated file (see the
Artifact Registry template) and re-add it after each regeneration.

**Add `requirements.in` to both ignore files.** The image installs the pinned file; the `.in`
is a development source and has no business in the build context or the image layer.

**On this machine**, run `uv pip compile` from WSL — the Windows-side Python cannot make HTTPS
requests.

---

## Templates WITH Artifact Registry

Use these templates when the project uses `blink-utils-*` packages.

### cloudbuild_prod.yaml

```yaml
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - build
      - '--build-arg'
      - ARTIFACT_REGISTRY_TOKEN=${_ARTIFACT_REGISTRY_TOKEN}
      - '-f'
      - Dockerfile.prod
      - '-t'
      - europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME
      - '.'
images:
  - europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME
```

### cloudbuild_test.yaml

```yaml
steps:
  - name: 'gcr.io/cloud-builders/docker'
    args:
      - build
      - '--build-arg'
      - ARTIFACT_REGISTRY_TOKEN=${_ARTIFACT_REGISTRY_TOKEN}
      - '-f'
      - Dockerfile.test
      - '-t'
      - europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME
      - '.'
images:
  - europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME
```

### deployment_prod.sh

```bash
#!/usr/bin/env bash
set -euo pipefail

gcloud auth configure-docker europe-west1-docker.pkg.dev

gcloud config set project projectml-345114 \
  && TOKEN="$(gcloud auth print-access-token)" \
  && gcloud builds submit --config cloudbuild_prod.yaml --substitutions=_ARTIFACT_REGISTRY_TOKEN="$TOKEN" \
    && gcloud run deploy SERVICE_NAME \
    --image=europe-west1-docker.pkg.dev/projectml-345114/blink-cloud-functions/SERVICE_NAME \
    --execution-environment=gen2 \
    --timeout=3600 \
    --cpu=1 \
    --memory=512Mi \
    --min-instances=0 \
    --set-env-vars=GCP_PROJECT_ID="projectml-345114",\
LOG_NAME="SERVICE_NAME",\
LOG_LEVEL="INFO" \
    --region=europe-west1 \
    --project=projectml-345114 \
    --allow-unauthenticated \
  && gcloud run services update-traffic SERVICE_NAME --to-latest
```

### deployment_test.sh

```bash
#!/usr/bin/env bash
set -euo pipefail

gcloud auth configure-docker europe-west1-docker.pkg.dev

gcloud config set project projectml-test \
  && TOKEN="$(gcloud auth print-access-token)" \
  && gcloud builds submit --config cloudbuild_test.yaml --substitutions=_ARTIFACT_REGISTRY_TOKEN="$TOKEN" \
    && gcloud run deploy SERVICE_NAME \
    --image=europe-west1-docker.pkg.dev/projectml-test/blink-cloud-functions/SERVICE_NAME \
    --execution-environment=gen2 \
    --timeout=3600 \
    --cpu=1 \
    --memory=512Mi \
    --min-instances=0 \
    --set-env-vars=GCP_PROJECT_ID="projectml-test",\
LOG_NAME="SERVICE_NAME",\
LOG_LEVEL="INFO" \
    --region=europe-west1 \
    --project=projectml-test \
    --allow-unauthenticated \
  && gcloud run services update-traffic SERVICE_NAME --to-latest
```

### Dockerfile.prod

```dockerfile
FROM python:3.13-slim

ENV PYTHONUNBUFFERED True
ENV APP_HOME /app
ENV PORT 8080
ENV PYTHONPATH="${PYTHONPATH}:/app"

ENV ARTIFACT_REGISTRY_URL europe-west1-python.pkg.dev/projectml-345114/blink-utils

ARG ARTIFACT_REGISTRY_TOKEN

WORKDIR $APP_HOME

COPY requirements_prod.txt .

RUN apt-get update && apt-get install -y apt-transport-https ca-certificates gnupg curl wget && \
    wget -qO - https://packages.cloud.google.com/apt/doc/apt-key.gpg | gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg && \
    echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | tee /etc/apt/sources.list.d/google-cloud-sdk.list && \
    apt-get update && apt-get install -y google-cloud-sdk

RUN apt-get update && apt-get install -y libexpat1-dev

RUN echo "[global]" > /etc/pip.conf && \
    echo "index-url = https://pypi.org/simple" >> /etc/pip.conf && \
    echo "extra-index-url = https://oauth2accesstoken:${ARTIFACT_REGISTRY_TOKEN}@${ARTIFACT_REGISTRY_URL}/simple/" >> /etc/pip.conf

RUN pip install --no-cache-dir -r requirements_prod.txt

COPY . .

EXPOSE $PORT
CMD ["functions-framework", "--target=FUNCTION_NAME", "--port=8080"]
```

### Dockerfile.test

```dockerfile
FROM python:3.13-slim

ENV PYTHONUNBUFFERED True
ENV APP_HOME /app
ENV PORT 8080
ENV PYTHONPATH="${PYTHONPATH}:/app"

ENV ARTIFACT_REGISTRY_URL europe-west1-python.pkg.dev/projectml-345114/blink-utils

ARG ARTIFACT_REGISTRY_TOKEN

WORKDIR $APP_HOME

COPY requirements_test.txt .

RUN apt-get update && apt-get install -y apt-transport-https ca-certificates gnupg curl wget && \
    wget -qO - https://packages.cloud.google.com/apt/doc/apt-key.gpg | gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg && \
    echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | tee /etc/apt/sources.list.d/google-cloud-sdk.list && \
    apt-get update && apt-get install -y google-cloud-sdk

RUN apt-get update && apt-get install -y libexpat1-dev

RUN echo "[global]" > /etc/pip.conf && \
    echo "index-url = https://pypi.org/simple" >> /etc/pip.conf && \
    echo "extra-index-url = https://oauth2accesstoken:${ARTIFACT_REGISTRY_TOKEN}@${ARTIFACT_REGISTRY_URL}/simple/" >> /etc/pip.conf

RUN pip install --no-cache-dir -r requirements_test.txt

COPY . .

EXPOSE $PORT
CMD ["functions-framework", "--target=FUNCTION_NAME", "--port=8080"]
```

### requirements_prod.txt / requirements_test.txt (with blink-utils)

```
functions-framework==3.*
google-cloud-logging
python-dotenv
# Add other dependencies as needed

# blink-utils packages (requires Artifact Registry)
--extra-index-url https://europe-west1-python.pkg.dev/projectml-345114/blink-utils/simple/
blink-utils-logger==1.0.0
# Add other blink-utils packages as needed
```

---

## Build context: `.gcloudignore` and `.dockerignore`

Both files are part of the deployment structure and they do **opposite** jobs. Create both, and never write one by copying the other.

| | `.gcloudignore` | `.dockerignore` |
|---|---|---|
| Controls | what `gcloud builds submit` **uploads** | what `COPY . .` puts in the **image layer** |
| Must contain | everything the build needs: `Dockerfile.*`, `requirements*.txt`, source, and any **asset files read at runtime** | only what the running app does not need |
| May exclude the Dockerfile? | **NO** — the build step resolves `-f Dockerfile.test` inside `/workspace` | yes, Docker reads it out of band |
| Pattern syntax | **gitignore**: an unanchored pattern matches at **every depth** | **Go `filepath.Match`** on the whole path: `*` does **not** cross `/` |

That last row is the trap. `*.md` means **"root-level `.md`"** to Docker but **"every `.md` anywhere"** to gcloud. The same line is safe in one file and destructive in the other.

**Both failure modes have happened here (`ai-grader-service`, 2026-08-17), from one file written as a mirror of the other:**

1. `Dockerfile.*` → the build died with `unable to evaluate symlinks in Dockerfile path: lstat /workspace/Dockerfile.test: no such file or directory`. Loud, immediate, easy to diagnose.
2. `*.md` → stripped all 31 bundled prompt files under `pipeline/prompts/`, which `pipeline/prompts.py` globs at **import** time. Nothing in the build would have complained; the image would simply have started with an empty prompt registry. **The build failure in (1) is the only reason this was caught.**

So the rule that generalizes: **`.gcloudignore` must not exclude any file the application reads at runtime**, and asset files are the ones that get forgotten because no import statement points at them. Prompts, templates, JSON config, `.sql`, locale files, static assets. Anchor root-only patterns with a leading slash (`/*.md`).

Safe to withhold from the upload: `deployment_*.sh` (runs on the developer's machine) and `cloudbuild_*.yaml` (`gcloud builds submit --config <file>` reads it locally and submits it as the build definition rather than reading it from the uploaded context).

### `.gcloudignore` template

```gitignore
# Gitignore syntax: an unanchored pattern matches at EVERY depth.
# NOT a copy of .dockerignore. Verify edits with: gcloud meta list-files-for-upload

# Python build and test artifacts
__pycache__/
*.pyc
*.pyo
*.pyd
.pytest_cache/
.venv/
.uv-cache/

# Local development files and scratch output
.env
local/
local_output_*/
tests/

# Git
.git/
.gitignore
.github/

# Deployment definitions (run locally / submitted as the build definition).
# Dockerfile.* is deliberately NOT excluded — the build needs it in /workspace.
deployment_*.sh
cloudbuild_*.yaml

# Documentation. Leading slash = root level only, so nested asset .md files
# (e.g. prompts) stay in the upload.
docs/
openspec/
/*.md
```

### `.dockerignore` template

```gitignore
# Go filepath.Match against the whole path: `*` does not cross `/`,
# so `*.md` here means root-level .md only.

__pycache__/
*.pyc
*.pyo
*.pyd
.pytest_cache/
.venv/
.uv-cache/

.env
local/
local_output_*/
tests/

.git
.gitignore
.github/

deployment_*.sh
cloudbuild_*.yaml
Dockerfile.*

docs/
openspec/
*.md
```

### Verify before burning a build

```bash
gcloud meta list-files-for-upload      # exact file list that would be sent
```

Check the output actually contains the Dockerfile, the requirements file, and every runtime asset directory. A quick count against the filesystem catches an over-broad pattern in seconds; a Cloud Build round trip takes minutes and can succeed while shipping a broken image.

If a service has no `.gcloudignore` at all, gcloud falls back to `.gitignore`, which is usually wrong in the other direction — it does not exclude `docs/` or `openspec/`, so those get uploaded on every build.

---

## Dockerfile CMD Patterns

Analyze `main.py` to determine the correct `CMD` for the Dockerfile:

### Pattern 1: Functions Framework HTTP

**Detection**: `@functions_framework.http` decorator or `import functions_framework`

```python
import functions_framework

@functions_framework.http
def my_function(request):
    return "OK", 200
```

**CMD**:
```dockerfile
CMD ["functions-framework", "--target=my_function", "--port=8080"]
```

### Pattern 2: Functions Framework Cloud Event (Pub/Sub)

**Detection**: `@functions_framework.cloud_event` decorator

```python
import functions_framework

@functions_framework.cloud_event
def my_function(cloud_event):
    # Process event
    pass
```

**CMD**:
```dockerfile
CMD ["functions-framework", "--target=my_function", "--port=8080"]
```

### Pattern 3: Flask with Gunicorn

**Detection**: `app = Flask(__name__)` or `from flask import Flask`

```python
from flask import Flask

app = Flask(__name__)

@app.route("/", methods=["POST"])
def endpoint():
    return {"status": "ok"}, 200
```

**CMD**:
```dockerfile
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "-w", "2", "--timeout", "180", "main:app"]
```

**Additional requirement**: Add `gunicorn` to requirements.txt

### Pattern 4: FastAPI with Uvicorn Workers

**Detection**: `app = FastAPI()` or `from fastapi import FastAPI`

```python
from fastapi import FastAPI

app = FastAPI()

@app.post("/")
async def endpoint():
    return {"status": "ok"}
```

**CMD**:
```dockerfile
CMD ["gunicorn", "-k", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8080", "-w", "2", "--timeout", "180", "main:app"]
```

**Additional requirements**: Add `gunicorn`, `uvicorn` to requirements.txt

---

## Agent Checklist: Creating Deployment Structure

When instructed to create a deployment structure for a folder, follow this checklist:

### 1. Analyze Dependencies

- [ ] Read `requirements.txt` (or similar) if it exists
- [ ] Check `main.py` imports
- [ ] **Decision**: Are `blink-utils-*` packages used?
  - YES → Use Artifact Registry templates
  - NO → Use Simple templates
- [ ] Write `requirements.in` with the direct dependencies, then generate the pinned
      `requirements_prod.txt` / `requirements_test.txt` with `uv pip compile` — see
      [Pinning dependencies](#pinning-dependencies). Never hand-type versions, and never copy
      pins from another service.

### 2. Identify Application Pattern

- [ ] Read `main.py` to identify the framework used
- [ ] **Decision**: Which pattern?
  - `functions_framework.http` or `functions_framework.cloud_event` → Functions Framework CMD
  - `Flask` → Gunicorn CMD
  - `FastAPI` → Gunicorn + Uvicorn CMD

### 3. Extract Function/Entry Point Name

- [ ] Find the decorated function name (for functions-framework) or verify `app` variable exists (for Flask/FastAPI)
- [ ] Replace `FUNCTION_NAME` in Dockerfile CMD

### 4. Determine Service Name

- [ ] Use folder name as service name (kebab-case)
- [ ] Replace all `SERVICE_NAME` placeholders in templates

### 5. Identify Environment Variables

- [ ] Search for `os.environ.get()`, `os.getenv()`, `os.environ[]` in all Python files
- [ ] Check for `.env` file patterns
- [ ] **Standard env vars** (always include):
  - `GCP_PROJECT_ID` - Project identifier
  - `LOG_NAME` - CloudLogging identifier (use service name)
  - `LOG_LEVEL` - Usually "INFO"
- [ ] Add service-specific env vars to `--set-env-vars` in deployment scripts

### 6. Identify Secrets

- [ ] Look for API keys, tokens, credentials patterns
- [ ] Check for references to Secret Manager
- [ ] Add to `--set-secrets` in deployment scripts using format: `SECRET_NAME=secret_id:latest`
- [ ] **If OpenAI is used**: Inform/confirm with the user which OpenAI API key secret to use. Different subprojects may use different API keys, so verify if an existing secret should be reused or if a new one needs to be created in Secret Manager

### 7. Adjust Resource Settings (if needed)

Default values work for most services. Adjust if:
- [ ] Service does heavy processing → Increase `memory` (1Gi, 2Gi, 4Gi)
- [ ] Service needs more CPU → Increase `cpu` (2)
- [ ] Service needs to stay warm → Increase `min-instances` (1)
- [ ] Service has long operations → Verify `timeout` is sufficient

### 8. Authentication

- [ ] Default: `--allow-unauthenticated`
- [ ] For internal-only services: Change to `--no-allow-unauthenticated`

### 9. Identify Runtime Asset Files

Before writing the ignore files, find every non-`.py` file the application reads at runtime — these are what an over-broad `.gcloudignore` silently deletes, and no import statement points at them:

- [ ] Search for `glob(`, `Path(__file__).parent`, `open(`, `read_text()`, `importlib.resources`
- [ ] Common cases: prompt `.md`, Jinja/HTML templates, JSON or YAML config, `.sql`, locale files, static assets
- [ ] **Confirm none of them is matched by a pattern in `.gcloudignore`** — remember unanchored patterns match at every depth there

### 10. Create All Files

Create these 10 files in the service folder:
- [ ] `cloudbuild_prod.yaml`
- [ ] `cloudbuild_test.yaml`
- [ ] `deployment_prod.sh`
- [ ] `deployment_test.sh`
- [ ] `Dockerfile.prod`
- [ ] `Dockerfile.test`
- [ ] `requirements_prod.txt`
- [ ] `requirements_test.txt`
- [ ] `.gcloudignore` — written from its own template, **not** copied from `.dockerignore`
- [ ] `.dockerignore`

### 11. Verify Before Deploying

- [ ] `bash -n deployment_test.sh` and `bash -n deployment_prod.sh` — catches a stray comment inside a `\`-continued command
- [ ] `gcloud meta list-files-for-upload` — confirm the Dockerfile, the requirements file and every runtime asset from step 9 are present
- [ ] Confirm `deployment_prod.sh` was not left carrying a temporary value copied from the test script (model pins, feature flags, image tags)

### 12. Minimal Code Changes (if needed)

If `main.py` doesn't follow any recognized pattern:
- [ ] Add `functions_framework` import and decorator if it's a simple function
- [ ] Or wrap in Flask/FastAPI app if more complex routing is needed
- [ ] Keep changes as minimal and non-invasive as possible

---

## Reference: Existing Services

These services have the deployment structure and can be used as references:

| Service | Artifact Registry | App Pattern | Notes |
|---------|-------------------|-------------|-------|
| `pipedrive-synchro` | No | FastAPI/Gunicorn (UvicornWorker) | Small two-route batch service; entrypoint `src/main.py` |
| `curricular_map` | No | Flask/Gunicorn | |
| `helpscout-tagger` | Yes | functions-framework | |
| `help-assistant` | Yes | Flask/Gunicorn | |
| `speech-service` | No | FastAPI/Uvicorn | |
| `transform-pdf-step1` | Yes | Flask/Gunicorn | |
| `transform-pdf-step2` | Yes | Flask/Gunicorn | |
| `tutor-ai` | Yes | Flask | Complex RAG application |
| `vectorizer` | Yes | functions-framework | |
| `ai-grader-service` | No | FastAPI/Uvicorn | Full 10-file structure. Reference for `.gcloudignore` vs `.dockerignore`, the `^--^` env-var delimiter, and runtime asset files (bundled prompts) |

---

## Common Secrets Reference

Secrets that may be needed (check Secret Manager in GCP console; names verified in `projectml-345114` on 2026-09-29):

| Secret ID | Common Usage |
|-----------|--------------|
| `<service>_openai` (for example `curricular_map_openai`, `helpscout_openai`) | OpenAI API access; each service has its own key, there is no shared `openai_api_key` |
| `pipedrive_api_key` | Pipedrive CRM integration |
| `helpscout_python_app_secret` | Help Scout Mailbox API OAuth2 client secret, used with the `HELPSCOUT_APP_ID` env var |
| `helpscout_webhook_conversation_created` | Signature secret of the Help Scout `conversation.created` webhooks |

---

## Notes: Logging + Scheduler

- Logging: `blink_utils.logger.save_logs` builds a Cloud Logging client and writes synchronously on every call, so a logging failure fails the request, and it needs the private Artifact Registry index (token build argument and `pip.conf`) at build time. On Cloud Run, structured JSON lines on stdout avoid both; `vectorizer/utils/logging.py` is the reference since BK-35936. Neither vectorizer nor ai-tutor-feedback uses `save_logs` any more.
- Cloud Scheduler (OIDC): for scheduled Cloud Run services, keep the exact scheduler command in the service README for reference and updates. The current command (already edited for `ai-tutor-feedback`) lives in `ai-tutor-feedback/README.md`, along with cron format notes.

---

## Deployment Script Gotchas

These have all cost real debugging time in this workspace.

### Comments cannot go inside a `\`-continued command

A `#` comment placed between the backslash-continued lines of `gcloud run deploy` is a **bash syntax error**, not an ignored line. Put explanatory blocks *above* the command, and run `bash -n <script>.sh` after any edit.

```bash
# ✅ comment block belongs here, before the command
gcloud run deploy "${SERVICE_NAME}" \
  --image="${IMAGE}" \
  # ❌ this breaks the script
  --region="${REGION}"
```

### `--set-env-vars` values containing commas

The default separator is a comma, so a value that itself contains one (e.g. `MODEL_X="gemini-3.7-flash,0.0"`) silently splits into two bogus vars — or errors. Use the **alternate delimiter** form: start the value with `^--^` and separate entries with `--`.

```bash
  --set-env-vars=^--^GCP_PROJECT_ID="${PROJECT_ID}"--\
MODEL_GRADING="gemini-3.7-flash,0.3"--\
LOG_LEVEL="INFO" \
```

### Runtime env vars belong in the deploy script, never in `cloudbuild.yaml`

`options.env` in a Cloud Build config applies to the **build steps' shell**, not to the deployed container. Anything defined there never reaches runtime and only creates drift against the deploy script. Keep `cloudbuild_*.yaml` limited to building and pushing the image.

### Temporary values pinned in a test script

When a value is pinned in `deployment_test.sh` for an experiment (a model version, a feature flag), write the reason and the removal condition in a comment block above the command, and **check `deployment_prod.sh` was not given the same pin**. Verify before any prod deploy.

### `gcloud config set project` can fail on managed laptops

If CLI certificate validation fails on an affected managed Windows workstation, consult [development environment troubleshooting](../../../docs/development-environment.md#tls-trust-on-managed-windows) for diagnosis and CA-bundle settings. Confirm the actual symptom before assuming Avast interception; use an explicit project flag where possible while diagnosing one operation.

---

## Troubleshooting

### `unable to evaluate symlinks in Dockerfile path: lstat /workspace/Dockerfile.test: no such file or directory`
- The Dockerfile was **not uploaded**. Check `.gcloudignore` for a `Dockerfile*` pattern and remove it — the build step resolves it inside `/workspace`.
- Confirm with `gcloud meta list-files-for-upload`.

### Build succeeds but the container crashes on start, or an asset is missing at runtime
- Suspect `.gcloudignore` excluding a runtime asset. Unanchored patterns there match at **every depth**, so `*.md` / `*.json` / `*.sql` strip nested asset files as well as root ones.
- This failure is silent at build time. Compare `gcloud meta list-files-for-upload` against the asset directories the code globs.

### Build fails with pip install error
- Check if `blink-utils-*` packages are in requirements but Artifact Registry is not configured
- Verify the token substitution is working in cloudbuild.yaml

### Service deploys but returns 502
- Check if the correct `CMD` is used for the app pattern
- Verify the function/app name matches what's in `main.py`
- Check Cloud Run logs for startup errors

### Environment variable not found
- Ensure all `os.environ.get()` / `os.getenv()` calls have corresponding `--set-env-vars` entries
- Check for typos in variable names between code and deployment script
