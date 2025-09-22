/**
 * Shorai API Client
 * Handles all communication with the FastAPI backend
 */

import axios from 'axios';

// Get API base URL from environment variables and normalize to include /api/v1
const RAW_API_BASE = import.meta.env?.VITE_API_BASE_URL || 'http://localhost:8000';
const API_BASE_URL = (() => {
  const trimmed = (RAW_API_BASE || '').replace(/\/$/, '');
  return trimmed.endsWith('/api/v1') ? trimmed : `${trimmed}/api/v1`;
})();

// Create axios instance with default configuration
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10000, // 10 seconds timeout for async operations
  headers: {
    'Content-Type': 'application/json',
  },
});

// Debug: Print resolved API base URL once
console.log(`Shorai API base URL: ${API_BASE_URL}`);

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
 * API Methods - Asynchronous Job-Based Architecture
 */
export const shoraiAPI = {
  /**
   * Start a portfolio generation job
   * @param {string} username - GitHub username
   * @param {string} style - Portfolio style (default: 'professional')
   * @returns {Promise<string>} Job ID for tracking progress
   */
  async startGenerationJob(username, style = 'professional') {
    if (!username || typeof username !== 'string') {
      throw new Error('Valid GitHub username is required');
    }

    const trimmedUsername = username.trim();
    if (trimmedUsername.length === 0) {
      throw new Error('GitHub username cannot be empty');
    }

    try {
      const response = await apiClient.post('/generate/start', {
        github_username: trimmedUsername,
        style: style
      });

      if (!response.data.job_id) {
        throw new Error('Invalid response from server: missing job ID');
      }

      return response.data.job_id;
    } catch (error) {
      throw error;
    }
  },

  /**
   * Poll for job status and progress
   * @param {string} jobId - Job ID to check
   * @returns {Promise<Object>} Job status response
   */
  async getJobStatus(jobId) {
    if (!jobId || typeof jobId !== 'string') {
      throw new Error('Valid job ID is required');
    }

    try {
      const response = await apiClient.get(`/generate/status/${jobId}`);
      return response.data;
    } catch (error) {
      throw error;
    }
  },

  /**
   * Get the final portfolio result
   * @param {string} jobId - Job ID to get result for
   * @returns {Promise<Object>} Portfolio generation result
   */
  async getJobResult(jobId) {
    if (!jobId || typeof jobId !== 'string') {
      throw new Error('Valid job ID is required');
    }

    try {
      const response = await apiClient.get(`/generate/result/${jobId}`);
      
      const { result } = response.data;
      
      if (!result || !result.generated_code || !result.structured_data) {
        throw new Error('Invalid response from server: missing portfolio data or component code');
      }

      return {
        portfolioData: result.structured_data,
        componentCode: result.generated_code,
        metadata: result.metadata,
        jobInfo: {
          jobId: response.data.job_id,
          status: response.data.status,
          completedAt: response.data.completed_at,
          duration: response.data.duration
        }
      };
    } catch (error) {
      throw error;
    }
  },

  /**
   * Check backend health status
   * @returns {Promise<Object>} Health status information
   */
  async checkHealth() {
    try {
      // Use the base URL without /api/v1 for health check
      const healthResponse = await axios.get(`${API_BASE_URL.replace('/api/v1', '')}/health`);
      return healthResponse.data;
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
      // Use the base URL without /api/v1 for rate limit check
      const rateLimitResponse = await axios.get(`${API_BASE_URL.replace('/api/v1', '')}/github/rate-limit`);
      return rateLimitResponse.data;
    } catch (error) {
      throw new Error('Failed to get rate limit information');
    }
  },

  /**
   * Cancel a running job
   * @param {string} jobId - Job ID to cancel
   * @returns {Promise<Object>} Cancellation confirmation
   */
  async cancelJob(jobId) {
    if (!jobId || typeof jobId !== 'string') {
      throw new Error('Valid job ID is required');
    }

    try {
      const response = await apiClient.delete(`/generate/cancel/${jobId}`);
      return response.data;
    } catch (error) {
      throw error;
    }
  },

  /**
   * Get generation statistics
   * @returns {Promise<Object>} System statistics
   */
  async getGenerationStats() {
    try {
      const response = await apiClient.get('/generate/stats');
      return response.data;
    } catch (error) {
      throw error;
    }
  }
};

// Export the axios instance for direct use if needed
export { apiClient };

// Default export
export default shoraiAPI;
