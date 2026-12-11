import React, { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge } from "../../components/CommonUI";

export default function OperatorBusFormPage({ mode = "create" }) {
  const { id } = useParams();
  const navigate = useNavigate();
  const [busTypes, setBusTypes] = useState([]);
  const [busData, setBusData] = useState(null);
  const [form, setForm] = useState({
    bus_name: "",
    bus_number: "",
    registration_number: "",
    bus_type: "",
    seat_layout_type: "2+2",
    total_seats: 32,
    custom_seat_numbers_text: "",
    amenities_text: "AC, GPS Protection, Charging Port",
  });
  const [loading, setLoading] = useState(mode !== "create");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/operator/bus-types/").then((res) => setBusTypes(res.data || [])).catch(() => {});
    if (mode !== "create" && id) {
      api
        .get(`/operator/buses/${id}/`)
        .then((res) => {
          const b = res.data;
          setBusData(b);
          setForm({
            bus_name: b.bus_name,
            bus_number: b.bus_number,
            registration_number: b.registration_number,
            bus_type: b.bus_type || "",
            seat_layout_type: b.seat_layout_type,
            total_seats: b.total_seats,
            custom_seat_numbers_text: (b.seats || []).map((s) => s.seat_number).join(", "),
            amenities_text: (b.amenities || []).join(", "),
          });
        })
        .catch((err) => setError(extractErrorMessage(err)))
        .finally(() => setLoading(false));
    }
  }, [id, mode]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSaving(true);
    try {
      const payload = {
        bus_name: form.bus_name.trim(),
        bus_number: form.bus_number.trim(),
        registration_number: form.registration_number.trim(),
        bus_type: form.bus_type || null,
        seat_layout_type: form.seat_layout_type,
        total_seats: Number(form.total_seats),
        amenities: form.amenities_text.split(",").map((a) => a.trim()).filter(Boolean),
      };
      const customList = form.custom_seat_numbers_text
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean);
      if (customList.length > 0) {
        payload.custom_seat_numbers = customList;
      }

      if (mode === "edit") {
        await api.patch(`/operator/buses/${id}/`, payload);
      } else {
        await api.post("/operator/buses/", payload);
      }
      navigate("/operator/fleet");
    } catch (err) {
      setError(extractErrorMessage(err, "Failed to save bus."));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingSpinner label="Loading bus..." />;

  if (mode === "details" && busData) {
    return (
      <div style={{ maxWidth: "780px" }}>
        <Link to="/operator/fleet" className="btn btn-sm btn-outline" style={{ marginBottom: "1rem" }}>
          Back to Fleet
        </Link>
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <h1 style={{ margin: 0 }}>{busData.bus_name}</h1>
            <StatusBadge status={busData.verification_status} />
          </div>
          <p><strong>Bus Number:</strong> {busData.bus_number} &middot; <strong>Registration:</strong> {busData.registration_number}</p>
          <p><strong>Seat Layout:</strong> {busData.seat_layout_type} &middot; <strong>Total Seats:</strong> {busData.total_seats}</p>
          <p><strong>Configured Seats:</strong> {(busData.seats || []).map((s) => s.seat_number).join(", ")}</p>
          <Link to={`/operator/fleet/${busData.id}/edit`} className="btn btn-primary">Edit Bus</Link>
        </div>
      </div>
    );
  }

  return (
    <div style={{ maxWidth: "680px" }}>
      <h1 style={{ marginTop: 0 }}>{mode === "edit" ? "Edit Bus" : "Add New Bus"}</h1>
      <ErrorAlert message={error} />
      <form onSubmit={handleSubmit} className="card">
        <div className="form-group">
          <label className="form-label" htmlFor="bus-name">Bus Name</label>
          <input id="bus-name" className="form-control" required value={form.bus_name} onChange={(e) => setForm({ ...form, bus_name: e.target.value })} />
        </div>
        <div className="grid grid-2">
          <div className="form-group">
            <label className="form-label" htmlFor="bus-no">Bus Number</label>
            <input id="bus-no" className="form-control" required value={form.bus_number} onChange={(e) => setForm({ ...form, bus_number: e.target.value })} />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="reg-no">Registration Number</label>
            <input id="reg-no" className="form-control" required value={form.registration_number} onChange={(e) => setForm({ ...form, registration_number: e.target.value })} />
          </div>
        </div>
        <div className="grid grid-3">
          <div className="form-group">
            <label className="form-label" htmlFor="bus-type">Bus Type</label>
            <select id="bus-type" className="form-control" value={form.bus_type} onChange={(e) => setForm({ ...form, bus_type: e.target.value })}>
              <option value="">Select Bus Type</option>
              {busTypes.map((bt) => (
                <option key={bt.id} value={bt.id}>{bt.name}</option>
              ))}
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="bus-layout">Seat Layout</label>
            <select id="bus-layout" className="form-control" value={form.seat_layout_type} onChange={(e) => setForm({ ...form, seat_layout_type: e.target.value })}>
              <option value="2+2">2+2 Layout</option>
              <option value="2+1">2+1 Layout</option>
            </select>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="bus-seats">Total Seats (4–80)</label>
            <input id="bus-seats" type="number" min={4} max={80} className="form-control" required value={form.total_seats} onChange={(e) => setForm({ ...form, total_seats: e.target.value })} />
          </div>
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="custom-seats">Custom Seat Numbers (comma-separated, optional — must match Total Seats if provided)</label>
          <textarea id="custom-seats" rows={2} className="form-control" placeholder="Leave blank for auto-generated 1A, 1B..." value={form.custom_seat_numbers_text} onChange={(e) => setForm({ ...form, custom_seat_numbers_text: e.target.value })} />
        </div>
        <div className="form-group">
          <label className="form-label" htmlFor="bus-amenities">Amenities (comma-separated)</label>
          <input id="bus-amenities" className="form-control" value={form.amenities_text} onChange={(e) => setForm({ ...form, amenities_text: e.target.value })} />
        </div>
        <div style={{ display: "flex", gap: "0.6rem" }}>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? "Saving..." : mode === "edit" ? "Update Bus" : "Save Bus"}
          </button>
          <Link to="/operator/fleet" className="btn btn-secondary">Cancel</Link>
        </div>
      </form>
    </div>
  );
}
