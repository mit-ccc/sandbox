import { Alert, Snackbar } from "@mui/material";
import React, { createContext, useContext, useState } from "react";

const ToastContext = createContext();

export const useToast = () => {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within ToastProvider");
  }
  return context;
};

export const ToastProvider = ({ children }) => {
  const [toasts, setToasts] = useState([]);

  const showToast = (message, options = {}) => {
    const {
      severity = "info", // 'success', 'error', 'warning', 'info'
      duration = 6000,
      position = { vertical: "top", horizontal: "center" },
    } = options;

    const id = Date.now();
    const newToast = {
      id,
      message,
      severity,
      duration,
      position,
      open: true,
    };

    setToasts((prev) => [...prev, newToast]);

    // Auto-remove toast after duration
    if (duration) {
      setTimeout(() => {
        handleClose(id);
      }, duration);
    }
  };

  const handleClose = (id) => {
    setToasts((prev) =>
      prev.map((toast) =>
        toast.id === id ? { ...toast, open: false } : toast,
      ),
    );

    // Remove from array after animation completes
    setTimeout(() => {
      setToasts((prev) => prev.filter((toast) => toast.id !== id));
    }, 300);
  };

  // Convenience methods
  const success = (message, options = {}) => {
    showToast(message, { ...options, severity: "success" });
  };

  const error = (message, options = {}) => {
    showToast(message, { ...options, severity: "error" });
  };

  const warning = (message, options = {}) => {
    showToast(message, { ...options, severity: "warning" });
  };

  const info = (message, options = {}) => {
    showToast(message, { ...options, severity: "info" });
  };

  return (
    <ToastContext.Provider value={{ showToast, success, error, warning, info }}>
      {children}

      {/* Render all active toasts */}
      {toasts.map((toast) => (
        <Snackbar
          key={toast.id}
          open={toast.open}
          autoHideDuration={toast.duration}
          onClose={() => handleClose(toast.id)}
          anchorOrigin={toast.position}
          sx={{
            // Stack multiple toasts if needed
            position: "fixed",
            zIndex: 9999,
          }}
        >
          <Alert
            onClose={() => handleClose(toast.id)}
            severity={toast.severity}
            variant="filled"
            sx={{
              width: "100%",
              boxShadow: 3,
            }}
          >
            {toast.message}
          </Alert>
        </Snackbar>
      ))}
    </ToastContext.Provider>
  );
};
