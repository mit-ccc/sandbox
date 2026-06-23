import { useCallback, useState } from "react";
import { getErrorInfo } from "../utils/errorHandler";

/**
 * Custom hook for managing API calls with loading, error, and data states.
 *
 * @returns {Object} API state and methods
 * @returns {any} returns.data - Response data from successful API call
 * @returns {boolean} returns.loading - Loading state
 * @returns {Object|null} returns.error - Error object with message and details
 * @returns {Function} returns.execute - Function to execute the API call
 * @returns {Function} returns.reset - Function to reset state
 *
 * @example
 * const { data, loading, error, execute } = useApi();
 *
 * const fetchData = async () => {
 *   const result = await execute(async () => {
 *     return await getCorporaAPI();
 *   });
 *   if (result) {
 *     console.log('Success:', result);
 *   }
 * };
 */
export const useApi = (options = {}) => {
  const { initialData = null, onSuccess = null, onError = null } = options;

  const [data, setData] = useState(initialData);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  /**
   * Execute an API call with automatic loading/error handling
   * @param {Function} apiFunction - Async function that makes the API call
   * @param {Object} config - Optional configuration
   * @returns {Promise<any>} The API response data or null on error
   */
  const execute = useCallback(
    async (apiFunction, config = {}) => {
      const { showLoading = true, transformData = (data) => data } = config;

      try {
        if (showLoading) {
          setLoading(true);
        }
        setError(null);

        const response = await apiFunction();
        const transformedData = transformData(response);

        setData(transformedData);

        if (onSuccess) {
          onSuccess(transformedData);
        }

        return transformedData;
      } catch (err) {
        const errorInfo = getErrorInfo(err);
        setError(errorInfo);

        if (onError) {
          onError(errorInfo);
        }

        console.error("API Error:", errorInfo);
        return null;
      } finally {
        if (showLoading) {
          setLoading(false);
        }
      }
    },
    [onSuccess, onError],
  );

  /**
   * Reset the hook state to initial values
   */
  const reset = useCallback(() => {
    setData(initialData);
    setLoading(false);
    setError(null);
  }, [initialData]);

  return {
    data,
    loading,
    error,
    execute,
    reset,
  };
};
