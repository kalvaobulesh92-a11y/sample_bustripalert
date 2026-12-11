import React, { useState } from "react";
import { SuccessAlert } from "../../components/CommonUI";

export default function ContactPage() {
  const [submitted, setSubmitted] = useState(false);
  const [form, setForm] = useState({ name: "", email: "", message: "" });

  const handleSubmit = (e) => {
    e.preventDefault();
    setSubmitted(true);
  };

  return (
    <div className="container" style={{ paddingTop: "2.5rem", maxWidth: "680px" }}>
      <div className="card">
        <h1 style={{ marginTop: 0 }}>Contact BusTripAlert</h1>
        <p style={{ color: "var(--text-secondary)" }}>
          Initial coverage: Hyderabad, Telangana & Andhra Pradesh. For active booking support, please sign in and use the Customer Support ticket desk.
        </p>
        {submitted && (
          <SuccessAlert message="Inquiry recorded locally. Registered passengers can track real support tickets inside their Customer Support dashboard." />
        )}
        <form onSubmit={handleSubmit}>
          <div className="form-group">
            <label className="form-label" htmlFor="contact-name">Your Name</label>
            <input id="contact-name" className="form-control" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="contact-email">Email</label>
            <input id="contact-email" type="email" className="form-control" required value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="contact-msg">Message</label>
            <textarea id="contact-msg" rows={4} className="form-control" required value={form.message} onChange={(e) => setForm({ ...form, message: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-primary">Send Message</button>
        </form>
      </div>
    </div>
  );
}
