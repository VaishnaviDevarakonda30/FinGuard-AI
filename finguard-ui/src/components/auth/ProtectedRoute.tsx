import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAppSelector } from "@/store";

export default function ProtectedRoute() {
  const { isAuthenticated, mfaPending } = useAppSelector((s) => s.auth);
  const location = useLocation();

  if (mfaPending) {
    return <Navigate to="/mfa" state={{ from: location }} replace />;
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  return <Outlet />;
}
