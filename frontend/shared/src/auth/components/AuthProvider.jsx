import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { storage } from "../../utils/storage";
import { AuthContext, queryClient } from "../context";

const IDLE_TIMEOUT_MS = 30 * 60 * 1000; // 30 minutes

const AuthProvider = ({ children }) => {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    // Check if user is logged in on mount
    const token = storage.getToken();
    if (token) {
      queryClient
        .fetchQuery({
          queryKey: ["verifyToken"],
          queryFn: () => verifyToken(token),
          staleTime: Infinity, // Keep the result forever until explicitly invalidated
          cacheTime: Infinity, // Never delete from cache
        })
        .catch((error) => {
          console.error("Token verification failed:", error);
          setLoading(false);
        });
    } else {
      setLoading(false);
    }
  }, []);

  const verifyToken = async (token) => {
    try {
      const response = await fetch("/api/auth/verify-token", {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
        },
      });

      if (!response.ok) {
        // Only remove token if it's an auth error
        if (response.status === 401) {
          storage.clearToken();
        }
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();

      if (data.valid) {
        setUser(data.user);
        return data.user;
      } else {
        storage.clearToken();
        return null;
      }
    } catch (error) {
      console.error("Token verification failed:", error);
      // Only remove token for auth errors, not network errors
      if (error.message.includes("401")) {
        storage.clearToken();
      }
      throw error; // Re-throw to be caught by the caller
    } finally {
      setLoading(false);
    }
  };

  const loginMutation = useMutation({
    mutationFn: async ({ email, password }) => {
      const response = await fetch("/api/auth/login", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ email, password }),
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || "Login failed");
      }
      return data;
    },
    onSuccess: (data) => {
      storage.setToken(data.token);
      setUser(data.user);
    },
    onError: (error) => {
      console.error("Login failed:", error);
    },
  });

  const login = (email, password) => {
    return loginMutation
      .mutateAsync({ email, password })
      .then(() => ({ success: true }))
      .catch((error) => ({ success: false, error: error.message }));
  };

  const logoutMutation = useMutation({
    mutationFn: async () => {
      // Server-side logout
      const token = storage.getToken();
      if (token) {
        try {
          await fetch("/api/auth/logout", {
            method: "POST",
            headers: {
              Authorization: `Bearer ${token}`,
            },
          });
        } catch (error) {
          console.error("Backend logout failed:", error);
        }
      }
    },
    onSettled: () => {
      // Client-side cleanup runs on both success and error
      storage.clearToken();
      setUser(null);
      queryClient.clear();
    },
  });

  const logout = logoutMutation.mutate;

  useEffect(() => {
    if (!user) return;

    let idleTimer;
    const resetTimer = () => {
      clearTimeout(idleTimer);
      idleTimer = setTimeout(() => logoutMutation.mutate(), IDLE_TIMEOUT_MS);
    };

    const events = [
      "mousemove",
      "mousedown",
      "keydown",
      "touchstart",
      "scroll",
      "click",
    ];
    events.forEach((e) =>
      window.addEventListener(e, resetTimer, { passive: true }),
    );
    resetTimer();

    return () => {
      clearTimeout(idleTimer);
      events.forEach((e) => window.removeEventListener(e, resetTimer));
    };
  }, [user]); // eslint-disable-line react-hooks/exhaustive-deps

  const value = {
    user,
    login,
    logout,
    loading,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export { AuthProvider };
