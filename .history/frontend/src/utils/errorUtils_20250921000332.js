/**
 * Error Utilities
 * Helper functions for handling and displaying errors gracefully
 */

import { AlertTriangle, RefreshCw, Github, Wifi, Clock } from 'lucide-react';

/**
 * Categorize error types for better user experience
 */
export const getErrorCategory = (error) => {
  const message = error?.message || error || '';
  
  if (message.includes('not found') || message.includes('404')) {
    return 'user_not_found';
  }
  
  if (message.includes('rate limit') || message.includes('429')) {
    return 'rate_limit';
  }
  
  if (message.includes('timeout') || message.includes('timed out')) {
    return 'timeout';
  }
  
  if (message.includes('connect') || message.includes('network')) {
    return 'network';
  }
  
  if (message.includes('Invalid data') || message.includes('422')) {
    return 'invalid_data';
  }
  
  return 'general';
};

/**
 * Get user-friendly error messages and suggestions
 */
export const getErrorInfo = (error) => {
  const category = getErrorCategory(error);
  
  const errorInfo = {
    user_not_found: {
      title: 'GitHub User Not Found',
      icon: Github,
      message: 'The GitHub username you entered doesn\'t exist or the profile is private.',
      suggestions: [
        'Double-check the username spelling',
        'Make sure the profile is public',
        'Try a different username',
      ],
      severity: 'warning'
    },
    rate_limit: {
      title: 'Rate Limit Exceeded',
      icon: Clock,
      message: 'Too many requests have been made. Please wait a moment before trying again.',
      suggestions: [
        'Wait 5-10 minutes before retrying',
        'Try again during off-peak hours',
        'Contact support if this persists',
      ],
      severity: 'warning'
    },
    timeout: {
      title: 'Request Timeout',
      icon: Clock,
      message: 'The portfolio generation is taking longer than expected.',
      suggestions: [
        'The user might have many repositories',
        'Try again in a moment',
        'Check your internet connection',
      ],
      severity: 'warning'
    },
    network: {
      title: 'Connection Error',
      icon: Wifi,
      message: 'Unable to connect to the server. Please check your connection.',
      suggestions: [
        'Check your internet connection',
        'Make sure the backend server is running',
        'Try refreshing the page',
      ],
      severity: 'error'
    },
    invalid_data: {
      title: 'Data Processing Error',
      icon: AlertTriangle,
      message: 'There was an issue processing the GitHub data.',
      suggestions: [
        'Try generating the portfolio again',
        'The user profile might have unusual data',
        'Contact support if this continues',
      ],
      severity: 'error'
    },
    general: {
      title: 'Something Went Wrong',
      icon: AlertTriangle,
      message: error?.message || 'An unexpected error occurred.',
      suggestions: [
        'Try again in a moment',
        'Refresh the page if the issue persists',
        'Contact support if you continue having problems',
      ],
      severity: 'error'
    }
  };
  
  return errorInfo[category];
};

/**
 * Format error for logging
 */
export const formatErrorForLogging = (error, context = {}) => {
  return {
    message: error?.message || error,
    stack: error?.stack,
    category: getErrorCategory(error),
    context,
    timestamp: new Date().toISOString(),
    userAgent: navigator.userAgent,
    url: window.location.href
  };
};

/**
 * Report error to console with context
 */
export const logError = (error, context = {}) => {
  const formattedError = formatErrorForLogging(error, context);
  console.error('🚨 Shorai Error:', formattedError);
  
  // In production, you might want to send this to an error tracking service
  // Example: Sentry.captureException(error, { extra: formattedError });
};

/**
 * Retry mechanism with exponential backoff
 */
export const retryWithBackoff = async (fn, maxRetries = 3, baseDelay = 1000) => {
  for (let i = 0; i < maxRetries; i++) {
    try {
      return await fn();
    } catch (error) {
      const isLastAttempt = i === maxRetries - 1;
      
      if (isLastAttempt) {
        throw error;
      }
      
      const delay = baseDelay * Math.pow(2, i);
      console.log(`Retry attempt ${i + 1}/${maxRetries} in ${delay}ms`);
      
      await new Promise(resolve => setTimeout(resolve, delay));
    }
  }
};

/**
 * Validate GitHub username format
 */
export const validateGitHubUsername = (username) => {
  if (!username || typeof username !== 'string') {
    return { valid: false, error: 'Username is required' };
  }
  
  const trimmed = username.trim();
  
  if (trimmed.length === 0) {
    return { valid: false, error: 'Username cannot be empty' };
  }
  
  if (trimmed.length > 39) {
    return { valid: false, error: 'Username is too long (max 39 characters)' };
  }
  
  // GitHub username rules: alphanumeric and hyphens, cannot start/end with hyphen
  const githubUsernameRegex = /^[a-z\d](?:[a-z\d]|-(?=[a-z\d])){0,38}$/i;
  
  if (!githubUsernameRegex.test(trimmed)) {
    return { valid: false, error: 'Invalid username format. Use only letters, numbers, and hyphens.' };
  }
  
  return { valid: true, username: trimmed };
};

export default {
  getErrorCategory,
  getErrorInfo,
  formatErrorForLogging,
  logError,
  retryWithBackoff,
  validateGitHubUsername
};
