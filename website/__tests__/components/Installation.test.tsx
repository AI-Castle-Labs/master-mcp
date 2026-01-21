import { render, screen } from '@testing-library/react';
import Installation from '@/components/Installation';

describe('Installation Component', () => {
  it('renders the installation section heading', () => {
    render(<Installation />);
    expect(screen.getByRole('heading', { name: /installation/i })).toBeInTheDocument();
  });

  it('displays pip install command', () => {
    render(<Installation />);
    expect(screen.getByText(/pip install -r requirements.txt/i)).toBeInTheDocument();
  });

  it('shows CLI usage instructions', () => {
    render(<Installation />);
    expect(screen.getByText(/python src\/cli.py/i)).toBeInTheDocument();
  });

  it('displays quick start section', () => {
    render(<Installation />);
    expect(screen.getByText(/quick start/i)).toBeInTheDocument();
  });

  it('shows GitHub repository link', () => {
    render(<Installation />);
    const githubLink = screen.getByRole('link', { name: /view on github/i });
    expect(githubLink).toBeInTheDocument();
  });
});
