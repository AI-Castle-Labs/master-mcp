# Deployment Guide for Master MCP Website

## Quick Deployment to Vercel

### 1. Prerequisites
- GitHub account
- Vercel account (free tier works)
- Git repository pushed to GitHub

### 2. Deploy in 3 Steps

#### Step 1: Push to GitHub
```bash
cd /Users/ash/personal/master-mcp
git add website/
git commit -m "Add Master MCP website"
git push origin main
```

#### Step 2: Import to Vercel
1. Go to [vercel.com](https://vercel.com)
2. Click "Add New Project"
3. Import your `master-mcp` repository
4. Set **Root Directory** to `website`
5. Vercel will auto-detect Next.js configuration
6. Click "Deploy"

#### Step 3: Configure Domain (Optional)
1. Go to your project settings in Vercel
2. Navigate to "Domains"
3. Add your custom domain
4. Follow DNS configuration instructions

## Before Deployment Checklist

### Critical (Must Fix)
- [ ] Update GitHub URLs: Replace all instances of `https://github.com/yourusername/master-mcp` with your actual repository URL
  - Files to update:
    - `components/Navigation.tsx` (line 31)
    - `components/Hero.tsx` (line 39)
    - `components/Installation.tsx` (lines 9, 114)
    - `components/Footer.tsx` (lines 26, 35, 73, 78, 83)

### Recommended (Should Fix)
- [ ] Implement mobile menu functionality in `Navigation.tsx`
- [ ] Add dark mode toggle (currently hard-coded to dark mode)
- [ ] Create Privacy Policy and Terms of Service pages or remove footer links
- [ ] Set up ESLint configuration

## Environment Variables

While not required for the current implementation, you may want to set these up for future enhancements:

In Vercel Dashboard → Your Project → Settings → Environment Variables:

```
NEXT_PUBLIC_GITHUB_REPO=https://github.com/YOUR_USERNAME/master-mcp
NEXT_PUBLIC_TWITTER_URL=https://twitter.com/YOUR_USERNAME
```

Then update components to use these:
```tsx
const githubUrl = process.env.NEXT_PUBLIC_GITHUB_REPO;
```

## Build Configuration

The website is already configured for Vercel deployment:

- **Framework**: Next.js 14
- **Build Command**: `npm run build` (auto-detected)
- **Output Directory**: `.next` (auto-detected)
- **Install Command**: `npm install` (auto-detected)
- **Root Directory**: `website`

## Post-Deployment Testing

After deploying, test these features:

### Desktop (Chrome, Firefox, Safari)
- [ ] All sections load correctly
- [ ] Navigation links work (smooth scroll)
- [ ] Copy buttons in Installation section work
- [ ] External links open in new tabs
- [ ] Dark mode displays correctly

### Mobile (iOS Safari, Chrome Mobile)
- [ ] Site is responsive
- [ ] Text is readable
- [ ] Buttons are tappable
- [ ] No horizontal scrolling
- [ ] Mobile menu works (after implementing)

### Accessibility
- [ ] Tab navigation works
- [ ] Links are keyboard accessible
- [ ] Color contrast is sufficient
- [ ] Screen reader compatibility

## Performance Optimization

The website is already optimized with:
- Static site generation (SSG)
- Optimized bundle size (~100 KB)
- Code splitting
- Tailwind CSS purging

### Lighthouse Scores (Expected)
- Performance: 95+
- Accessibility: 90+
- Best Practices: 95+
- SEO: 95+

## Troubleshooting

### Build Fails on Vercel
1. Check Node.js version (should be 18+)
2. Clear build cache in Vercel
3. Verify all dependencies are in `package.json`

### Styles Not Loading
1. Ensure Tailwind CSS is building correctly
2. Check `globals.css` imports in `layout.tsx`
3. Verify PostCSS configuration

### 404 Errors
1. Check `vercel.json` rewrites configuration
2. Ensure all routes are properly defined
3. Verify static files are in `public/` directory

## Monitoring

After deployment, monitor:
- Vercel Analytics (built-in)
- Error logs in Vercel dashboard
- Web Vitals scores
- User feedback

## Custom Domain Setup

### Step 1: Add Domain in Vercel
1. Go to Project Settings → Domains
2. Click "Add"
3. Enter your domain (e.g., `mastermcp.com`)

### Step 2: Configure DNS
Add these records at your DNS provider:

**For root domain (mastermcp.com):**
```
Type: A
Name: @
Value: 76.76.21.21
```

**For www subdomain:**
```
Type: CNAME
Name: www
Value: cname.vercel-dns.com
```

### Step 3: Enable SSL
- Vercel automatically provisions SSL certificates
- Wait 24-48 hours for DNS propagation

## Continuous Deployment

Once connected, Vercel will automatically:
- Deploy on every push to `main` branch
- Create preview deployments for pull requests
- Run build checks before deploying

## Support

If you encounter issues:
1. Check [Vercel Documentation](https://vercel.com/docs)
2. Review [Next.js Documentation](https://nextjs.org/docs)
3. Open an issue in your GitHub repository

## Cost

The website is optimized for Vercel's free tier:
- Unlimited deployments
- Automatic SSL
- Global CDN
- 100GB bandwidth/month (free tier)

**Note**: Most landing pages stay well within free tier limits.
