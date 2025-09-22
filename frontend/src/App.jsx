/**
 * Main App Component
 * Manages application state and coordinates all components
 */

import React, { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { AlertTriangle, RefreshCw, Github, Heart } from 'lucide-react';

// Components
import InputForm from './components/InputForm';
import LoadingSpinner from './components/LoadingSpinner';
import LivePreview from './components/LivePreview';

// API and Utils
import { shoraiAPI } from './api/shoraiClient';
import { getErrorInfo, logError, validateGitHubUsername } from './utils/errorUtils';

// Styles
import './styles/globals.css';

// App States
const APP_STATES = {
  INPUT: 'input',
  LOADING: 'loading',
  SUCCESS: 'success',
  ERROR: 'error'
};

function App() {
  // State Management - Asynchronous Job-Based Architecture
  const [appState, setAppState] = useState(APP_STATES.INPUT);
  const [username, setUsername] = useState('');
  const [portfolioData, setPortfolioData] = useState(null);
  const [componentCode, setComponentCode] = useState('');
  const [error, setError] = useState(null);
  const [metadata, setMetadata] = useState(null);
  
  // Job Management State
  const [jobId, setJobId] = useState(null);
  const [jobStatus, setJobStatus] = useState(null);
  const [jobProgress, setJobProgress] = useState(null);
  const [pollingIntervalId, setPollingIntervalId] = useState(null);

  // Check backend health on mount
  useEffect(() => {
    checkBackendHealth();
  }, []);

  // Cleanup polling interval on unmount
  useEffect(() => {
    return () => {
      if (pollingIntervalId) {
        clearInterval(pollingIntervalId);
      }
    };
  }, [pollingIntervalId]);

  const checkBackendHealth = async () => {
    try {
      await shoraiAPI.checkHealth();
      console.log('✅ Backend is healthy');
    } catch (error) {
      console.warn('⚠️ Backend health check failed:', error.message);
    }
  };

  // Polling Logic for Job Status
  const startPolling = (currentJobId) => {
    const intervalId = setInterval(async () => {
      try {
        console.log(`🔄 Polling job status for: ${currentJobId}`);
        const statusResponse = await shoraiAPI.getJobStatus(currentJobId);
        
        // Update job status and progress
        setJobStatus(statusResponse.status);
        setJobProgress(statusResponse.progress);
        
        console.log(`📊 Job status: ${statusResponse.status}`, statusResponse.progress);
        
        // Check if job is completed or failed
        if (statusResponse.status === 'completed') {
          clearInterval(intervalId);
          setPollingIntervalId(null);
          
          console.log('✅ Job completed, fetching final result...');
          
          // Fetch the final result
          try {
            const result = await shoraiAPI.getJobResult(currentJobId);
            
            console.log('✅ Portfolio generated successfully');
            
            // Update state with results
            setPortfolioData(result.portfolioData);
            setComponentCode(result.componentCode);
            setMetadata(result.metadata);
            setAppState(APP_STATES.SUCCESS);
            
          } catch (resultError) {
            console.error('❌ Failed to fetch job result:', resultError);
            setError(resultError);
            setAppState(APP_STATES.ERROR);
          }
          
        } else if (statusResponse.status === 'failed') {
          clearInterval(intervalId);
          setPollingIntervalId(null);
          
          console.error('❌ Job failed:', statusResponse.error);
          setError(new Error(statusResponse.error || 'Portfolio generation failed'));
          setAppState(APP_STATES.ERROR);
        }
        
      } catch (pollError) {
        console.error('❌ Polling error:', pollError);
        clearInterval(intervalId);
        setPollingIntervalId(null);
        setError(pollError);
        setAppState(APP_STATES.ERROR);
      }
    }, 2000); // Poll every 2 seconds
    
    setPollingIntervalId(intervalId);
  };

  const handleGenerate = async (inputUsername) => {
    // Validate username
    const validation = validateGitHubUsername(inputUsername);
    if (!validation.valid) {
      setError(new Error(validation.error));
      setAppState(APP_STATES.ERROR);
      return;
    }

    // Reset state and start generation
    setUsername(validation.username);
    setAppState(APP_STATES.LOADING);
    setError(null);
    setPortfolioData(null);
    setComponentCode('');
    setJobId(null);
    setJobStatus(null);
    setJobProgress(null);
    
    // Clear any existing polling
    if (pollingIntervalId) {
      clearInterval(pollingIntervalId);
      setPollingIntervalId(null);
    }

    try {
      console.log(`🚀 Starting portfolio generation job for: ${validation.username}`);
      
      // Step A: Start the generation job
      const newJobId = await shoraiAPI.startGenerationJob(validation.username, 'professional');
      
      console.log(`✅ Job created with ID: ${newJobId}`);
      
      // Step B: Store job ID
      setJobId(newJobId);
      
      // Step C: Start polling for status
      startPolling(newJobId);
      
    } catch (error) {
      console.error('❌ Failed to start portfolio generation job:', error);
      
      // PROCEDURE II: Intelligent Frontend Error Normalization
      let errorMessage = "An unexpected error occurred. Please try again.";
      if (error.response) {
        // This logic block intelligently distinguishes between error types.
        switch (error.response.status) {
          case 404:
            errorMessage = "API Connection Error: The server endpoint was not found. Please contact support.";
            break;
          case 422:
            errorMessage = "Invalid Input: Please check the GitHub username and try again.";
            break;
          case 502:
            errorMessage = "AI Service Error: The AI provider failed to generate a response.";
            break;
          default:
            errorMessage = error.response.data?.detail || "An unknown server error occurred.";
        }
      }
      
      const enhancedError = new Error(errorMessage);
      enhancedError.originalError = error;
      
      logError(enhancedError, { username: validation.username, step: 'job_creation' });
      setError(enhancedError);
      setAppState(APP_STATES.ERROR);
    }
  };

  const handleRegenerate = () => {
    if (username) {
      handleGenerate(username);
    }
  };

  const handleReset = () => {
    // Clear polling if active
    if (pollingIntervalId) {
      clearInterval(pollingIntervalId);
      setPollingIntervalId(null);
    }
    
    setAppState(APP_STATES.INPUT);
    setUsername('');
    setPortfolioData(null);
    setComponentCode('');
    setError(null);
    setMetadata(null);
    setJobId(null);
    setJobStatus(null);
    setJobProgress(null);
  };

  const handleRetry = () => {
    if (username) {
      handleGenerate(username);
    } else {
      handleReset();
    }
  };

  const handleCancel = async () => {
    if (jobId && pollingIntervalId) {
      try {
        await shoraiAPI.cancelJob(jobId);
        console.log('✅ Job cancelled successfully');
      } catch (error) {
        console.warn('⚠️ Failed to cancel job:', error.message);
      } finally {
        clearInterval(pollingIntervalId);
        setPollingIntervalId(null);
        handleReset();
      }
    }
  };

  // Error Display Component
  const ErrorDisplay = ({ error, onRetry, onReset }) => {
    const errorInfo = getErrorInfo(error);
    const ErrorIcon = errorInfo.icon;

    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        exit={{ opacity: 0, y: -20 }}
        className="w-full max-w-2xl mx-auto"
      >
        <div className="card text-center">
          {/* Error Icon */}
          <motion.div
            className={`inline-flex items-center justify-center w-16 h-16 mb-6 rounded-2xl ${
              errorInfo.severity === 'error' 
                ? 'bg-red-500/20 text-red-400' 
                : 'bg-yellow-500/20 text-yellow-400'
            }`}
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: 0.2, type: 'spring', stiffness: 200 }}
          >
            <ErrorIcon className="w-8 h-8" />
          </motion.div>

          {/* Error Content */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            transition={{ delay: 0.4 }}
          >
            <h2 className="text-2xl font-bold text-gray-200 mb-3">
              {errorInfo.title}
            </h2>
            
            <p className="text-gray-400 mb-6">
              {errorInfo.message}
            </p>

            {/* Suggestions */}
            <div className="bg-gray-800/50 rounded-xl p-4 mb-6 text-left">
              <h3 className="font-semibold text-gray-200 mb-3">
                💡 Suggestions:
              </h3>
              <ul className="space-y-2">
                {errorInfo.suggestions.map((suggestion, index) => (
                  <li key={index} className="flex items-start gap-2 text-sm text-gray-400">
                    <span className="w-1 h-1 bg-primary-400 rounded-full mt-2 flex-shrink-0"></span>
                    {suggestion}
                  </li>
                ))}
              </ul>
            </div>

            {/* Action Buttons */}
            <div className="flex gap-3 justify-center">
              <motion.button
                onClick={onRetry}
                className="btn-primary flex items-center gap-2"
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                <RefreshCw className="w-4 h-4" />
                Try Again
              </motion.button>
              
              <motion.button
                onClick={onReset}
                className="btn-secondary flex items-center gap-2"
                whileHover={{ scale: 1.05 }}
                whileTap={{ scale: 0.95 }}
              >
                <Github className="w-4 h-4" />
                New Username
              </motion.button>
            </div>
          </motion.div>
        </div>
      </motion.div>
    );
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-950 via-gray-900 to-gray-950">
      {/* Background Pattern */}
      <div className="absolute inset-0 opacity-20">
        <div className="absolute inset-0 bg-gray-800" style={{
          backgroundImage: `url("data:image/svg+xml,%3Csvg width='60' height='60' viewBox='0 0 60 60' xmlns='http://www.w3.org/2000/svg'%3E%3Cg fill='none' fill-rule='evenodd'%3E%3Cg fill='%234B5563' fill-opacity='0.1'%3E%3Ccircle cx='30' cy='30' r='1'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")`
        }}></div>
      </div>
      
      {/* Main Content */}
      <div className="relative z-10">
        <div className="container mx-auto px-4 py-8">
          <AnimatePresence mode="wait">
            {appState === APP_STATES.INPUT && (
              <InputForm
                key="input"
                onSubmit={handleGenerate}
                isLoading={false}
              />
            )}

            {appState === APP_STATES.LOADING && (
              <LoadingSpinner
                key="loading"
                username={username}
                jobStatus={jobStatus}
                jobProgress={jobProgress}
                onCancel={handleCancel}
              />
            )}

            {appState === APP_STATES.SUCCESS && (
              <LivePreview
                key="success"
                componentCode={componentCode}
                portfolioData={portfolioData}
                onRegenerate={handleRegenerate}
                username={username}
              />
            )}

            {appState === APP_STATES.ERROR && (
              <ErrorDisplay
                key="error"
                error={error}
                onRetry={handleRetry}
                onReset={handleReset}
              />
            )}
          </AnimatePresence>
        </div>

        {/* Footer */}
        <motion.footer
          className="mt-16 border-t border-gray-800 bg-gray-900/50 backdrop-blur-sm"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          transition={{ delay: 1.5 }}
        >
          <div className="container mx-auto px-4 py-8">
            <div className="flex flex-col md:flex-row items-center justify-between gap-4">
              <div className="flex items-center gap-2 text-gray-400">
                <span>Made with</span>
                <Heart className="w-4 h-4 text-red-400" />
                <span>for students everywhere</span>
              </div>
              
              <div className="flex items-center gap-6 text-sm text-gray-500">
                <a 
                  href="https://github.com" 
                  className="hover:text-gray-300 transition-colors"
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  GitHub
                </a>
                <a 
                  href="#" 
                  className="hover:text-gray-300 transition-colors"
                >
                  Documentation
                </a>
                <a 
                  href="#" 
                  className="hover:text-gray-300 transition-colors"
                >
                  Support
                </a>
              </div>
            </div>
            
            <div className="mt-4 pt-4 border-t border-gray-800 text-center text-xs text-gray-500">
              <p>
                Powered by AI • FastAPI • React • Tailwind CSS
              </p>
            </div>
          </div>
        </motion.footer>
      </div>
    </div>
  );
}

export default App;
