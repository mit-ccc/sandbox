import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../hooks";

const ProtectedRoute = ({ children, requireAdmin = false }) => {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-screen">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600"></div>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (requireAdmin && !user.roles.includes("admin")) {
    return <Navigate to="/" replace />;
  }

  return children;
};

export { ProtectedRoute };
