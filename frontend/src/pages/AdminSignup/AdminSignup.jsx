import { useContext, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import api from "../../api/api";
import { AuthContext } from "../../CustomHooks/Context/AuthProvider";

export default function AdminLoginPage() {
  const navigate = useNavigate();
  const { authenticated, setToken, userRole } = useContext(AuthContext);
  const [formData, setFormData] = useState({
    userMail: "",
    password: "",
  });
  const [errorMessage, setErrorMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (authenticated && userRole === "admin") {
      navigate("/admin/dashboard", { replace: true });
    }
  }, [authenticated, navigate, userRole]);

  const handleChange = ({ target }) => {
    setFormData((current) => ({
      ...current,
      [target.name]: target.value,
    }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setErrorMessage("");
    setIsSubmitting(true);

    try {
      const response = await api.post("/login-admin", formData);
      setToken(response.data.token);
    } catch (error) {
      setErrorMessage(
        error.response?.data?.message || "Admin login failed. Check your credentials."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="platform-shell platform-shell--form">
      <section className="auth-card">
        <div className="auth-card__intro">
          <span className="auth-card__eyebrow">Admin Portal</span>
          <h1>Manage students and issue verified certificates.</h1>
          <p>
            Sign in with your administrator account to create student profiles
            and register certificate hashes on-chain.
          </p>
        </div>

	        <form className="platform-form" onSubmit={handleSubmit} autoComplete="on">
          <label>
            Admin email
	            <input
	              type="email"
	              name="userMail"
	              value={formData.userMail}
	              onChange={handleChange}
	              autoComplete="username"
	              placeholder="admin@university.edu"
	              required
	            />
          </label>
          <label>
            Password
	            <input
	              type="password"
	              name="password"
	              value={formData.password}
	              onChange={handleChange}
	              autoComplete="current-password"
	              placeholder="Enter password"
	              required
	            />
          </label>
          {errorMessage && <p className="platform-alert">{errorMessage}</p>}
          <button className="platform-button" type="submit" disabled={isSubmitting}>
            {isSubmitting ? "Signing in..." : "Login as Admin"}
          </button>
        </form>

        <div className="auth-card__footer">
          <Link to="/">Back to landing page</Link>
        </div>
      </section>
    </main>
  );
}
