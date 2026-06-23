import { storage } from "@ccc-sandbox/shared";
import { apiBaseUrl } from "../config";
import { ApiError } from "./errorHandler";

/**
 * Gets the authentication headers for the API requests.
 *
 * @returns {Object} Authentication headers
 */
const getAuthHeaders = () => {
  const token = storage.getToken();
  const hasValidToken = token && token !== "null" && token !== "undefined";

  return {
    "Content-Type": "application/json",
    ...(hasValidToken && { Authorization: `Bearer ${token}` }),
  };
};

/**
 * Generic fetch wrapper with comprehensive error handling
 *
 * @param {string} endpoint - API endpoint (relative to apiBaseUrl)
 * @param {Object} options - Fetch options
 * @param {string} errorContext - Context for error messages
 * @returns {Promise<Object>} Parsed JSON response
 * @throws {ApiError} Structured error with details
 */
const apiFetch = async (
  endpoint,
  options = {},
  errorContext = "API request",
) => {
  try {
    const url = `${apiBaseUrl}${endpoint}`;
    const response = await fetch(url, {
      headers: getAuthHeaders(),
      ...options,
    });

    // Handle non-OK responses
    if (!response.ok) {
      let errorDetails;
      const contentType = response.headers.get("content-type");

      // Try to parse error response as JSON if possible
      if (contentType && contentType.includes("application/json")) {
        try {
          errorDetails = await response.json();
        } catch {
          errorDetails = await response.text();
        }
      } else {
        errorDetails = await response.text();
      }

      // Handle session expiry redirect
      if (errorDetails?.action === "redirect" && errorDetails?.url) {
        storage.clearToken();
        window.location.href = errorDetails.url;
        return new Promise(() => {});
      }

      // Create structured error based on status code
      let errorMessage;
      switch (response.status) {
        case 400:
          errorMessage = `Bad request: ${errorDetails || "Invalid parameters"}`;
          break;
        case 401:
          errorMessage = "Unauthorized: Please log in again";
          break;
        case 403:
          errorMessage =
            "Forbidden: You do not have permission to access this resource";
          break;
        case 404:
          errorMessage = "Not found: The requested resource does not exist";
          break;
        case 429:
          errorMessage = "Too many requests: Please try again later";
          break;
        case 500:
        case 502:
        case 503:
          errorMessage = "Server error: Please try again later";
          break;
        default:
          errorMessage = `${errorContext} failed`;
      }

      throw new ApiError(errorMessage, response.status, endpoint, errorDetails);
    }

    // Parse successful response
    const data = await response.json();

    // Handle session expiry redirect returned with 200 status
    if (data?.action === "redirect" && data?.url) {
      storage.clearToken();
      window.location.href = data.url;
      return new Promise(() => {});
    }

    return data;
  } catch (error) {
    // If it's already an ApiError, rethrow it
    if (error instanceof ApiError) {
      throw error;
    }

    // Handle network errors, timeouts, etc.
    if (error instanceof TypeError && error.message.includes("fetch")) {
      throw new ApiError(
        "Network error: Please check your connection",
        0,
        endpoint,
        error.message,
      );
    }

    // Handle JSON parsing errors
    if (error instanceof SyntaxError) {
      throw new ApiError(
        "Invalid response format from server",
        0,
        endpoint,
        error.message,
      );
    }

    // Generic error wrapper
    throw new ApiError(
      `${errorContext} failed: ${error.message}`,
      0,
      endpoint,
      error.message,
    );
  }
};

/**
 * Polls a task until it completes or fails.
 *
 * @param {string} taskId - Task ID to poll
 * @param {number} pollInterval - Polling interval in milliseconds (default: 2000)
 * @param {number} maxAttempts - Maximum polling attempts (default: 150 = 5 minutes at 2s intervals)
 * @returns {Promise<Object>} Task result when completed
 * @throws {ApiError} If task fails or polling times out
 */
const pollTask = async (taskId, pollInterval = 2000, maxAttempts = 150) => {
  let attempts = 0;

  while (attempts < maxAttempts) {
    const statusData = await apiFetch(
      `/task/${taskId}`,
      { method: "GET" },
      "Task status check",
    );

    if (statusData.status === "completed") {
      return statusData.result;
    }

    if (statusData.status === "failed") {
      throw new ApiError(
        `Task failed: ${statusData.error || "Unknown error"}`,
        500,
        `/task/${taskId}`,
        statusData.error,
      );
    }

    // Wait before next poll
    await new Promise((resolve) => setTimeout(resolve, pollInterval));
    attempts++;
  }

  throw new ApiError(
    "Task polling timed out. The operation is taking longer than expected.",
    408,
    `/task/${taskId}`,
    "Timeout",
  );
};

/**
 * Performs a semantic search across accessible corpora.
 *
 * @param {Object} searchParams - Search parameters
 * @param {string} searchParams.subject - Search subject (optional if objective provided)
 * @param {string} searchParams.objective - Predefined objective key (optional)
 * @param {string} searchParams.customObjective - Custom objective text (optional)
 * @param {string[]} searchParams.corpora - List of corpus IDs to search
 * @param {string} searchParams.inputScope - Result scope (top_100, search_only, etc.)
 * @param {string[]} searchParams.dateRange - Optional date filter [start, end]
 * @returns {Promise<Object>} Search results with ranked speaker turns
 * @throws {Error} If search fails or returns non-OK status
 */
const searchAPI = async (searchParams) => {
  // Start the search task
  const taskResponse = await apiFetch(
    "/search",
    {
      method: "POST",
      body: JSON.stringify(searchParams),
    },
    "Search",
  );

  // Poll for results
  return await pollTask(taskResponse.task_id);
};

/**
 * Analyzes search results using AI models with RAG (Retrieval-Augmented Generation).
 *
 * @param {Object} analysisParams - Analysis parameters
 * @param {string} analysisParams.userInput - The analysis prompt/query
 * @param {Object[]} analysisParams.results - Search results from searchAPI
 * @param {string[]} analysisParams.corpora - List of corpus IDs to search
 * @param {string} analysisParams.model - AI model to use (gpt-5.2, o3, o3-mini, etc.)
 * @param {string} analysisParams.inputScope - Scope of results to analyze
 * @returns {Promise<Object>} Analysis results with citations and reranked results
 * @throws {Error} If analysis fails or returns non-OK status
 */
const analyzeAPI = async (analysisParams) => {
  // Start the analysis task
  const taskResponse = await apiFetch(
    "/analyze",
    {
      method: "POST",
      body: JSON.stringify(analysisParams),
    },
    "Analysis",
  );

  // Poll for results
  return await pollTask(taskResponse.task_id);
};

/**
 * Fetches conversation metadata for all accessible corpora.
 *
 * @returns {Promise<Object>} Conversation data organized by corpus
 * @returns {Object} returns.conversations - Dict mapping corpus_id -> corpus metadata
 * @throws {Error} If request fails or returns non-OK status
 */
const getCorporaAPI = async () => {
  return apiFetch("/corpora", { method: "GET" }, "Fetch corpora");
};

/**
 * Captures user email for marketing/updates.
 *
 * @param {string} email - User email
 * @returns {Promise<Object>} Capture confirmation
 * @throws {ApiError} If capture fails
 */
const captureEmailAPI = async (email) => {
  return apiFetch(
    "/capture-email",
    {
      method: "POST",
      body: JSON.stringify({ email }),
    },
    "Email capture",
  );
};

export { analyzeAPI, captureEmailAPI, getCorporaAPI, pollTask, searchAPI };
