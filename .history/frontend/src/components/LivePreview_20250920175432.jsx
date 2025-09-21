/**
 * LivePreview Component
 * Renders generated React component code using react-live
 */

import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { LiveProvider, LivePreview, LiveError } from 'react-live';
import { Eye, Code, Download, RefreshCw, ExternalLink, Copy, Check } from 'lucide-react';

const LivePreviewComponent = ({ 
  componentCode, 
  portfolioData, 
  onRegenerate, 
  username 
}) => {
  const [viewMode, setViewMode] = useState('preview'); // 'preview' or 'code'
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState(null);

  // Reset error when code changes
  useEffect(() => {
    setError(null);
  }, [componentCode]);

  const handleCopyCode = async () => {
    try {
      await navigator.clipboard.writeText(componentCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      console.error('Failed to copy code:', err);
    }
  };

  const handleDownload = () => {
    const blob = new Blob([componentCode], { type: 'text/javascript' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `${username}-portfolio.jsx`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
  };

  // Create scope for react-live
  const scope = {
    data: portfolioData,
    React,
    // Add any other dependencies that might be used in generated code
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -20 }}
      transition={{ duration: 0.6 }}
      className="w-full max-w-7xl mx-auto"
    >
      {/* Header */}
      <motion.div
        className="flex flex-col md:flex-row md:items-center justify-between mb-6 gap-4"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.2 }}
      >
        <div>
          <h2 className="text-3xl font-bold gradient-text mb-2">
            Portfolio Preview
          </h2>
          <p className="text-gray-400">
            Generated for <span className="text-primary-400 font-medium">@{username}</span>
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-3">
          {/* View Mode Toggle */}
          <div className="flex bg-gray-800 rounded-xl p-1">
            <button
              onClick={() => setViewMode('preview')}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                viewMode === 'preview'
                  ? 'bg-primary-600 text-white shadow-lg'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              <Eye className="w-4 h-4" />
              Preview
            </button>
            <button
              onClick={() => setViewMode('code')}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                viewMode === 'code'
                  ? 'bg-primary-600 text-white shadow-lg'
                  : 'text-gray-400 hover:text-gray-200'
              }`}
            >
              <Code className="w-4 h-4" />
              Code
            </button>
          </div>

          {/* Action Buttons */}
          <motion.button
            onClick={handleCopyCode}
            className="btn-secondary flex items-center gap-2"
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            {copied ? <Check className="w-4 h-4" /> : <Copy className="w-4 h-4" />}
            {copied ? 'Copied!' : 'Copy'}
          </motion.button>

          <motion.button
            onClick={handleDownload}
            className="btn-secondary flex items-center gap-2"
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            <Download className="w-4 h-4" />
            Download
          </motion.button>

          <motion.button
            onClick={onRegenerate}
            className="btn-primary flex items-center gap-2"
            whileHover={{ scale: 1.05 }}
            whileTap={{ scale: 0.95 }}
          >
            <RefreshCw className="w-4 h-4" />
            Regenerate
          </motion.button>
        </div>
      </motion.div>

      {/* Content */}
      <motion.div
        className="card p-0 overflow-hidden"
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ delay: 0.4 }}
      >
        <AnimatePresence mode="wait">
          {viewMode === 'preview' ? (
            <motion.div
              key="preview"
              initial={{ opacity: 0, x: 20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: -20 }}
              transition={{ duration: 0.3 }}
              className="h-full"
            >
              {/* Preview Header */}
              <div className="flex items-center justify-between p-4 border-b border-gray-700 bg-gray-800/50">
                <div className="flex items-center gap-3">
                  <div className="flex gap-2">
                    <div className="w-3 h-3 rounded-full bg-red-500"></div>
                    <div className="w-3 h-3 rounded-full bg-yellow-500"></div>
                    <div className="w-3 h-3 rounded-full bg-green-500"></div>
                  </div>
                  <span className="text-sm text-gray-400 font-mono">
                    {username}-portfolio.vercel.app
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  <button className="p-2 text-gray-400 hover:text-gray-200 transition-colors">
                    <ExternalLink className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Live Preview */}
              <div className="bg-white text-gray-900 min-h-screen">
                <LiveProvider code={componentCode} scope={scope} noInline={false}>
                  <LiveError
                    className="react-live-error"
                    onError={(error) => setError(error.toString())}
                  />
                  <LivePreview className="react-live-preview" />
                </LiveProvider>
              </div>

              {/* Error Display */}
              {error && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="error-message m-4"
                >
                  <h4 className="font-semibold mb-2">Preview Error:</h4>
                  <pre className="text-sm overflow-x-auto">{error}</pre>
                </motion.div>
              )}
            </motion.div>
          ) : (
            <motion.div
              key="code"
              initial={{ opacity: 0, x: -20 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 20 }}
              transition={{ duration: 0.3 }}
              className="h-full"
            >
              {/* Code Header */}
              <div className="flex items-center justify-between p-4 border-b border-gray-700 bg-gray-800/50">
                <div className="flex items-center gap-3">
                  <Code className="w-4 h-4 text-primary-400" />
                  <span className="text-sm font-medium text-gray-200">
                    {username}-portfolio.jsx
                  </span>
                  <span className="text-xs text-gray-400 bg-gray-700 px-2 py-1 rounded">
                    {componentCode.split('\n').length} lines
                  </span>
                </div>
                <div className="text-xs text-gray-400">
                  React + Tailwind CSS
                </div>
              </div>

              {/* Code Display */}
              <div className="p-6 bg-gray-900 font-mono text-sm overflow-auto max-h-96">
                <pre className="text-gray-300 whitespace-pre-wrap">
                  <code>{componentCode}</code>
                </pre>
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </motion.div>

      {/* Portfolio Stats */}
      <motion.div
        className="mt-6 grid grid-cols-2 md:grid-cols-4 gap-4"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.6 }}
      >
        {[
          { label: 'Skills', value: portfolioData?.skills?.length || 0 },
          { label: 'Projects', value: portfolioData?.projects?.length || 0 },
          { label: 'Experience', value: portfolioData?.experience?.length || 0 },
          { label: 'Code Lines', value: componentCode.split('\n').length }
        ].map((stat, index) => (
          <motion.div
            key={stat.label}
            className="glass-effect rounded-xl p-4 text-center"
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.8 + index * 0.1 }}
            whileHover={{ scale: 1.05 }}
          >
            <div className="text-2xl font-bold text-primary-400">{stat.value}</div>
            <div className="text-sm text-gray-400">{stat.label}</div>
          </motion.div>
        ))}
      </motion.div>

      {/* Next Steps */}
      <motion.div
        className="mt-8 card"
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 1 }}
      >
        <h3 className="text-lg font-semibold text-gray-200 mb-4">
          🚀 Next Steps
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-sm">
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 bg-primary-500/20 rounded-lg flex items-center justify-center text-primary-400 text-xs font-bold">
              1
            </div>
            <div>
              <p className="font-medium text-gray-200">Download Code</p>
              <p className="text-gray-400">Save the React component to your project</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 bg-primary-500/20 rounded-lg flex items-center justify-center text-primary-400 text-xs font-bold">
              2
            </div>
            <div>
              <p className="font-medium text-gray-200">Customize Design</p>
              <p className="text-gray-400">Modify colors, layout, and content as needed</p>
            </div>
          </div>
          <div className="flex items-start gap-3">
            <div className="w-6 h-6 bg-primary-500/20 rounded-lg flex items-center justify-center text-primary-400 text-xs font-bold">
              3
            </div>
            <div>
              <p className="font-medium text-gray-200">Deploy Online</p>
              <p className="text-gray-400">Host on Vercel, Netlify, or GitHub Pages</p>
            </div>
          </div>
        </div>
      </motion.div>
    </motion.div>
  );
};

export default LivePreviewComponent;
