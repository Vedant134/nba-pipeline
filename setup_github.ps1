# setup_github.ps1 — Run once to push this project to a new GitHub repository.
# Prerequisites: git and GitHub CLI (gh) must be installed and authenticated.
# Usage: .\setup_github.ps1

$ErrorActionPreference = "Stop"

function Check-ExitCode {
    param([string]$Step)
    if (-not $?) {
        Write-Error "Step failed: $Step. Aborting."
        exit 1
    }
}

# ── 1. Verify gh CLI is available ────────────────────────────────────────────
Write-Host "Checking for GitHub CLI (gh)..." -ForegroundColor Cyan
try {
    $ghVersion = gh --version 2>&1
    Write-Host "Found: $($ghVersion | Select-Object -First 1)" -ForegroundColor Green
} catch {
    Write-Error "GitHub CLI (gh) not found. Install from https://cli.github.com/ and run 'gh auth login' first."
    exit 1
}

# ── 2. Verify gh is authenticated ────────────────────────────────────────────
Write-Host "Verifying GitHub authentication..." -ForegroundColor Cyan
gh auth status 2>&1 | Out-Null
if (-not $?) {
    Write-Error "Not authenticated with GitHub CLI. Run 'gh auth login' first."
    exit 1
}
Write-Host "Authenticated." -ForegroundColor Green

# ── 3. Initialise git repo if not already one ────────────────────────────────
Write-Host "Initialising git repository..." -ForegroundColor Cyan
if (-not (Test-Path ".git")) {
    git init
    Check-ExitCode "git init"
    Write-Host "Git repository initialised." -ForegroundColor Green
} else {
    Write-Host "Git repository already initialised." -ForegroundColor Yellow
}

# ── 4. Stage all files (respects .gitignore) ─────────────────────────────────
Write-Host "Staging files..." -ForegroundColor Cyan
git add .
Check-ExitCode "git add"

# Check there is actually something to commit
$staged = git diff --cached --name-only
if (-not $staged) {
    Write-Host "Nothing to commit — repository may already be up to date." -ForegroundColor Yellow
} else {
    # ── 5. Initial commit ────────────────────────────────────────────────────
    Write-Host "Creating initial commit..." -ForegroundColor Cyan
    git commit -m "Initial commit: NBA pipeline ELT on GCP"
    Check-ExitCode "git commit"
    Write-Host "Commit created." -ForegroundColor Green
}

# ── 6. Create GitHub repo and push ───────────────────────────────────────────
Write-Host "Creating GitHub repository 'nba-pipeline' and pushing..." -ForegroundColor Cyan

# Check whether origin remote already exists
$remotes = git remote 2>&1
if ($remotes -match "origin") {
    Write-Host "Remote 'origin' already exists. Pushing to existing remote..." -ForegroundColor Yellow
    git push -u origin HEAD
    Check-ExitCode "git push"
} else {
    gh repo create nba-pipeline --public --source=. --remote=origin --push
    Check-ExitCode "gh repo create"
}

# ── 7. Print success message ──────────────────────────────────────────────────
Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host " Success! Your repo is live on GitHub." -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green

$repoUrl = gh repo view --json url -q ".url" 2>&1
if ($repoUrl -match "https://") {
    Write-Host " URL: $repoUrl" -ForegroundColor Cyan
} else {
    Write-Host " Visit: https://github.com/$(gh api user -q '.login')/nba-pipeline" -ForegroundColor Cyan
}
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  - Add secrets to GitHub: Settings -> Secrets -> Actions" -ForegroundColor Yellow
Write-Host "  - Keep .env and gcp-key.json local only (they are in .gitignore)" -ForegroundColor Yellow
