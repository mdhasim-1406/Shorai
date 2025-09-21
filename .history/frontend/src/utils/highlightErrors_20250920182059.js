/**
 * Error handling utilities for the Shorai frontend
 */

export const ErrorTypes = {
  NETWORK: 'NETWORK',
  VALIDATION: 'VALIDATION',
  API: 'API',
  UNKNOWN: 'UNKNOWN',
};

export const getErrorType = (error) => {
  if (!error) return ErrorTypes.UNKNOWN;
  
  if (error.code === 'ECONNABORTED' || error.message?.includes('timeout')) {
    return ErrorTypes.NETWORK;
  }
  
  if (error.message?.includes('validation') || error.message?.includes('invalid')) {
    return ErrorTypes.VALIDATION;
  }
  
  if (error.response) {
    return ErrorTypes.API;
  }
  
  return ErrorTypes.UNKNOWN;
};

export const getErrorMessage = (error) => {
  const errorType = getErrorType(error);
  
  switch (errorType) {
    case ErrorTypes.NETWORK:
      return 'Connection issue. Please check your internet and try again.';
    case ErrorTypes.VALIDATION:
      return 'Please check your input and try again.';
    case ErrorTypes.API:
      return error.message || 'Server error. Please try again later.';
    default:
      return 'Something went wrong. Please try again.';
  }
};

export const getErrorSuggestion = (error) => {
  const errorType = getErrorType(error);
  
  switch (errorType) {
    case ErrorTypes.NETWORK:
      return 'Check your internet connection and ensure the backend server is running.';
    case ErrorTypes.VALIDATION:
      return 'Make sure you entered a valid GitHub username.';
    case ErrorTypes.API:
      if (error.message?.includes('not found')) {
        return 'Try checking the spelling of the GitHub username.';
      }
      if (error.message?.includes('rate limit')) {
        return 'Please wait a few minutes before trying again.';
      }
      return 'The server might be experiencing issues. Please try again in a moment.';
    default:
      return 'Refresh the page and try again.';
  }
};
