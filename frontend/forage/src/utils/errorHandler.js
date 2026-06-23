/**
 * Custom API Error class with structured error information
 */
class ApiError extends Error {
  constructor(message, statusCode, endpoint, details = null) {
    super(message);
    this.name = "ApiError";
    this.statusCode = statusCode;
    this.endpoint = endpoint;
    this.details = details;
    this.timestamp = new Date().toISOString();
  }
}

/**
 * Handles API errors and returns a user-friendly message.
 * Can be extended to integrate with toast notification systems.
 *
 * @param {Error|ApiError} error - The error object
 * @param {string} [fallbackMessage] - Optional fallback message
 * @returns {string} User-friendly error message
 */
const handleApiError = (error, fallbackMessage) => {
  console.error("API Error:", error);

  // If it's our custom ApiError, use its message
  if (error instanceof ApiError) {
    return error.message;
  }

  // Use provided fallback or generic message
  return fallbackMessage || "An error occurred. Please try again.";
};

/**
 * Extracts user-friendly error message from error object.
 * Useful for displaying in UI components.
 *
 * @param {Error|ApiError} error - The error object
 * @returns {Object} Error info for UI display
 */
const getErrorInfo = (error) => {
  if (error instanceof ApiError) {
    return {
      message: error.message,
      statusCode: error.statusCode,
      severity: error.statusCode >= 500 ? "error" : "warning",
      canRetry: error.statusCode >= 500 || error.statusCode === 429,
    };
  }

  return {
    message: error.message || "An unexpected error occurred",
    statusCode: 0,
    severity: "error",
    canRetry: true,
  };
};

export { ApiError, getErrorInfo, handleApiError };
