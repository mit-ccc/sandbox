import { QueryClient } from "@tanstack/react-query";
import { createContext } from "react";
import { storage } from "../utils/storage";

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      retry: false,
      staleTime: 1000 * 60 * 60,
    },
    mutations: {
      // Handle logout redirect
      onSettled: async (data, error) => {
        try {
          const responseData = data || (await error?.response?.json());

          if (responseData?.action === "redirect") {
            storage.clearToken();
            queryClient.clear();
            window.location.href = responseData.url;
          }
        } catch (e) {
          console.error("Error handling response:", e);
        }
      },
    },
  },
});

const AuthContext = createContext(null);

export { AuthContext };
