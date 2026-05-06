import { useContext, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";

import api from "../../api/api";
import { AuthContext } from "../../CustomHooks/Context/AuthProvider";

const emptyStudentForm = {
  full_name: "",
  registration_number: "",
  email: "",
  university_name: "",
  department: "",
  program_degree: "",
  password: "",
  phone_number: "",
};

const emptyIssueForm = {
  percentage: "",
  grade: "",
  issue_date: "",
  certificate_pdf: null,
  student_photo: null,
};

function extractErrorMessage(error, fallbackMessage) {
  const responseData = error?.response?.data;

  if (typeof responseData === "string" && responseData.trim()) {
    return responseData;
  }

  if (responseData?.description) {
    return responseData.description;
  }

  if (responseData?.message) {
    return responseData.message;
  }

  return fallbackMessage;
}

function shortenHash(value, startLength = 10, endLength = 6) {
  if (!value) {
    return null;
  }

  if (value.length <= startLength + endLength + 3) {
    return value;
  }

  return `${value.slice(0, startLength)}...${value.slice(-endLength)}`;
}

export default function AdminDashboard() {
  const { firstName, setToken } = useContext(AuthContext);
  const [students, setStudents] = useState([]);
  const [activeSection, setActiveSection] = useState("create");
  const [studentForm, setStudentForm] = useState(emptyStudentForm);
  const [issueForm, setIssueForm] = useState(emptyIssueForm);
  const [selectedStudentId, setSelectedStudentId] = useState("");
  const [searchValue, setSearchValue] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [pageMessage, setPageMessage] = useState("");
  const [isSavingStudent, setIsSavingStudent] = useState(false);
  const [isIssuingCertificate, setIsIssuingCertificate] = useState(false);

  const loadStudents = async () => {
    const response = await api.get("/admin/students");
    setStudents(response.data);
    if (!selectedStudentId && response.data.length > 0) {
      setSelectedStudentId(response.data[0].id);
    }
  };

  useEffect(() => {
    loadStudents().catch(() => {
      setPageMessage("Unable to load students from the backend.");
    });
  }, []);

  const visibleStudents = useMemo(() => {
    return students.filter((student) => {
      const matchesSearch = [
        student.full_name,
        student.email,
        student.registration_number,
        student.university_name,
      ]
        .join(" ")
        .toLowerCase()
        .includes(searchValue.toLowerCase());

      if (!matchesSearch) {
        return false;
      }

      if (statusFilter === "issued") {
        return Boolean(student.certificate);
      }

      if (statusFilter === "unissued") {
        return !student.certificate;
      }

      return true;
    });
  }, [searchValue, statusFilter, students]);

  const selectedStudent = students.find((student) => student.id === selectedStudentId);

  const handleStudentFieldChange = ({ target }) => {
    const fieldNameMap = {
      studentEmail: "email",
      studentPassword: "password",
    };
    const fieldName = fieldNameMap[target.name] || target.name;

    setStudentForm((current) => ({
      ...current,
      [fieldName]: target.value,
    }));
  };

  const handleIssueFieldChange = ({ target }) => {
    const value = target.type === "file" ? target.files[0] : target.value;
    setIssueForm((current) => ({
      ...current,
      [target.name]: value,
    }));
  };

  const handleLogout = () => {
    setToken(null);
  };

  const handleCopyValue = async (value, label) => {
    if (!value) {
      return;
    }

    try {
      await navigator.clipboard.writeText(value);
      setPageMessage(`${label} copied to clipboard.`);
    } catch (error) {
      setPageMessage(`Unable to copy ${label.toLowerCase()}.`);
    }
  };

  const handleCreateStudent = async (event) => {
    event.preventDefault();
    setPageMessage("");
    setIsSavingStudent(true);

    try {
      const response = await api.post("/admin/students", studentForm);
      setStudents((current) => [...current, response.data].sort((left, right) =>
        left.full_name.localeCompare(right.full_name)
      ));
      setSelectedStudentId(response.data.id);
      setStudentForm(emptyStudentForm);
      setActiveSection("view");
      setPageMessage("Student account created successfully.");
    } catch (error) {
      setPageMessage(extractErrorMessage(error, "Unable to create student account."));
    } finally {
      setIsSavingStudent(false);
    }
  };

  const handleIssueCertificate = async (event) => {
    event.preventDefault();
    setPageMessage("");

    if (!selectedStudentId) {
      setPageMessage("Select a student before issuing a certificate.");
      return;
    }

    if (typeof window.ethereum === "undefined") {
      setPageMessage("MetaMask is required to register the certificate on-chain.");
      return;
    }

    setIsIssuingCertificate(true);

    try {
      const accounts = await window.ethereum.request({
        method: "eth_requestAccounts",
      });

      const formData = new FormData();
      formData.append("account", accounts[0]);
      formData.append("percentage", issueForm.percentage);
      formData.append("grade", issueForm.grade);
      formData.append("issue_date", issueForm.issue_date);
      formData.append("certificate_pdf", issueForm.certificate_pdf);
      formData.append("student_photo", issueForm.student_photo);

      await api.post(
        `/admin/students/${selectedStudentId}/issue-certificate`,
        formData,
        {
          headers: {
            "Content-Type": "multipart/form-data",
          },
        }
      );

      await loadStudents();
      setIssueForm(emptyIssueForm);
      setActiveSection("view");
      setPageMessage("Certificate issued, hash registered, and QR code generated.");
    } catch (error) {
      setPageMessage(extractErrorMessage(error, "Unable to issue the certificate."));
    } finally {
      setIsIssuingCertificate(false);
    }
  };

  return (
    <main className="platform-shell platform-shell--dashboard">
      <header className="dashboard-header">
        <div>
          <span className="dashboard-header__eyebrow">Admin Dashboard</span>
          <h1>Academic certificate operations</h1>
          <p>
            Create student accounts, issue verified certificates, and monitor
            the public verification assets generated for each student.
          </p>
        </div>
        <div className="dashboard-header__actions">
          <span className="dashboard-pill">Signed in as {firstName || "Admin"}</span>
          <Link className="platform-link" to="/" onClick={handleLogout}>
            Logout
          </Link>
        </div>
      </header>

      {pageMessage && <p className="platform-alert platform-alert--wide">{pageMessage}</p>}

      <section className="dashboard-panel dashboard-panel--full">
        <div className="dashboard-panel__header">
          <h2>Admin Panel</h2>
          <p>Choose one action to work on. Only the selected section is shown.</p>
        </div>

        <div className="dashboard-switcher">
          <button
            className={`platform-button ${activeSection === "create" ? "" : "platform-button--secondary"}`}
            type="button"
            onClick={() => setActiveSection("create")}
          >
            Create Student Account
          </button>
          <button
            className={`platform-button ${activeSection === "issue" ? "" : "platform-button--secondary"}`}
            type="button"
            onClick={() => setActiveSection("issue")}
          >
            Issue Certificate
          </button>
          <button
            className={`platform-button ${activeSection === "view" ? "" : "platform-button--secondary"}`}
            type="button"
            onClick={() => setActiveSection("view")}
          >
            View Students
          </button>
        </div>
      </section>

      {activeSection === "create" && (
        <section className="dashboard-panel dashboard-panel--full">
          <div className="dashboard-panel__header">
            <h2>Create Student Account</h2>
            <p>Students are created by admin and later use the student portal to log in.</p>
          </div>
          <form
            className="platform-form platform-form--two-column"
            onSubmit={handleCreateStudent}
            autoComplete="off"
          >
            <label>
              Full name
              <input
                type="text"
                name="full_name"
                value={studentForm.full_name}
                onChange={handleStudentFieldChange}
                required
              />
            </label>
            <label>
              Student ID / registration number
              <input
                type="text"
                name="registration_number"
                value={studentForm.registration_number}
                onChange={handleStudentFieldChange}
                required
              />
            </label>
            <label>
              Email / username
                <input
                  type="email"
                  name="studentEmail"
                  value={studentForm.email}
                  onChange={handleStudentFieldChange}
                  autoComplete="off"
                  required
                />
            </label>
            <label>
              University name
              <input
                type="text"
                name="university_name"
                value={studentForm.university_name}
                onChange={handleStudentFieldChange}
                required
              />
            </label>
            <label>
              Department
              <input
                type="text"
                name="department"
                value={studentForm.department}
                onChange={handleStudentFieldChange}
                required
              />
            </label>
            <label>
              Program / degree
              <input
                type="text"
                name="program_degree"
                value={studentForm.program_degree}
                onChange={handleStudentFieldChange}
                required
              />
            </label>
            <label>
              Password
                <input
                  type="password"
                  name="studentPassword"
                  value={studentForm.password}
                  onChange={handleStudentFieldChange}
                  autoComplete="new-password"
                  required
                />
            </label>
            <label>
              Phone number
              <input
                type="text"
                name="phone_number"
                value={studentForm.phone_number}
                onChange={handleStudentFieldChange}
              />
            </label>
            <button className="platform-button" type="submit" disabled={isSavingStudent}>
              {isSavingStudent ? "Creating..." : "Create Student Account"}
            </button>
          </form>
        </section>
      )}

      {activeSection === "issue" && (
        <section className="dashboard-panel dashboard-panel--full">
          <div className="dashboard-panel__header">
            <h2>Issue Certificate</h2>
            <p>
              Select a student, upload the certificate assets, and register the
              certificate hash on the local blockchain.
            </p>
          </div>
          <form className="platform-form" onSubmit={handleIssueCertificate}>
            <label>
              Select student
              <select
                value={selectedStudentId}
                onChange={(event) => setSelectedStudentId(event.target.value)}
                required
              >
                <option value="">Choose a student</option>
                {students.map((student) => (
                  <option key={student.id} value={student.id}>
                    {student.full_name} - {student.registration_number}
                  </option>
                ))}
              </select>
            </label>

            {selectedStudent && (
              <div className="student-brief">
                <strong>{selectedStudent.full_name}</strong>
                <span>{selectedStudent.university_name}</span>
                <span>
                  {selectedStudent.department} / {selectedStudent.program_degree}
                </span>
              </div>
            )}

            <div className="platform-form platform-form--two-column">
              <label>
                Percentage
                <input
                  type="text"
                  name="percentage"
                  value={issueForm.percentage}
                  onChange={handleIssueFieldChange}
                  placeholder="e.g. 87%"
                  required
                />
              </label>
              <label>
                Grade
                <input
                  type="text"
                  name="grade"
                  value={issueForm.grade}
                  onChange={handleIssueFieldChange}
                  placeholder="e.g. A"
                  required
                />
              </label>
              <label>
                Issue date
                <input
                  type="date"
                  name="issue_date"
                  value={issueForm.issue_date}
                  onChange={handleIssueFieldChange}
                  required
                />
              </label>
              <label>
                Upload certificate PDF
                <input
                  type="file"
                  name="certificate_pdf"
                  accept="application/pdf"
                  onChange={handleIssueFieldChange}
                  required
                />
              </label>
              <label>
                Upload student photo
                <input
                  type="file"
                  name="student_photo"
                  accept="image/png,image/jpeg,image/webp"
                  onChange={handleIssueFieldChange}
                  required
                />
              </label>
            </div>

            <button className="platform-button" type="submit" disabled={isIssuingCertificate}>
              {isIssuingCertificate
                ? "Registering on blockchain..."
                : "Issue Certificate and Register Hash"}
            </button>
          </form>
        </section>
      )}

      {activeSection === "view" && (
        <section className="dashboard-panel dashboard-panel--full">
          <div className="dashboard-panel__header">
            <h2>View Students</h2>
            <p>
              Review issued and unissued student records with certificate status,
              blockchain hash, transaction hash, and QR code assets.
            </p>
          </div>

          <div className="dashboard-toolbar">
            <input
              type="search"
              value={searchValue}
              onChange={(event) => setSearchValue(event.target.value)}
              placeholder="Search by name, email, registration number, or university"
            />
            <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
              <option value="all">All Students</option>
              <option value="issued">Certificate Issued</option>
              <option value="unissued">Certificate Not Issued</option>
            </select>
          </div>

          <div className="table-shell">
            <table className="platform-table platform-table--students">
              <thead>
                <tr>
                  <th>Reg No</th>
                  <th>Full Name</th>
                  <th>Email</th>
                  <th>University</th>
                  <th>Department</th>
                  <th>Degree</th>
                  <th>Status</th>
                  <th>Certificate Hash</th>
                  <th>Transaction Hash</th>
                  <th>QR Code</th>
                </tr>
              </thead>
              <tbody>
                {visibleStudents.map((student) => (
                  <tr
                    key={student.id}
                    className={selectedStudentId === student.id ? "is-selected" : ""}
                  onClick={() => setSelectedStudentId(student.id)}
                >
                  <td>{student.registration_number || "-"}</td>
                  <td>
                    <strong>{student.full_name || "-"}</strong>
                  </td>
                  <td>{student.email || "-"}</td>
                  <td>{student.university_name || "-"}</td>
                  <td>{student.department || "-"}</td>
                  <td>{student.program_degree || "-"}</td>
                  <td>
                    <span className={`status-pill status-pill--${student.certificate_status}`}>
                      {student.certificate_status.replace("_", " ")}
                    </span>
                  </td>
                  <td>
                    {student.certificate?.certificate_hash ? (
                      <div className="hash-cell">
                        <code>{shortenHash(student.certificate.certificate_hash)}</code>
                        <button
                          className="table-copy-button"
                          type="button"
                          onClick={(event) => {
                            event.stopPropagation();
                            handleCopyValue(
                              student.certificate.certificate_hash,
                              "Certificate hash"
                            );
                          }}
                        >
                          Copy
                        </button>
                      </div>
                    ) : (
                      <span className="table-empty-value">Not issued yet</span>
                    )}
                  </td>
                  <td>
                    {student.certificate?.transaction_hash ? (
                      <div className="hash-cell">
                        <code>{shortenHash(student.certificate.transaction_hash)}</code>
                        <button
                          className="table-copy-button"
                          type="button"
                          onClick={(event) => {
                            event.stopPropagation();
                            handleCopyValue(
                              student.certificate.transaction_hash,
                              "Transaction hash"
                            );
                          }}
                        >
                          Copy
                        </button>
                      </div>
                    ) : (
                      <span className="table-empty-value">-</span>
                    )}
                  </td>
                  <td>
                    {student.certificate?.qr_code_url ? (
                      <a
                        href={student.certificate.qr_code_url}
                        target="_blank"
                        rel="noreferrer"
                        className="qr-table-link"
                        onClick={(event) => event.stopPropagation()}
                      >
                        <img
                          className="qr-preview"
                          src={student.certificate.qr_code_url}
                          alt={`${student.full_name} QR code`}
                        />
                        <span>Open QR</span>
                      </a>
                    ) : (
                      <span className="table-empty-value">-</span>
                    )}
                  </td>
                </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
