'use client';

import Link from 'next/link';
import { ArrowRight, Zap, Network } from 'lucide-react';

export default function Hero() {
  return (
    <section className="relative pt-32 pb-20 sm:pt-40 sm:pb-24 overflow-hidden">
      {/* Background gradient */}
      <div className="absolute inset-0 bg-gradient-to-b from-primary-50/50 dark:from-primary-950/20 to-transparent pointer-events-none" />

      <div className="container-custom relative">
        <div className="max-w-4xl mx-auto text-center">
          {/* Badge */}
          <div className="inline-flex items-center space-x-2 px-4 py-2 rounded-full bg-primary-100 dark:bg-primary-900/30 text-primary-700 dark:text-primary-300 text-sm font-medium mb-8">
            <Zap className="w-4 h-4" />
            <span>Intelligent Multi-MCP Orchestration</span>
          </div>

          {/* Main heading */}
          <h1 className="text-5xl sm:text-6xl lg:text-7xl font-bold mb-6 leading-tight">
            Connect, Route, and{' '}
            <span className="gradient-text">Orchestrate</span>
            {' '}Your MCPs
          </h1>

          {/* Subtitle */}
          <p className="text-xl sm:text-2xl text-gray-600 dark:text-gray-300 mb-12 max-w-3xl mx-auto">
            A central MCP server that intelligently routes queries to multiple MCP servers with AI-powered or rule-based routing. No API key required to get started.
          </p>

          {/* CTAs */}
          <div className="flex flex-col sm:flex-row items-center justify-center gap-4 mb-16">
            <Link href="#installation" className="btn-primary group">
              Get Started
              <ArrowRight className="w-5 h-5 ml-2 group-hover:translate-x-1 transition-transform" />
            </Link>
            <a
              href="https://github.com/ashcastelinocs124/master-mcp"
              target="_blank"
              rel="noopener noreferrer"
              className="btn-secondary"
            >
              View Documentation
            </a>
          </div>

          {/* Feature highlights */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-2xl mx-auto">
            <div className="flex items-center justify-center space-x-2 text-gray-700 dark:text-gray-300">
              <Network className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>Multi-MCP Connection</span>
            </div>
            <div className="flex items-center justify-center space-x-2 text-gray-700 dark:text-gray-300">
              <Zap className="w-5 h-5 text-primary-600 dark:text-primary-400" />
              <span>AI-Powered Routing</span>
            </div>
          </div>
        </div>
      </div>

      {/* Animated background elements */}
      <div className="absolute top-1/4 left-10 w-72 h-72 bg-primary-300/20 dark:bg-primary-600/10 rounded-full blur-3xl pointer-events-none animate-pulse" />
      <div className="absolute bottom-1/4 right-10 w-96 h-96 bg-blue-300/20 dark:bg-blue-600/10 rounded-full blur-3xl pointer-events-none animate-pulse delay-1000" />
    </section>
  );
}
