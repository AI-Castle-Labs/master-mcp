import { render, screen } from '@testing-library/react';
import Navigation from '@/components/Navigation';

describe('Navigation Component', () => {
  it('renders the logo/brand name', () => {
    render(<Navigation />);
    expect(screen.getByText(/master mcp/i)).toBeInTheDocument();
  });

  it('displays navigation links', () => {
    render(<Navigation />);
    expect(screen.getByRole('link', { name: /features/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /installation/i })).toBeInTheDocument();
  });

  it('renders GitHub link', () => {
    render(<Navigation />);
    const githubLink = screen.getAllByRole('link').find(link =>
      link.getAttribute('href')?.includes('github')
    );
    expect(githubLink).toBeInTheDocument();
  });
});
