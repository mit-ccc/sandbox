import { AuthProvider, queryClient } from "@ccc-sandbox/shared";
import { QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ForageApp } from "./App.jsx";
import "./index.css";

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ForageApp />
      </AuthProvider>
    </QueryClientProvider>
  </StrictMode>,
);
