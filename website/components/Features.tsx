'use client';

import { Network, Brain, Route, Zap, Search, RefreshCw } from 'lucide-react';

const features = [
  {
    icon: Network,
    title: 'Multi-MCP Connection',
    description: 'Connect to multiple MCP servers simultaneously and leverage all their capabilities in one unified interface.',
  },
  {
    icon: Brain,
    title: 'AI-Powered Routing',
    description: 'Uses LLM to intelligently route queries to the most appropriate MCP and tool. Works with OpenAI or Anthropic.',
  },
  {
    icon: Route,
    title: 'Intelligent Routing',
    description: 'Analyzes query intent and automatically determines which MCP servers to call for optimal results.',
  },
  {
    icon: Zap,
    title: 'Async Execution',
    description: 'Parallel execution of multiple MCP calls for faster responses and improved performance.',
  },
  {
    icon: Search,
    title: 'Tool Discovery',
    description: 'Automatically discovers and indexes all available tools from connected MCP servers.',
  },
  {
    icon: RefreshCw,
    title: 'Fallback Support',
    description: 'Automatically falls back to rule-based routing if AI routing fails or is unavailable. No API key required.',
  },
];

export default function Features() {
  return (
    <section id="features" className="section-padding bg-gray-50 dark:bg-dark-card/30" role="region" aria-label="Features">
      <div className="container-custom">
        {/* Section header */}
        <div className="text-center mb-16">
          <h2 className="text-4xl sm:text-5xl font-bold mb-4">
            Powerful Features
          </h2>
          <p className="text-xl text-gray-600 dark:text-gray-300 max-w-2xl mx-auto">
            Everything you need to orchestrate multiple MCP servers efficiently
          </p>
        </div>

        {/* Features grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
          {features.map((feature) => {
            const Icon = feature.icon;
            return (
              <div key={feature.title} className="card group">
                <div className="w-12 h-12 bg-primary-100 dark:bg-primary-900/30 rounded-lg flex items-center justify-center mb-4 group-hover:bg-primary-600 dark:group-hover:bg-primary-600 transition-colors">
                  <Icon className="w-6 h-6 text-primary-600 dark:text-primary-400 group-hover:text-white transition-colors" />
                </div>
                <h3 className="text-xl font-semibold mb-2">{feature.title}</h3>
                <p className="text-gray-600 dark:text-gray-400">{feature.description}</p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
