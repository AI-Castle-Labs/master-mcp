# Master MCP Website

Modern, responsive landing page for Master MCP built with Next.js 14 and Tailwind CSS.

## Features

- ⚡ Next.js 14 with App Router
- 🎨 Tailwind CSS for styling
- 🌙 Dark mode support
- 📱 Fully responsive design
- ♿ Accessibility compliant (WCAG 2.1)
- 🚀 Optimized for Vercel deployment
- 🧪 Jest & React Testing Library for testing
- 📊 80%+ test coverage

## Getting Started

### Prerequisites

- Node.js 18+
- npm or yarn

### Installation

```bash
# Install dependencies
npm install

# Run development server
npm run dev

# Build for production
npm run build

# Start production server
npm start
```

Open [http://localhost:3000](http://localhost:3000) to view the website.

## Testing

```bash
# Run tests
npm test

# Run tests in watch mode
npm run test:watch

# Generate coverage report
npm run test:coverage
```

## Deployment

### Deploy to Vercel

The easiest way to deploy this Next.js app is with [Vercel](https://vercel.com):

1. Push your code to GitHub
2. Import the repository in Vercel
3. Vercel will automatically detect Next.js and deploy

Or use the Vercel CLI:

```bash
npm install -g vercel
vercel
```

## Project Structure

```
website/
├── app/
│   ├── layout.tsx        # Root layout with metadata
│   ├── page.tsx          # Landing page
│   └── globals.css       # Global styles
├── components/
│   ├── Navigation.tsx    # Navigation bar
│   ├── Hero.tsx          # Hero section
│   ├── Features.tsx      # Features grid
│   ├── Architecture.tsx  # Architecture diagram
│   ├── Installation.tsx  # Installation guide
│   └── Footer.tsx        # Footer
├── __tests__/
│   └── components/       # Component tests
├── public/               # Static assets
└── package.json
```

## Customization

### Update GitHub Links

Replace `https://github.com/yourusername/master-mcp` with your actual GitHub repository URL in:

- `components/Navigation.tsx`
- `components/Hero.tsx`
- `components/Installation.tsx`
- `components/Footer.tsx`

### Styling

The design system is defined in `tailwind.config.ts`. Customize colors, fonts, and other design tokens there.

### Content

All content is located in the component files. Update the text, features, and installation steps as needed.

## License

Same as Master MCP project.
