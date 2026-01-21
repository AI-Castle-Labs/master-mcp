import { render, screen } from '@testing-library/react';
import Footer from '@/components/Footer';

describe('Footer Component', () => {
  it('displays copyright information', () => {
    render(<Footer />);
    const currentYear = new Date().getFullYear();
    expect(screen.getByText(new RegExp(`${currentYear}`, 'i'))).toBeInTheDocument();
  });

  it('renders footer links', () => {
    render(<Footer />);
    const githubLinks = screen.getAllByRole('link', { name: /github/i });
    expect(githubLinks.length).toBeGreaterThan(0);
  });

  it('shows Master MCP branding', () => {
    render(<Footer />);
    const brandingElements = screen.getAllByText(/master mcp/i);
    expect(brandingElements.length).toBeGreaterThan(0);
  });
});
