import { Navigation, ProtectedRoute, useAuth } from "@ccc-sandbox/shared";
import { Toolbar } from "@mui/material";
import { Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { Dashboard } from "../pages/Dashboard";
import { LoginPage } from "../pages/Login";

const AppRoutes = () => {
  const { user, login, logout, loading } = useAuth();

  const authProps = {
    user,
    login,
    logout,
    loading,
    isAuthenticated: !!user,
  };

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <Suspense fallback={<div>Loading...</div>}>
      <Navigation user={user} onLogout={logout} />
      <Toolbar />
      <Routes>
        {/* Homepage redirects to dashboard if logged in, login if not */}
        <Route
          path="/"
          element={<Navigate to={user ? "/dashboard" : "/login"} replace />}
        />
        <Route path="/login" element={<LoginPage authProps={authProps} />} />
        <Route
          path="/dashboard"
          element={
            <ProtectedRoute>
              <Dashboard authProps={authProps} />
            </ProtectedRoute>
          }
        />
      </Routes>
    </Suspense>
  );
};

export { AppRoutes };
