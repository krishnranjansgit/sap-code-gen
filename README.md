# SAP Code Generator

External Jira Cloud / Confluence requirements refinement and SAP ABAP
Cloud code generation, with separate requirement and code conversations.

## Hosting decision and status

The planned hosted experience uses **Streamlit Community Cloud**, following
QBV's Streamlit UI hosting approach. QBV's Cloud Run embedding service is a
separate backend; it is not needed for this application. Community Cloud runs
the Python app from GitHub, not this repository's Docker image.

This is a deployment plan, not a completed deployment. No Community Cloud app
or shareable URL has been created or verified. Do not create a Google Cloud
project, link billing, or deploy Cloud Run for this plan. Docker remains an
optional local/self-hosted alternative.

Community Cloud hosting is free, subject to its current resource and sharing
limits. This does **not** make model APIs or Atlassian subscriptions free.
For the strict no-billing goal, use an API project/model with a verified free
tier and no paid billing enabled; stop if the provider requires paid access.
Do not automatically upgrade tiers or switch to a paid model when quota runs
out. Verify provider terms and quotas in the provider console before launch.

## Community Cloud deployment plan

### 1. Confirm access and prerequisites

- Use the repository [krishnranjansgit/sap-code-gen](https://github.com/krishnranjansgit/sap-code-gen),
   branch `main`, entrypoint `app.py`, and the root `requirements.txt`.
- Sign in at [Streamlit Community Cloud](https://share.streamlit.io/) with
   GitHub access to that repository. Switch to the `krishnranjansgit` workspace.
- Start with **private sharing** and invited viewers. Viewers may need to sign
   in through Streamlit, but must not supply Jira, Confluence or model API keys.
- Community Cloud currently allows only one private app at a time. If QBV
   already occupies that allowance in your account/workspace, resolve the
   limitation before launch. Do not delete QBV, change its privacy, create an
   account to bypass limits, or make this app public automatically.
- Apps deployed from public repositories default to public. Confirm the actual
   Sharing setting rather than treating repository access as app authorization.
- Keep only approved public/synthetic requirements in this demonstration.
   Restrict GitHub collaborator access: developers can manage the app and secrets.

### 2. Launch the model-only workflow first

The first release supports pasted requirements, imported specifications,
role-based refinement, explicit approval, code generation and downloads.
It needs no Atlassian connector, SAP connection, database, GPU or separate
Google Cloud backend. Existing model SDK dependencies are in `requirements.txt`.

Before deployment, run:

```sh
python3 -m unittest test_demo_backend -v
git diff --check
git status --short
git ls-files -- .env '*/.env' .streamlit/secrets.toml
```

The last command must not list actual credential files. Review intended changes
before committing/pushing; do not force-add ignored files. Local mocks passing
does not establish cloud startup, network access or live model compatibility.

### 3. Configure Community Cloud secrets

Use **Advanced settings > Secrets** during deployment and **App settings >
Secrets** afterward. Enter real credentials directly in that console, never in
chat, GitHub, Docker build arguments, screenshots or application logs.
The following is a placeholder template, not usable credentials:

```toml
SAP_CODEGEN_SHARED_MODE = "true"
SAP_CODEGEN_LLM_PROVIDER = "Google Gemini"
SAP_CODEGEN_LLM_MODEL = "YOUR_ENABLED_FREE_TIER_MODEL"
SAP_CODEGEN_LLM_API_KEY = "REPLACE_ONLY_IN_STREAMLIT_SECRET_SETTINGS"
SAP_CODEGEN_REQUESTS_PER_HOUR = "15"
SAP_CODEGEN_ALLOWED_TICKETS = ""
SAP_CODEGEN_ALLOWED_PAGES = ""
ARTIFACT_DIR = "/tmp/sap-artifacts"
```

Keep these values as **root-level TOML strings**, without a `[section]` header.
Streamlit exposes root-level secrets as environment variables, which the
existing shared-mode backend reads. Sections are not exported that way. Shared
mode ignores visitor-supplied connection settings, hides credential fields,
and blocks publishing in the UI and backend. No legacy `.env` is read.

Other supported provider names are `Anthropic`, `OpenAI`, and `Azure OpenAI`;
Azure also needs root-level `SAP_CODEGEN_LLM_ENDPOINT`. Provider support is not
a promise of free API access. Use a model actually available to your API key;
a ChatGPT/web subscription or an example model name does not grant API quota.

For the initial deployment, omit the API key until private sharing is confirmed.
Set the shared-mode flag immediately so the unconfigured app does not request
visitor credentials. After access is restricted, add the owner key and select
the verified model. A missing server key should leave generation unavailable.

### 4. Deploy and restrict sharing

1. In Community Cloud, select **Create app**, then the existing GitHub app.
2. Enter `krishnranjansgit/sap-code-gen`, `main`, and `app.py`.
3. In **Advanced settings**, select Python **3.13** to match the Docker target
    and enter the non-sensitive shared-mode settings from the previous step.
    The existing local tests were run on Python 3.14; validate Python 3.13
    dependency installation and workflow behavior before treating it as tested.
4. Deploy and inspect owner-only build/startup logs. Community Cloud installs
    Python dependencies; it does not execute this project's Dockerfile.
5. In **App settings > Sharing**, select **Only specific people can view this
    app** and invite approved email addresses. Resolve the private-app allowance
    first if this option is unavailable. Do not add an owner API key to a public
    deployment while private access remains unresolved.
6. Add the owner API key in Secrets, save, and reboot if the configuration is
    not picked up. Never log or display secrets to diagnose configuration.
7. Complete the launch checks below, then record the real `.streamlit.app` URL
    here and send it only to invited viewers. Localhost is not a shared URL.

Public sharing is a separate, explicit owner decision, not part of this initial
plan. Public visitors can consume owner quota and view every approved source.
The app has no application-level login or per-user spending limit; Streamlit
private sharing is the access boundary for this release.

### 5. Enable Jira/Confluence only after connector validation

This phase is **pending**, not cloud-ready by assumption. The current launcher
needs `uvx` or `MCP_ATLASSIAN_EXECUTABLE`. Root requirements do not install `uv`
or `mcp-atlassian`; Community Cloud does not inherit Docker's preinstalled
connector. The model-only release avoids this dependency.

Before enabling ticket retrieval, explicitly install and verify the pinned
`mcp-atlassian==0.24.6` connector in the Community Cloud environment. Plan either
installed-executable discovery in the launcher or an explicitly verified
`MCP_ATLASSIAN_EXECUTABLE` path. Do not invent an executable path or assume
Community Cloud provides `uvx`. Add regression tests for the selected launcher
and smoke-test a real read-only subprocess on the hosted runtime. Review cloud
memory, startup time and network requirements before adding dependencies.

Only after that check succeeds, merge these root-level strings into Secrets.
Replace existing allowlist entries rather than duplicating TOML keys:

```toml
SAP_CODEGEN_JIRA_URL = "https://your-demo-site.atlassian.net"
SAP_CODEGEN_JIRA_EMAIL = "demo-account@example.com"
SAP_CODEGEN_JIRA_API_TOKEN = "REPLACE_ONLY_IN_STREAMLIT_SECRET_SETTINGS"
SAP_CODEGEN_CONFLUENCE_URL = "https://your-demo-site.atlassian.net/wiki"
SAP_CODEGEN_CONFLUENCE_EMAIL = "demo-account@example.com"
SAP_CODEGEN_CONFLUENCE_API_TOKEN = "REPLACE_ONLY_IN_STREAMLIT_SECRET_SETTINGS"
SAP_CODEGEN_ALLOWED_TICKETS = "KAN-4,KAN-5"
SAP_CODEGEN_ALLOWED_PAGES = "425985,425986"
```

Use a dedicated least-privilege demo account. Allowlist exact Jira keys and
numeric Confluence IDs, not projects, prefixes or whole spaces. Empty lists
deny access. Unapproved linked pages are not fetched. Approved ticket contents,
comments and link metadata can be shown to viewers and sent to the model, so
review the whole ticket, not just its summary. Publishing remains disabled.

### 6. Launch acceptance checks

- Confirm the app starts with the intended Python version and dependencies.
- Confirm **Shared demo** appears, credential/model widgets are absent, and
   no owner key appears in rendered content, errors, downloads or logs.
- Verify an uninvited browser cannot access the private app. Verify an invited
   viewer can use it without API keys; signing in for access is separate.
- Paste a synthetic requirement, refine as BSA/QA/developer, edit, approve,
   finalize, generate, revise and download both the specification and code ZIP.
- Confirm generation is blocked before approval and approval is invalidated
   after scope or server connection/allowlist changes.
- Open two browser sessions and confirm histories and download links are
   separate. Confirm reset clears only the current session's visible workflow.
- Confirm publishing controls are absent and backend write attempts are denied.
- Confirm model errors are sanitized and the hourly limit is enforced across
   sessions. Use mocks for deliberate quota exhaustion, not billable API calls.
- For phase 5, verify one approved ticket/page read and rejection of an
   unapproved ticket, explicit page, and automatically linked page.
- Verify restart/reconnect behavior and provider quota before sending invites.
   Record live checks and the deployed URL; do not label pending checks as passed.

### 7. Operate, update and troubleshoot

The hourly model cap is per process, shared by all viewers, and resets on
restart. It counts failed attempts, does not limit Atlassian retrieval, and
is not a durable billing cutoff. Keep provider-side free-tier limits and
private sharing; do not enable paid billing to resolve a quota error.

Community Cloud may throttle resources and hibernates apps after inactivity
(currently 12 hours). Expect cold starts. Sessions, approvals and local output
are not durable: download work before leaving. A reboot or redeployment can
lose them. Reset clears links but does not remove previously written files.
Monitor output volume and reboot between bounded demo periods as needed.
Durable storage, retention, audit and stronger quotas are future work, not
features of this plan.

Use **Manage app** for owner-only logs, Secrets, Sharing and reboot controls.
If credential fields appear, check the root-level shared-mode string and
reboot; do not enter owner keys into visitor widgets. If generation is blocked,
check key/model access and free quota in the provider console. HTTP 429/503
does not prove a bad key; check quota/capacity and retry later. If reads fail,
check connector installation, allowlists and read permissions without
printing tokens. If resource limits are exceeded, reduce workload or disable
optional retrieval rather than silently moving to paid infrastructure.

Push reviewed code changes to `main` to update the deployed app; dependency
changes trigger reinstallation. For a regression, restore a reviewed working
commit through normal Git workflow, or disable the app/remove viewer access.
Rotate compromised keys in the provider and update Streamlit Secrets. Do not
delete or change QBV or unrelated Google Cloud resources as part of this rollout.

Official references, checked during planning on 2026-11-22:

- [Deploy an app](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)
- [Secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management)
- [Root-level secrets and environment variables](https://docs.streamlit.io/develop/concepts/connections/secrets-management)
- [Private/public sharing and private-app limit](https://docs.streamlit.io/deploy/streamlit-community-cloud/share-your-app)
- [Resources, updates and hibernation](https://docs.streamlit.io/deploy/streamlit-community-cloud/manage-your-app)

## Run locally

Use Python 3.13+ in a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
streamlit run app.py --server.address 127.0.0.1 --server.port 8502
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) for `uvx`.
The app launches `mcp-atlassian==0.24.6` in a temporary directory; the first
local request downloads connector dependencies. The Docker image instead
installs a dedicated connector environment at build time.

## Requirements workflow

For a shared link with no visitor API credentials, enable server-managed shared
mode using the [Community Cloud plan](#community-cloud-deployment-plan).
For Docker/Cloud Run instead, see [DEPLOYMENT.md](DEPLOYMENT.md#shared-link-without-visitor-api-credentials).
The owner configures the model once; credential fields and publishing are hidden.
Jira/Confluence reads require exact owner-configured allowlists. Personal mode
below remains the default.

1. Enter your individual model API key and model/deployment name in the
   sidebar. Anthropic, OpenAI, Azure OpenAI and Google Gemini are supported. Azure also needs
   its resource endpoint; API version is `2024-10-21`. Web subscriptions do
   not guarantee API access or quota. The test button consumes API quota and may be billable.
   For Google, select **Google Gemini**, enter a key from
   [Google AI Studio](https://aistudio.google.com/api-keys), and a text model
   such as `gemini-3.5-flash-lite`. Requests use Google's fixed OpenAI-compatible
   endpoint through the existing OpenAI SDK; no additional dependency is needed.
   Check [current pricing](https://aistudio.google.com/docs/pricing) and your
   project's model access and quotas. Free-tier content may be used to improve
   Google's products; submit only synthetic/demo data under those terms.
2. In **Requirements**, choose Jira/wiki or paste a raw requirement. Jira/wiki
   needs site URLs, account emails and ordinary Atlassian Cloud API tokens
   supported by site-based authentication. Use a Confluence base URL ending
   in `/wiki`, a ticket such as `KAN-4`, and optionally a published page URL
   or numeric ID. Linked design pages are followed when no page is specified.
3. **Fetch & summarize** produces a sectioned specification. Review as BSA /
   Product Manager, QA or Developer, and refine it in the requirement chat.
   The role focus, requirements persona, code-generation persona and section
   template are exact snapshots from `sap-ai-codegen-platform-personal`.
   Separate external-cloud policies constrain those prompts to this app's
   actual capabilities; the reference repository is not a runtime dependency.
4. Edit the complete specification directly, or import a UTF-8 `.md`/`.txt`
   specification up to 100 KB. Explicitly approve and **Finalize requirement**.
   Generation uses the actual finalized editor text, not the original ticket.
   Manual edits, refinement, imports, source/account changes and approval
   withdrawal invalidate previously approved code and saved-file links.
5. Optionally publish the finalized spec as a Jira comment, replace a Jira
   description, create a Confluence page or update one. Enter a separate
   destination and explicitly authorize the write. Updating replaces content;
   changing document/target resets confirmation. Generation never has write
   tools. Verify the destination before retrying a timed-out publication.
6. In **Code generation**, generate, review and revise complete code files
   using its independent conversation. Download a ZIP and the finalized spec.

Pasted/imported specifications need only model settings; publishing still
requires configured Atlassian credentials with destination write permissions.
No local filesystem/repository picker or Git/SAP deployment control is exposed.

## Connections and data

In personal mode, credentials are masked and held only in the server's Streamlit session, not
written to `.env` or configuration files. Clearing connection settings removes
credentials, context and saved-file links, not files already on disk. Each
browser session has a separate random artifact directory. Model requests
contain requirements and conversation text, not the connection settings.
Use only public/synthetic material authorized for your selected provider.

Shared mode reads owner-managed credentials from server environment variables,
not visitor widgets. Conversations and artifacts remain separate per browser
session. All visitors consume the owner's model quota; an instance-wide hourly
limit defaults to 30 attempts. This does not replace authentication or durable
abuse controls. No shared history or credential browser is exposed.

The app does not connect to SAP and requires no SAP endpoint or access token.
Download generated files and import them into your SAP system manually.
No ABAP source grounding, syntax check, ATC, activation, execution or deployment
is performed; verify those separately in Eclipse ADT after import.
Classic RFC/ALV and unreleased-table assumptions are excluded from generation.

Outputs are versioned under `generated/<session-id>/<ticket-or-session>/` by
default, or under `ARTIFACT_DIR`. Sessions and local container files are not
durable; download your work. Legacy SAP connection, abapGit export and local
credential-setup utilities have been removed. No `.env` file is required.

## Docker and Google Cloud

These are alternatives, not the selected free-hosting plan. They do not provide
a guaranteed no-billing deployment; do not provision them under that constraint.

See [DEPLOYMENT.md](DEPLOYMENT.md) for non-root Docker packaging, private
Cloud Run commands, authenticated external access and WebSocket/session
limitations. Authentication, quotas, durable per-user storage and retention
are required before a production multi-user launch.

## Tests

```sh
python3 -m unittest test_demo_backend -v
```

Tests mock external providers and MCP calls. Passing tests does not establish
live credential access or generated SAP object activation.

## Repository contents

- `app.py`: Streamlit requirements, approval, code generation and downloads.
- `demo_backend.py`: session-scoped Atlassian MCP and model API calls.
- `prompts.py`: requirements and code-generation prompts.
- `test_demo_backend.py`: mocked backend and Streamlit workflow regressions.
- `Dockerfile`, `.dockerignore`, `.gcloudignore`, `DEPLOYMENT.md`: deployment packaging.

Private connection files, generated downloads, logs and local dependencies are
ignored by Git. Before publishing, review `git status --short` and the staged
diff for secrets. Ignore rules do not remove secrets from existing Git history;
rotate any previously committed credentials and address that history separately.
