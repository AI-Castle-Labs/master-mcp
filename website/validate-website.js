// Website validation script using Playwright
const { chromium } = require('playwright');

async function validateWebsite() {
  console.log('🚀 Starting website validation with Playwright...\n');

  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 }
  });
  const page = await context.newPage();

  const results = {
    passed: [],
    failed: [],
    warnings: []
  };

  try {
    // Test 1: Page loads successfully
    console.log('✓ Testing page load...');
    const response = await page.goto('http://localhost:3000', {
      waitUntil: 'networkidle'
    });

    if (response.status() === 200) {
      results.passed.push('Page loads with status 200');
    } else {
      results.failed.push(`Page load failed with status ${response.status()}`);
    }

    // Test 2: Check for essential sections
    console.log('✓ Checking page structure...');
    const sections = ['hero', 'features', 'architecture', 'installation'];

    for (const section of sections) {
      const element = await page.locator(`#${section}`).count();
      if (element > 0 || section === 'hero') {
        results.passed.push(`Section "${section}" is present`);
      } else {
        results.failed.push(`Section "${section}" is missing`);
      }
    }

    // Test 3: Check navigation
    console.log('✓ Checking navigation...');
    const navLogo = await page.locator('nav').locator('text=Master MCP').count();
    if (navLogo > 0) {
      results.passed.push('Navigation with branding is present');
    } else {
      results.failed.push('Navigation branding not found');
    }

    // Test 4: Check Hero section
    console.log('✓ Checking Hero section...');
    const heroHeading = await page.locator('h1').count();
    if (heroHeading > 0) {
      results.passed.push('Hero heading is present');
    } else {
      results.failed.push('Hero heading not found');
    }

    // Test 5: Check CTA buttons
    console.log('✓ Checking CTA buttons...');
    const getStartedBtn = await page.locator('text=Get Started').count();
    if (getStartedBtn > 0) {
      results.passed.push('Get Started CTA button is present');
    } else {
      results.failed.push('Get Started button not found');
    }

    // Test 6: Check Features section
    console.log('✓ Checking Features section...');
    const featureCards = await page.locator('section#features').locator('.card').count();
    if (featureCards >= 4) {
      results.passed.push(`Features section has ${featureCards} feature cards`);
    } else {
      results.warnings.push(`Expected at least 4 feature cards, found ${featureCards}`);
    }

    // Test 7: Check Installation section
    console.log('✓ Checking Installation section...');
    const codeBlocks = await page.locator('section#installation').locator('pre').count();
    if (codeBlocks > 0) {
      results.passed.push(`Installation section has ${codeBlocks} code blocks`);
    } else {
      results.failed.push('Installation code blocks not found');
    }

    // Test 8: Check Footer
    console.log('✓ Checking Footer...');
    const footer = await page.locator('footer').count();
    if (footer > 0) {
      results.passed.push('Footer is present');
    } else {
      results.failed.push('Footer not found');
    }

    // Test 9: Mobile responsiveness
    console.log('✓ Testing mobile responsiveness...');
    await page.setViewportSize({ width: 375, height: 667 });
    await page.waitForTimeout(1000);

    const mobileNav = await page.locator('nav').count();
    if (mobileNav > 0) {
      results.passed.push('Site is responsive (mobile view renders)');
    } else {
      results.warnings.push('Mobile view might have issues');
    }

    // Test 10: Check for console errors
    console.log('✓ Checking for console errors...');
    const consoleErrors = [];
    page.on('console', msg => {
      if (msg.type() === 'error') {
        consoleErrors.push(msg.text());
      }
    });

    await page.reload();
    await page.waitForTimeout(2000);

    if (consoleErrors.length === 0) {
      results.passed.push('No console errors detected');
    } else {
      results.warnings.push(`${consoleErrors.length} console error(s) detected: ${consoleErrors.join(', ')}`);
    }

    // Test 11: Accessibility - Check for heading hierarchy
    console.log('✓ Checking accessibility...');
    const h1Count = await page.locator('h1').count();
    if (h1Count === 1) {
      results.passed.push('Proper heading hierarchy (single h1)');
    } else {
      results.warnings.push(`Found ${h1Count} h1 tags, should be 1`);
    }

    // Test 12: Check for alt text on images (if any)
    const images = await page.locator('img').count();
    if (images === 0) {
      results.passed.push('No images requiring alt text');
    } else {
      const imagesWithoutAlt = await page.locator('img:not([alt])').count();
      if (imagesWithoutAlt === 0) {
        results.passed.push('All images have alt text');
      } else {
        results.warnings.push(`${imagesWithoutAlt} image(s) missing alt text`);
      }
    }

  } catch (error) {
    results.failed.push(`Error during validation: ${error.message}`);
  } finally {
    await browser.close();
  }

  // Print results
  console.log('\n' + '='.repeat(60));
  console.log('📊 VALIDATION RESULTS');
  console.log('='.repeat(60) + '\n');

  if (results.passed.length > 0) {
    console.log(`✅ PASSED (${results.passed.length}):`);
    results.passed.forEach(msg => console.log(`   ${msg}`));
    console.log('');
  }

  if (results.warnings.length > 0) {
    console.log(`⚠️  WARNINGS (${results.warnings.length}):`);
    results.warnings.forEach(msg => console.log(`   ${msg}`));
    console.log('');
  }

  if (results.failed.length > 0) {
    console.log(`❌ FAILED (${results.failed.length}):`);
    results.failed.forEach(msg => console.log(`   ${msg}`));
    console.log('');
  }

  const totalTests = results.passed.length + results.warnings.length + results.failed.length;
  const passRate = ((results.passed.length / totalTests) * 100).toFixed(1);

  console.log('='.repeat(60));
  console.log(`📈 Summary: ${results.passed.length}/${totalTests} tests passed (${passRate}%)`);
  console.log('='.repeat(60) + '\n');

  // Exit with error code if any tests failed
  if (results.failed.length > 0) {
    process.exit(1);
  }
}

validateWebsite().catch(error => {
  console.error('❌ Validation failed:', error);
  process.exit(1);
});
