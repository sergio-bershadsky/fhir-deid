# Cloudflare Pages Deployment Guide

## Quick Start

### Option 1: GitHub Actions (Recommended)

Automatic deployment on every push to `main` branch.

**Setup:**

1. **Create Cloudflare API Token**
   - Go to [Cloudflare Dashboard](https://dash.cloudflare.com/profile/api-tokens)
   - Click "Create Token"
   - Use template "Edit Cloudflare Workers" or create custom with:
     - Account: Cloudflare Pages: Edit
     - Zone: (not required for Pages)
   - Copy the token

2. **Get Account ID**
   - Go to any domain in Cloudflare dashboard
   - Copy "Account ID" from the right sidebar

3. **Add GitHub Secrets**
   - Go to your GitHub repo → Settings → Secrets and variables → Actions
   - Add these secrets:
     ```
     CLOUDFLARE_API_TOKEN = <your-api-token>
     CLOUDFLARE_ACCOUNT_ID = <your-account-id>
     ```

4. **Create Cloudflare Pages Project**
   - Go to [Cloudflare Pages](https://dash.cloudflare.com/?to=/:account/pages)
   - Click "Create a project" → "Direct Upload"
   - Name it `xmas2025-docs`
   - This creates the project that GitHub Actions will deploy to

5. **Push to Deploy**
   ```bash
   git add .
   git commit -m "Deploy docs"
   git push origin main
   ```

**Features:**
- Auto-deploys on push to `main`
- Preview deployments on pull requests
- Build logs in GitHub Actions

---

### Option 2: Cloudflare Dashboard (Direct Git Integration)

Let Cloudflare build and deploy automatically.

1. **Connect Repository**
   - Go to [Cloudflare Pages](https://dash.cloudflare.com/?to=/:account/pages)
   - Click "Create a project" → "Connect to Git"
   - Authorize GitHub and select your repository

2. **Configure Build Settings**
   ```
   Project name:        xmas2025-docs
   Production branch:   main
   Framework preset:    None
   Build command:       npm run build
   Build output:        .vitepress/dist
   Root directory:      docs
   ```

3. **Environment Variables**
   ```
   NODE_VERSION = 20
   ```

4. **Deploy**
   - Click "Save and Deploy"
   - Future pushes auto-deploy

---

## Custom Domain

1. Go to Cloudflare Pages → your project → Custom domains
2. Click "Set up a custom domain"
3. Enter your domain (e.g., `docs.example.com`)
4. If domain is on Cloudflare: DNS auto-configured
5. If external domain: Add the CNAME record shown

## Build Configuration

| Setting | Value |
|---------|-------|
| Framework | VitePress |
| Build command | `npm run build` |
| Output directory | `.vitepress/dist` |
| Root directory | `docs` |
| Node.js version | 20 |

## Project Files

```
docs/
├── .nvmrc              # Node version
├── public/
│   ├── _headers        # HTTP headers (security, caching)
│   └── _redirects      # URL redirects
└── DEPLOYMENT.md       # This file

.github/
└── workflows/
    └── deploy-docs.yml # GitHub Actions workflow
```

## Troubleshooting

### Build fails with dependency errors
```bash
cd docs
rm -rf node_modules package-lock.json
npm install
npm run build
```

### Mermaid diagrams not rendering
- Ensure `vitepress-plugin-mermaid` is in dependencies
- Check for duplicate node IDs in diagrams

### Pages not updating after push
- Check GitHub Actions logs for errors
- Verify Cloudflare API token has correct permissions
- Check Cloudflare Pages deployment logs

### Custom domain SSL issues
- Wait up to 24 hours for certificate provisioning
- Verify DNS records are correct
- Check "SSL/TLS" settings in Cloudflare

## Manual Deploy (Emergency)

If GitHub Actions fails, deploy manually:

```bash
cd docs
npm install
npm run build

# Then upload .vitepress/dist folder manually:
# Cloudflare Pages → Project → Upload assets
```
