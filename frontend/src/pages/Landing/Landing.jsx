import { Link } from "react-router-dom";

const entryCards = [
  {
    title: "Login as Admin",
    description:
      "Create student records, issue certificates, register hashes on-chain, and generate QR verification assets.",
    buttonLabel: "Open Admin Portal",
    to: "/admin/login",
  },
  {
    title: "Login as Student",
    description:
      "Access your academic profile, view certificate status, and download your certificate PDF, photo, and QR code.",
    buttonLabel: "Open Student Portal",
    to: "/student/login",
  },
  {
    title: "Verifier",
    description:
      "Verify a certificate using a live camera scan, uploaded QR image, or manual hash lookup against the blockchain.",
    buttonLabel: "Open Verifier",
    to: "/verifier",
  },
];

export default function LandingPage() {
  return (
    <main className="platform-shell platform-shell--public">
      <section className="hero">
        <div className="hero__eyebrow">Academic Certificate Verification Platform</div>
        <h1 className="hero__title">Verify academic credentials with a cleaner workflow.</h1>
        <p className="hero__description">
          A public-first portal for administrators, students, and third-party
          verifiers built on MySQL, Flask, React, and Hardhat.
        </p>
      </section>

      <section className="entry-grid">
        {entryCards.map((card) => (
          <article key={card.title} className="entry-card">
            <div className="entry-card__badge">{card.title.split(" ").slice(-1)[0]}</div>
            <h2>{card.title}</h2>
            <p>{card.description}</p>
            <Link className="platform-button" to={card.to}>
              {card.buttonLabel}
            </Link>
          </article>
        ))}
      </section>
    </main>
  );
}
