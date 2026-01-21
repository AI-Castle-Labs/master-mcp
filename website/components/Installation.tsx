'use client';

import { Copy, Check, Github, Terminal } from 'lucide-react';
import { useState } from 'react';

const installSteps = [
  {
    title: 'Clone the Repository',
    code: 'git clone https://github.com/ashcastelinocs124/master-mcp.git\ncd master-mcp',
  },
  {
    title: 'Install Dependencies',
    code: 'pip install -r requirements.txt',
  },
  {
    title: 'Run the CLI',
    code: 'python src/cli.py',
  },
];

function CodeBlock({ code }: { code: string }) {
  const [copied, setCopied] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(code);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="relative">
      <pre className="code-block">
        <code>{code}</code>
      </pre>
      <button
        onClick={handleCopy}
        className="absolute top-2 right-2 p-2 rounded-lg bg-gray-800 hover:bg-gray-700 transition-colors"
        aria-label="Copy code"
      >
        {copied ? (
          <Check className="w-4 h-4 text-green-400" />
        ) : (
          <Copy className="w-4 h-4 text-gray-400" />
        )}
      </button>
    </div>
  );
}

export default function Installation() {
  return (
    <section id="installation" className="section-padding bg-gray-50 dark:bg-dark-card/30">
      <div className="container-custom">
        {/* Section header */}
        <div className="text-center mb-16">
          <h2 className="text-4xl sm:text-5xl font-bold mb-4">
            Installation
          </h2>
          <p className="text-xl text-gray-600 dark:text-gray-300 max-w-2xl mx-auto">
            Get started with Master MCP in minutes
          </p>
        </div>

        <div className="max-w-4xl mx-auto">
          {/* Quick Start */}
          <div className="mb-12">
            <div className="flex items-center space-x-2 mb-6">
              <Terminal className="w-6 h-6 text-primary-600 dark:text-primary-400" />
              <h3 className="text-2xl font-bold">Quick Start</h3>
            </div>

            <div className="space-y-6">
              {installSteps.map((step, index) => (
                <div key={step.title}>
                  <h4 className="text-lg font-semibold mb-3">
                    {index + 1}. {step.title}
                  </h4>
                  <CodeBlock code={step.code} />
                </div>
              ))}
            </div>
          </div>

          {/* Optional: AI Routing Setup */}
          <div className="card mb-12">
            <h3 className="text-xl font-bold mb-4">Optional: AI-Powered Routing</h3>
            <p className="text-gray-600 dark:text-gray-400 mb-4">
              Master MCP works out-of-the-box with rule-based routing. For enhanced AI-powered routing, set an API key:
            </p>
            <CodeBlock code="# OpenAI (default)\nexport OPENAI_API_KEY=your_key_here\n\n# Or use Anthropic\nexport ANTHROPIC_API_KEY=your_key_here\nexport MASTER_MCP_AI_PROVIDER=anthropic" />
          </div>

          {/* Cursor Integration */}
          <div className="card bg-gradient-to-r from-primary-50 to-blue-50 dark:from-primary-950/30 dark:to-blue-950/30 border-primary-200 dark:border-primary-800">
            <h3 className="text-xl font-bold mb-4">Cursor IDE Integration</h3>
            <p className="text-gray-600 dark:text-gray-400 mb-4">
              Use Master MCP directly in Cursor with the <code className="px-2 py-1 bg-gray-900 dark:bg-black rounded text-sm text-gray-100">@master-mcp</code> command:
            </p>
            <div className="space-y-2 text-sm">
              <div className="flex items-start space-x-2">
                <span className="text-primary-600 dark:text-primary-400">→</span>
                <code className="text-gray-700 dark:text-gray-300">@master-mcp query_mcp "What model should I use?"</code>
              </div>
              <div className="flex items-start space-x-2">
                <span className="text-primary-600 dark:text-primary-400">→</span>
                <code className="text-gray-700 dark:text-gray-300">@master-mcp list_mcps</code>
              </div>
            </div>
          </div>

          {/* GitHub CTA */}
          <div className="text-center mt-12">
            <a
              href="https://github.com/ashcastelinocs124/master-mcp"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-primary inline-flex items-center space-x-2"
            >
              <Github className="w-5 h-5" />
              <span>View on GitHub</span>
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
