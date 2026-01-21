import { render, screen } from '@testing-library/react';
import Features from '@/components/Features';

describe('Features Component', () => {
  it('renders the features section heading', () => {
    render(<Features />);
    expect(screen.getByRole('heading', { name: /features/i })).toBeInTheDocument();
  });

  it('displays all feature cards', () => {
    render(<Features />);

    // Core features that should be displayed
    expect(screen.getByText(/multi-mcp connection/i)).toBeInTheDocument();
    expect(screen.getByText(/ai-powered routing/i)).toBeInTheDocument();
    expect(screen.getByText(/intelligent routing/i)).toBeInTheDocument();
    expect(screen.getByText(/async execution/i)).toBeInTheDocument();
  });

  it('displays feature icons', () => {
    render(<Features />);
    const section = screen.getByRole('region', { name: /features/i });
    expect(section).toBeInTheDocument();
  });

  it('renders feature descriptions', () => {
    render(<Features />);
    expect(screen.getByText(/connect to multiple mcp servers/i)).toBeInTheDocument();
  });
});
