import { useContext } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";

import "./App.css";
import { AuthContext } from "./CustomHooks/Context/AuthProvider";
import AdminDashboard from "./pages/Admin/Admin";
import AdminLoginPage from "./pages/AdminSignup/AdminSignup";
import LandingPage from "./pages/Landing/Landing";
import StudentLoginPage from "./pages/SignUp/SignUp";
import StudentDashboard from "./pages/UserPage/UserPage";
import VerifyCertificate from "./pages/VerifyCertificate/VerifyCertificate";

function ProtectedRoute({ allowedRoles, children }) {
  const { authenticated, userRole } = useContext(AuthContext);

  if (!authenticated) {
    return <Navigate to="/" replace />;
  }

  if (!allowedRoles.includes(userRole)) {
    return <Navigate to="/" replace />;
  }

  return children;
}

function App() {
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/admin/login" element={<AdminLoginPage />} />
          <Route path="/student/login" element={<StudentLoginPage />} />
          <Route path="/verifier" element={<VerifyCertificate />} />
          <Route path="/verify" element={<Navigate to="/verifier" replace />} />
          <Route
            path="/admin/dashboard"
            element={(
              <ProtectedRoute allowedRoles={["admin"]}>
                <AdminDashboard />
              </ProtectedRoute>
            )}
          />
          <Route
            path="/student/dashboard"
            element={(
              <ProtectedRoute allowedRoles={["student", "user"]}>
                <StudentDashboard />
              </ProtectedRoute>
            )}
          />
          <Route path="/school/signup" element={<Navigate to="/student/login" replace />} />
          <Route path="/admin/signup" element={<Navigate to="/admin/login" replace />} />
          <Route path="/user/dashboard" element={<Navigate to="/student/dashboard" replace />} />
          <Route path="/school/dashboard" element={<Navigate to="/student/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </div>
  );
}

export default App;
