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
  const [uploadedFileName, setUploadedFileName] = useState("");
  const scannerRef = useRef(null);
  const readerId = "qr-reader";
  const certificate = result?.certificate;
  const hasVerificationDocuments =
    result?.status === "valid" &&
    certificate &&
    (
      certificate.certificate_pdf_url ||
      certificate.transcript_pdf_url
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

  const verifyCertificateHash = async (rawValue, successMessage) => {
    const certificateHash = extractHashFromValue(rawValue);
    if (!certificateHash) {
      setScanMessage("Enter a certificate hash or scan/upload a QR code first.");
      return;
    }

    setVerificationValue(certificateHash);
    setIsVerifying(true);
    setResult(null);
    setIsDocumentsOpen(false);
    setScanMessage(successMessage || "");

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
          const extractedHash = extractHashFromValue(decodedText);
          await stopCamera();
          await verifyCertificateHash(
            extractedHash,
            "QR code captured from the camera. Verifying now."
          );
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
    setUploadedFileName(file.name);

    setScanMessage("");
    setResult(null);

    try {
      if (cameraActive) {
        await stopCamera();
      }

      const scanner = await ensureScanner();
      const decodedText = await scanner.scanFile(file, true);
      await verifyCertificateHash(
        extractHashFromValue(decodedText),
        "QR code extracted from the uploaded image. Verifying now."
      );
    } catch (error) {
      setScanMessage("Could not decode a QR code from that image.");
    }
  };

  const handleVerify = async () => {
    await verifyCertificateHash(verificationValue, "");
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

        <section className="verifier-layout">
          <article className="dashboard-panel dashboard-panel--compact dashboard-panel--full">
            <div className="dashboard-panel__header">
              <h2>Verification Methods</h2>
              <p>Camera and upload verify automatically. Manual hash uses the button.</p>
            </div>

            <div className="verifier-methods-grid">
              <div className="verifier-method">
                <span className="verifier-method__step">1. Live Camera Scan</span>
                <h3>Scan a printed or on-screen QR code</h3>
                <div className="qr-reader-shell">
                  {!cameraActive && (
                    <div className="verifier-placeholder">
                      <strong>Camera ready</strong>
                    </div>
                  )}
                  <div id={readerId} className="qr-reader-shell__viewport" />
                </div>
                <div className="verifier-method__footer">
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
                <span className="verifier-method__step">2. Upload QR Image</span>
                <h3>Use a saved screenshot or QR image</h3>
                <label className="upload-field verifier-upload-field" htmlFor="verifier-qr-upload">
                  <input
                    id="verifier-qr-upload"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={handleQrUpload}
                  />
                  <span className="platform-button platform-button--secondary">
                    Choose QR Image
                  </span>
                  <small>{uploadedFileName || "PNG, JPG, or WEBP accepted"}</small>
                </label>
                <div className="verifier-placeholder verifier-placeholder--compact">
                  <strong>Auto verify</strong>
                </div>
              </div>

              <div className="verifier-method">
                <span className="verifier-method__step">3. Manual Hash Entry</span>
                <h3>Verify by certificate hash or verifier URL</h3>
                <div className="verifier-manual">
                  <input
                    type="text"
                    value={verificationValue}
                    onChange={(event) => setVerificationValue(event.target.value)}
                    placeholder="Paste certificate hash or verifier URL"
                  />
                  <button className="platform-button verifier-button" type="button" onClick={handleVerify}>
                    {isVerifying ? "Verifying..." : "Verify Certificate"}
                  </button>
                </div>
              </div>
            </div>

            {scanMessage && <p className="platform-alert verifier-feedback">{scanMessage}</p>}
          </article>

          <article className="dashboard-panel dashboard-panel--compact dashboard-panel--full">
            <div className="dashboard-panel__header">
              <h2>Verification Result</h2>
              <p>Results show the current public state of the certificate.</p>
            </div>

            {!result && (
              <p className="verifier-empty">
                No verification result yet. Scan a QR code, upload a QR image, or enter a hash manually.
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

              {certificate.transcript_pdf_url ? (
                <a
                  className="platform-button platform-button--secondary"
                  href={certificate.transcript_pdf_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Download Official Transcript
                </a>
              ) : (
                <span className="platform-file-missing">Official transcript is not available.</span>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
