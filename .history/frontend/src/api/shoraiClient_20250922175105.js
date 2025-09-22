/**
 * Shorai API Client
 * Handles all communication with the FastAPI backend
 */

import axios from 'axios';

// Get API base URL from environment variables
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1';

// Create axios instance with default configuration
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000, // 10 seconds timeout for async operations
  headers: {
    'Content-Type': 'application/json',
  },
});

// Request interceptor for logging
apiClient.interceptors.request.use(
  (config) => {
    console.log(`🚀 API Request: ${config.method?.toUpperCase()} ${config.url}`);
    return config;
  },
  (error) => {
    console.error('❌ API Request Error:', error);
    return Promise.reject(error);
  }
);

// Response interceptor for error handling
apiClient.interceptors.response.use(
  (response) => {
    console.log(`✅ API Response: ${response.status} ${response.config.url}`);
    return response;
  },
  (error) => {
    console.error('❌ API Response Error:', error);
    
    // Handle different types of errors
    if (error.code === 'ECONNABORTED') {
      throw new Error('Request timed out. The portfolio generation is taking longer than expected.');
    }
    
    if (error.response) {
      // Server responded with error status
      const { status, data } = error.response;
      
      switch (status) {
        case 404:
          throw new Error(data.message || 'GitHub user not found. Please check the username and try again.');
        case 429:
          throw new Error(data.message || 'Rate limit exceeded. Please try again in a few minutes.');
        case 422:
          throw new Error(data.message || 'Invalid data received. Please try again.');
        case 500:
          throw new Error(data.message || 'Server error occurred. Please try again later.');
        default:
          throw new Error(data.message || `Server error (${status}). Please try again.`);
      }
    } else if (error.request) {
      // Request was made but no response received
      throw new Error('Cannot connect to the server. Please check your internet connection and ensure the backend is running.');
    } else {
      // Something else happened
      throw new Error('An unexpected error occurred. Please try again.');
    }
  }
);

/**
 * API Methods
 */
export const shoraiAPI = {
  /**
   * Generate a student portfolio from GitHub username
   * @param {string} username - GitHub username
   * @returns {Promise<Object>} Portfolio data and component code
   */
  async generatePortfolio(username) {
    if (!username || typeof username !== 'string') {
      throw new Error('Valid GitHub username is required');
    }

    const trimmedUsername = username.trim();
    if (trimmedUsername.length === 0) {
      throw new Error('GitHub username cannot be empty');
    }

    try {
      const response = await apiClient.post('/generate', {
        username: trimmedUsername
      });

      const { portfolio_data, component_code, generation_metadata } = response.data;

      if (!portfolio_data || !component_code) {
        throw new Error('Invalid response from server: missing portfolio data or component code');
      }

      return {
        portfolioData: portfolio_data,
        componentCode: component_code,
        metadata: generation_metadata
      };
    } catch (error) {
      // Re-throw with context
      throw error;
    }
  },

  /**
   * Check backend health status
   * @returns {Promise<Object>} Health status information
   */
  async checkHealth() {
    try {
      const response = await apiClient.get('/health');
      return response.data;
    } catch (error) {
      throw new Error('Backend health check failed');
    }
  },

  /**
   * Get GitHub API rate limit status
   * @returns {Promise<Object>} Rate limit information
   */
  async getRateLimit() {
    try {
      const response = await apiClient.get('/github/rate-limit');
      return response.data;
    } catch (error) {
      throw new Error('Failed to get rate limit information');
    }
  }
};

// Export the axios instance for direct use if needed
export { apiClient };

// Default export
export default shoraiAPI;
