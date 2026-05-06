import { useEffect, useState } from "react";
import jwtDecode from "jwt-decode";

function readStoredToken() {
  return localStorage.getItem("appCertificate");
}

function decodeToken(token) {
  if (!token) {
    return null;
  }

  try {
    return jwtDecode(token);
  } catch (error) {
    return null;
  }
}

function isTokenValid(decodedToken) {
  if (!decodedToken?.exp) {
    return false;
  }
  return decodedToken.exp > Date.now() / 1000;
}

function useAuthenticator() {
  const [token, setTokenState] = useState(readStoredToken());
  const [authenticated, setAuthenticated] = useState(false);
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [userId, setUserId] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [userRole, setUserRole] = useState("");

  const syncAuthState = (nextToken) => {
    const decodedToken = decodeToken(nextToken);

    if (!isTokenValid(decodedToken)) {
      setAuthenticated(false);
      setFirstName("");
      setLastName("");
      setUserId("");
      setUserEmail("");
      setUserRole("");
      if (nextToken) {
        localStorage.removeItem("appCertificate");
      }
      return;
    }

    setAuthenticated(true);
    setFirstName(decodedToken.first_name || decodedToken.user_name || "");
    setLastName(decodedToken.last_name || "");
    setUserId(decodedToken.user_id || "");
    setUserEmail(decodedToken.user_email || "");
    setUserRole(decodedToken.role || "");
  };

  const setToken = (nextToken) => {
    if (nextToken) {
      localStorage.setItem("appCertificate", nextToken);
      setTokenState(nextToken);
      syncAuthState(nextToken);
      return nextToken;
    }

    localStorage.removeItem("appCertificate");
    setTokenState(null);
    syncAuthState(null);
    return null;
  };

  useEffect(() => {
    syncAuthState(token);
  }, [token]);

  return {
    token,
    authenticated,
    firstName,
    lastName,
    userId,
    userEmail,
    userRole,
    setAuthenticated,
    setToken,
  };
}

export default useAuthenticator;
