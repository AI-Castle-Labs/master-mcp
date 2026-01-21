'use client';

import { ArrowDown, ArrowRight } from 'lucide-react';

export default function Architecture() {
  return (
    <section id="architecture" className="section-padding">
      <div className="container-custom">
        {/* Section header */}
        <div className="text-center mb-16">
          <h2 className="text-4xl sm:text-5xl font-bold mb-4">
            How It Works
          </h2>
          <p className="text-xl text-gray-600 dark:text-gray-300 max-w-2xl mx-auto">
            Simple yet powerful architecture for intelligent query routing
          </p>
        </div>

        {/* Architecture diagram */}
        <div className="max-w-4xl mx-auto">
          <div className="grid grid-cols-1 gap-8">
            {/* Step 1: User Query */}
            <div className="flex flex-col items-center">
              <div className="card w-full max-w-md text-center">
                <div className="text-4xl mb-3">👤</div>
                <h3 className="text-xl font-semibold mb-2">User Query</h3>
                <p className="text-gray-600 dark:text-gray-400">Your question or command</p>
              </div>
              <ArrowDown className="w-6 h-6 text-primary-600 dark:text-primary-400 my-4" />
            </div>

            {/* Step 2: Master MCP Server */}
            <div className="flex flex-col items-center">
              <div className="card w-full max-w-2xl">
                <div className="text-center mb-6">
                  <div className="text-4xl mb-3">🎯</div>
                  <h3 className="text-xl font-semibold mb-2">Master MCP Server</h3>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="bg-gray-50 dark:bg-dark-bg rounded-lg p-4">
                    <h4 className="font-semibold mb-2">Query Analyzer</h4>
                    <p className="text-sm text-gray-600 dark:text-gray-400">Analyzes intent and context</p>
                  </div>
                  <div className="bg-gray-50 dark:bg-dark-bg rounded-lg p-4">
                    <h4 className="font-semibold mb-2">MCP Router</h4>
                    <p className="text-sm text-gray-600 dark:text-gray-400">Selects optimal MCP & tool</p>
                  </div>
                </div>
              </div>
              <ArrowDown className="w-6 h-6 text-primary-600 dark:text-primary-400 my-4" />
            </div>

            {/* Step 3: MCP Servers */}
            <div className="flex flex-col items-center">
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 w-full">
                {['Router', 'Coding', 'Memory', 'Tools'].map((mcp) => (
                  <div key={mcp} className="card text-center">
                    <div className="text-3xl mb-2">🔌</div>
                    <h4 className="font-semibold">MCP {mcp}</h4>
                  </div>
                ))}
              </div>
              <ArrowDown className="w-6 h-6 text-primary-600 dark:text-primary-400 my-4" />
            </div>

            {/* Step 4: Response */}
            <div className="flex flex-col items-center">
              <div className="card w-full max-w-md text-center bg-gradient-to-r from-primary-50 to-blue-50 dark:from-primary-950/30 dark:to-blue-950/30 border-primary-200 dark:border-primary-800">
                <div className="text-4xl mb-3">✨</div>
                <h3 className="text-xl font-semibold mb-2">Unified Response</h3>
                <p className="text-gray-600 dark:text-gray-400">Aggregated result from multiple MCPs</p>
              </div>
            </div>
          </div>

          {/* Routing modes */}
          <div className="mt-16 grid grid-cols-1 md:grid-cols-2 gap-8">
            <div className="card">
              <h3 className="text-lg font-semibold mb-3">AI-Powered Routing</h3>
              <ul className="space-y-2 text-gray-600 dark:text-gray-400">
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>Uses LLM for intelligent decisions</span>
                </li>
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>Supports OpenAI & Anthropic</span>
                </li>
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>Best for complex queries</span>
                </li>
              </ul>
            </div>
            <div className="card">
              <h3 className="text-lg font-semibold mb-3">Rule-Based Routing</h3>
              <ul className="space-y-2 text-gray-600 dark:text-gray-400">
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>No API key required</span>
                </li>
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>Fast keyword matching</span>
                </li>
                <li className="flex items-start">
                  <span className="text-primary-600 dark:text-primary-400 mr-2">✓</span>
                  <span>Works out-of-the-box</span>
                </li>
              </ul>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
