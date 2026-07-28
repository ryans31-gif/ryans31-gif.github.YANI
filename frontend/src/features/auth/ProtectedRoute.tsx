import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "@/features/auth/AuthProvider";
import { LoadingState } from "@/shared/ui/AsyncState";

export function ProtectedRoute() {
  const { session, restoring } = useAuth();
  const location = useLocation();
  if (restoring) return <LoadingState label="Restoring your secure session" />;
  if (!session) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Outlet />;
}
