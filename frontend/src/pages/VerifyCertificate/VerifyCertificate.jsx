import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import api from "../../api/api";

let html5QrcodeClassPromise;

function extractHashFromValue(value) {
  if (!value) {
    return "";
  }

  const trimmedValue = value.trim();
  try {
    const parsedUrl = new URL(trimmedValue);
    if (parsedUrl.searchParams.get("hash")) {
      return parsedUrl.searchParams.get("hash");
    }

    const pathParts = parsedUrl.pathname.split("/").filter(Boolean);
    return pathParts[pathParts.length - 1] || trimmedValue;
  } catch (error) {
    return trimmedValue;
  }
}

async function getHtml5QrcodeClass() {
  if (!html5QrcodeClassPromise) {
    html5QrcodeClassPromise = import("html5-qrcode").then((module) => {
      if (module?.Html5Qrcode) {
        return module.Html5Qrcode;
      }
      throw new Error("QR scanner library is not available.");
    });
  }

  return html5QrcodeClassPromise;
}

export default function VerifyCertificate() {
  const [searchParams] = useSearchParams();
  const [verificationValue, setVerificationValue] = useState(
    searchParams.get("hash") || ""
  );
  const [scanMessage, setScanMessage] = useState("");
  const [result, setResult] = useState(null);
  const [isVerifying, setIsVerifying] = useState(false);
  const [cameraActive, setCameraActive] = useState(false);
  const [isDocumentsOpen, setIsDocumentsOpen] = useState(false);
  const scannerRef = useRef(null);
  const readerId = "qr-reader";
  const certificate = result?.certificate;
  const hasVerificationDocuments =
    result?.status === "valid" &&
    certificate &&
    (
      certificate.certificate_pdf_url ||
      certificate.student_photo_url
    );

  useEffect(() => {
    setVerificationValue(searchParams.get("hash") || "");
  }, [searchParams]);

  useEffect(() => {
    return () => {
      if (scannerRef.current?.isScanning) {
        scannerRef.current.stop().catch(() => undefined);
      }
    };
  }, []);

  const ensureScanner = async () => {
    if (!scannerRef.current) {
      const Html5QrcodeClass = await getHtml5QrcodeClass();
      scannerRef.current = new Html5QrcodeClass(readerId);
    }
    return scannerRef.current;
  };

  const stopCamera = async () => {
    if (scannerRef.current?.isScanning) {
      await scannerRef.current.stop();
    }
    setCameraActive(false);
  };

  const startCamera = async () => {
    setScanMessage("");
    setResult(null);

    try {
      const scanner = await ensureScanner();
      await scanner.start(
        { facingMode: "environment" },
        { fps: 10, qrbox: { width: 220, height: 220 } },
        async (decodedText) => {
          setVerificationValue(extractHashFromValue(decodedText));
          setScanMessage("QR code captured from the camera.");
          await stopCamera();
        }
      );
      setCameraActive(true);
    } catch (error) {
      setScanMessage("Unable to access the camera for QR scanning.");
    }
  };

  const handleQrUpload = async ({ target }) => {
    const file = target.files?.[0];
    if (!file) {
      return;
    }

    setScanMessage("");
    setResult(null);

    try {
      if (cameraActive) {
        await stopCamera();
      }

      const scanner = await ensureScanner();
      const decodedText = await scanner.scanFile(file, true);
      setVerificationValue(extractHashFromValue(decodedText));
      setScanMessage("QR code extracted from the uploaded image.");
    } catch (error) {
      setScanMessage("Could not decode a QR code from that image.");
    }
  };

  const handleVerify = async () => {
    const certificateHash = extractHashFromValue(verificationValue);
    if (!certificateHash) {
      setScanMessage("Enter a certificate hash or scan/upload a QR code first.");
      return;
    }

    setIsVerifying(true);
    setResult(null);
    setScanMessage("");
    setIsDocumentsOpen(false);

    try {
      const response = await api.get(`/public/verify/${certificateHash}`);
      setResult(response.data);
    } catch (error) {
      setResult(
        error.response?.data || {
          status: "invalid",
          message: "Verification request failed.",
        }
      );
    } finally {
      setIsVerifying(false);
    }
  };

  return (
    <>
      <main className="platform-shell platform-shell--dashboard platform-shell--verifier-page">
        <header className="dashboard-header dashboard-header--compact">
          <div>
            <span className="dashboard-header__eyebrow">Public Verifier</span>
            <h1>Verify a certificate by QR or hash.</h1>
            <p>
              Use the camera, upload a QR image, or enter a certificate hash to
              validate academic credentials against the local blockchain.
            </p>
          </div>
          <Link className="platform-link" to="/">
            Back to landing page
          </Link>
        </header>

        <section className="dashboard-grid dashboard-grid--verifier dashboard-grid--verifier-compact">
          <article className="dashboard-panel dashboard-panel--compact">
            <div className="dashboard-panel__header">
              <h2>Verification Methods</h2>
              <p>Choose one input method, then use the main verify button.</p>
            </div>

            <div className="verifier-stack">
              <div className="verifier-method">
                <h3>1. Scan QR code using camera</h3>
                <div id={readerId} className="qr-reader-shell" />
                <div className="download-actions">
                  {!cameraActive ? (
                    <button className="platform-button" type="button" onClick={startCamera}>
                      Start Camera Scan
                    </button>
                  ) : (
                    <button
                      className="platform-button platform-button--secondary"
                      type="button"
                      onClick={stopCamera}
                    >
                      Stop Camera
                    </button>
                  )}
                </div>
              </div>

              <div className="verifier-method">
                <h3>2. Upload QR code image</h3>
                <label className="upload-field">
                  <input
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleQrUpload}
                  />
                </label>
              </div>

              <div className="verifier-method">
                <h3>3. Enter certificate hash manually</h3>
                <input
                  type="text"
                  value={verificationValue}
                  onChange={(event) => setVerificationValue(event.target.value)}
                  placeholder="Paste certificate hash or verifier URL"
                />
              </div>
            </div>

            {scanMessage && <p className="platform-alert">{scanMessage}</p>}

            <button className="platform-button verifier-button" type="button" onClick={handleVerify}>
              {isVerifying ? "Verifying..." : "Verify Certificate"}
            </button>
          </article>

          <article className="dashboard-panel dashboard-panel--compact">
            <div className="dashboard-panel__header">
              <h2>Verification Result</h2>
              <p>Results show the current public state of the certificate.</p>
            </div>

            {!result && (
              <p className="verifier-empty">
                No verification result yet. Scan, upload, or enter a hash and
                click Verify Certificate.
              </p>
            )}

            {result && (
              <div className="verification-result">
                <span className={`status-pill status-pill--${result.status}`}>
                  {result.status.replace("_", " ")}
                </span>
                <p>{result.message || "Certificate lookup completed."}</p>

                {certificate && (
                  <div className="info-grid">
                    <div>
                      <span>Student name</span>
                      <strong>{certificate.student_name}</strong>
                    </div>
                    <div>
                      <span>University</span>
                      <strong>{certificate.university}</strong>
                    </div>
                    <div>
                      <span>Department</span>
                      <strong>{certificate.department}</strong>
                    </div>
                    <div>
                      <span>Degree / program</span>
                      <strong>{certificate.program_degree}</strong>
                    </div>
                    <div>
                      <span>Issue date</span>
                      <strong>{certificate.issue_date}</strong>
                    </div>
                    <div>
                      <span>Certificate hash</span>
                      <strong>{certificate.certificate_hash}</strong>
                    </div>
                    <div>
                      <span>Transaction hash</span>
                      <strong>{certificate.transaction_hash}</strong>
                    </div>
                    <div>
                      <span>Grade / percentage</span>
                      <strong>
                        {certificate.grade} / {certificate.percentage}
                      </strong>
                    </div>
                  </div>
                )}

                {hasVerificationDocuments && (
                  <div className="download-actions">
                    <button
                      className="platform-button"
                      type="button"
                      onClick={() => setIsDocumentsOpen(true)}
                    >
                      View Documents
                    </button>
                  </div>
                )}
              </div>
            )}
          </article>
        </section>
      </main>

      {isDocumentsOpen && certificate && (
        <div className="platform-modal-backdrop" onClick={() => setIsDocumentsOpen(false)}>
          <div
            className="platform-modal"
            onClick={(event) => event.stopPropagation()}
            role="dialog"
            aria-modal="true"
            aria-labelledby="verification-documents-title"
          >
            <div className="platform-modal__header">
              <div>
                <span className="dashboard-header__eyebrow">Verification Documents</span>
                <h2 id="verification-documents-title">Available student documents</h2>
              </div>
              <button
                className="platform-link platform-link--button"
                type="button"
                onClick={() => setIsDocumentsOpen(false)}
              >
                Close
              </button>
            </div>

            <p className="platform-modal__copy">
              Download the public files attached to this verified certificate.
            </p>

            <div className="download-actions">
              {certificate.certificate_pdf_url ? (
                <a
                  className="platform-button"
                  href={certificate.certificate_pdf_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download Certificate PDF
                </a>
              ) : (
                <span className="platform-file-missing">Certificate PDF is not available.</span>
              )}

              {certificate.student_photo_url ? (
                <a
                  className="platform-button platform-button--secondary"
                  href={certificate.student_photo_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download Student Photo
                </a>
              ) : (
                <span className="platform-file-missing">Student photo is not available.</span>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
