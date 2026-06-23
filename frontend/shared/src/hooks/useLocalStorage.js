import { useCallback, useEffect, useState } from "react";
import { storage } from "../utils/storage";

/**
 * Custom hook for managing localStorage with React state synchronization.
 * Uses the shared storage utility for actual localStorage operations.
 *
 * @param {string} key - localStorage key
 * @param {any} initialValue - Default value if key doesn't exist
 * @returns {Array} [value, setValue, removeValue]
 *
 * @example
 * const [theme, setTheme, removeTheme] = useLocalStorage('theme', 'light');
 * setTheme('dark'); // Saves to localStorage and updates state
 */
export const useLocalStorage = (key, initialValue) => {
  // Initialize state from localStorage using storage utility
  const [storedValue, setStoredValue] = useState(() => {
    return storage.getItem(key, initialValue);
  });

  // Wrapped setter that persists to localStorage
  const setValue = useCallback(
    (value) => {
      try {
        // Allow value to be a function (same API as useState)
        const valueToStore =
          value instanceof Function ? value(storedValue) : value;

        setStoredValue(valueToStore);
        storage.setItem(key, valueToStore);
      } catch (error) {
        console.error(`Error setting localStorage key "${key}":`, error);
      }
    },
    [key, storedValue],
  );

  // Remove value from localStorage
  const removeValue = useCallback(() => {
    storage.removeItem(key);
    setStoredValue(initialValue);
  }, [key, initialValue]);

  return [storedValue, setValue, removeValue];
};

/**
 * Custom hook for user-specific localStorage with namespacing.
 * Uses the shared storage utility's getUserData/setUserData methods.
 *
 * This is better as a hook than keeping it in storage.js because:
 * - Provides reactive state updates
 * - Automatically re-renders components when data changes
 * - Integrates with React's component lifecycle
 *
 * @param {string} username - Username for namespacing
 * @param {string} key - Storage key (will be prefixed with username)
 * @param {any} initialValue - Default value
 * @returns {Array} [value, setValue, removeValue]
 *
 * @example
 * const [preferences, setPreferences] = useUserLocalStorage(
 *   user?.email,
 *   'preferences',
 *   { theme: 'light' }
 * );
 */
export const useUserLocalStorage = (username, key, initialValue) => {
  // Initialize state from user-specific storage
  const [storedValue, setStoredValue] = useState(() => {
    if (!username) return initialValue;
    return storage.getUserData(username, key) ?? initialValue;
  });

  // Update state when username changes
  useEffect(() => {
    if (!username) {
      setStoredValue(initialValue);
      return;
    }

    const userData = storage.getUserData(username, key);
    if (userData !== null) {
      setStoredValue(userData);
    }
  }, [username, key, initialValue]);

  // Wrapped setter that persists to user-specific localStorage
  const setValue = useCallback(
    (value) => {
      if (!username) {
        console.warn(`Cannot set user data without username for key "${key}"`);
        return;
      }

      try {
        const valueToStore =
          value instanceof Function ? value(storedValue) : value;

        setStoredValue(valueToStore);
        storage.setUserData(username, key, valueToStore);
      } catch (error) {
        console.error(`Error setting user data for "${key}":`, error);
      }
    },
    [username, key, storedValue],
  );

  // Remove user-specific value from localStorage
  const removeValue = useCallback(() => {
    if (!username) {
      console.warn(`Cannot remove user data without username for key "${key}"`);
      return;
    }

    storage.clearUserData(username, key);
    setStoredValue(initialValue);
  }, [username, key, initialValue]);

  return [storedValue, setValue, removeValue];
};

/**
 * Hook for syncing localStorage across browser tabs/windows.
 * Updates state when localStorage changes in other tabs.
 *
 * This MUST be a hook (can't be in storage.js) because:
 * - Requires React's useEffect for event listeners
 * - Needs to trigger re-renders on storage changes
 * - Manages component lifecycle (cleanup)
 *
 * @param {string} key - localStorage key to watch
 * @param {any} initialValue - Default value
 * @returns {Array} [value, setValue, removeValue]
 *
 * @example
 * const [theme, setTheme] = useSyncedLocalStorage('theme', 'light');
 * // When theme changes in another tab, this component re-renders
 */
export const useSyncedLocalStorage = (key, initialValue) => {
  const [storedValue, setValue, removeValue] = useLocalStorage(
    key,
    initialValue,
  );

  useEffect(() => {
    // Listen for storage events from other tabs/windows
    const handleStorageChange = (e) => {
      if (e.key === key) {
        if (e.newValue !== null) {
          try {
            const newValue = JSON.parse(e.newValue);
            setValue(newValue);
          } catch (error) {
            console.error("Error parsing storage event:", error);
          }
        } else {
          // Key was removed in another tab
          setValue(initialValue);
        }
      }
    };

    window.addEventListener("storage", handleStorageChange);
    return () => window.removeEventListener("storage", handleStorageChange);
  }, [key, initialValue, setValue]);

  return [storedValue, setValue, removeValue];
};
