import { useContext, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import api from "../../api/api";
import { AuthContext } from "../../CustomHooks/Context/AuthProvider";

export default function StudentLoginPage() {
  const navigate = useNavigate();
  const { authenticated, setToken, userRole } = useContext(AuthContext);
  const [formData, setFormData] = useState({
    userMail: "",
    password: "",
  });
  const [errorMessage, setErrorMessage] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (authenticated && ["student", "user"].includes(userRole)) {
      navigate("/student/dashboard", { replace: true });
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
      const response = await api.post("/login", formData);
      setToken(response.data.token);
    } catch (error) {
      setErrorMessage(
        error.response?.data?.message || "Student login failed. Check your credentials."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main className="platform-shell platform-shell--form">
      <section className="auth-card">
        <div className="auth-card__intro">
          <span className="auth-card__eyebrow">Student Portal</span>
          <h1>Access your issued academic certificate.</h1>
          <p>
            Student accounts are created by an administrator. Sign in to view
            your academic details and download your certificate assets.
          </p>
        </div>

	        <form className="platform-form" onSubmit={handleSubmit} autoComplete="on">
          <label>
            Student email
	            <input
	              type="email"
	              name="userMail"
	              value={formData.userMail}
	              onChange={handleChange}
	              autoComplete="username"
	              placeholder="student@university.edu"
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
            {isSubmitting ? "Signing in..." : "Login as Student"}
          </button>
        </form>

        <div className="auth-card__footer">
          <Link to="/">Back to landing page</Link>
        </div>
      </section>
    </main>
  );
}
