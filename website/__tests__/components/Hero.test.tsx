import { render, screen } from '@testing-library/react';
import Hero from '@/components/Hero';

describe('Hero Component', () => {
  it('renders the main heading', () => {
    render(<Hero />);
    expect(screen.getByRole('heading', { level: 1 })).toBeInTheDocument();
  });

  it('displays the product tagline', () => {
    render(<Hero />);
    expect(screen.getByText(/intelligent multi-mcp orchestration/i)).toBeInTheDocument();
  });

  it('renders primary CTA button', () => {
    render(<Hero />);
    const getStartedButton = screen.getByRole('link', { name: /get started/i });
    expect(getStartedButton).toBeInTheDocument();
    expect(getStartedButton).toHaveAttribute('href', '#installation');
  });

  it('renders secondary CTA button', () => {
    render(<Hero />);
    const viewDocsButton = screen.getByRole('link', { name: /documentation/i });
    expect(viewDocsButton).toBeInTheDocument();
  });

  it('displays feature highlights', () => {
    render(<Hero />);
    expect(screen.getByText(/ai-powered routing/i)).toBeInTheDocument();
    expect(screen.getByText(/multi-mcp connection/i)).toBeInTheDocument();
  });
});
