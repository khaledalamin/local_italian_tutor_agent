# Phase 32–38 — Product Hardening, QA, Onboarding, Portfolio, Installer

This package freezes feature expansion and adds stability, professional product workflows, and portfolio/demo readiness.

## Phase 32 — Stability, QA, Testing, Product Hardening

Added:

```text
src/italian_agents/app_version.py
src/italian_agents/error_log.py
src/italian_agents/self_test.py
tools/run_smoke_tests.ps1
```

New endpoints:

```text
GET  /app/version
GET  /qa/self-test
GET  /qa/errors
POST /qa/errors/clear
POST /qa/log
```

Use:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_smoke_tests.ps1
```

---

## Phase 33 — Premium Product Look

The frontend now includes:

- version display
- QA status center
- profile/onboarding center
- improved product copy
- more professional launch/dashboard messaging

---

## Phase 34 — Onboarding Wizard

Added:

```text
src/italian_agents/onboarding_store.py
```

New endpoints:

```text
GET  /onboarding
POST /onboarding
POST /onboarding/reset
```

Stores:

```text
outputs/onboarding_profile.json
```

---

## Phase 35 — Multi-user Support Foundation

Added:

```text
src/italian_agents/user_profile_store.py
```

New endpoints:

```text
GET  /profiles
POST /profiles/create
POST /profiles/switch
```

Stores:

```text
outputs/user_profiles.json
```

Note: this is a profile-management foundation. Future work can namespace every data store per profile.

---

## Phase 36 — GitHub-ready Portfolio Version

Added:

```text
src/italian_agents/portfolio_export.py
tools/export_portfolio_package.ps1
```

New endpoints:

```text
GET /portfolio/readme
GET /portfolio/demo-script
```

Use:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\export_portfolio_package.ps1
```

---

## Phase 37 — Demo Video + Screenshots Documentation

The portfolio exporter generates:

```text
outputs/portfolio/PORTFOLIO_README.md
outputs/portfolio/DEMO_SCRIPT.md
```

Recommended demo sequence:

1. Home dashboard
2. Smart Session
3. Knowledge Brain upload
4. Vector Search and Vector Answer
5. Patente Mini Exam
6. Road Sign Trainer
7. Scenario Game
8. Pronunciation Check
9. Charts
10. QA Self-Test and Backup

---

## Phase 38 — Installer / Executable Foundation

Added:

```text
tools/create_installer_package.ps1
```

Use:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\create_installer_package.ps1
```

This creates an installer-ready zip that can later be wrapped with NSIS, Inno Setup, or a custom Windows launcher.

---

# Install

Copy this package into:

```powershell
cd C:\Users\kalee\agent-workspace\projects\italian_agents
```

Then:

```powershell
uv run python -m compileall .\src\italian_agents
```

Run smoke tests:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tools\run_smoke_tests.ps1
```

Start:

```powershell
.\run_secure_tutor.ps1
```

Open:

```text
https://YOUR-IP:8443/app/?v=38
```

Use `?v=38`, not `/v38`.

---

# First test checklist

1. Home loads and shows version.
2. Settings → Onboarding + User Profile → Save Onboarding.
3. Settings → Create Profile.
4. Settings → QA + Portfolio Center → Version.
5. Settings → QA + Portfolio Center → Run Self-Test.
6. Settings → QA + Portfolio Center → Error Log.
7. Settings → QA + Portfolio Center → Create Portfolio README.
8. Settings → QA + Portfolio Center → Create Demo Script.
9. Run smoke tests from PowerShell.
10. Run backup after all checks pass.

---

# Product freeze recommendation

After installing this phase, freeze new features and spend time on:

```text
- testing every flow
- fixing every bug
- writing final documentation
- recording a demo video
- cleaning the GitHub/portfolio version
```
