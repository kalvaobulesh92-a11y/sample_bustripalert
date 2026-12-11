import React, { useCallback, useEffect, useState } from "react";
import api, { extractErrorMessage } from "../../services/api";
import { ErrorAlert, LoadingSpinner, StatusBadge, SuccessAlert } from "../../components/CommonUI";

export default function OperatorProfilePage() {
  const [profile, setProfile] = useState(null);
  const [locations, setLocations] = useState({ states: [], districts: [], cities: [] });
  const [requests, setRequests] = useState([]);
  const [pickupForm, setPickupForm] = useState({
    name: "",
    state: "",
    district: "",
    city: "",
    address: "",
    latitude: "",
    longitude: "",
    change_reason: "",
  });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [coordEdit, setCoordEdit] = useState(null);

  const load = useCallback(async () => {
    try {
      const [pRes, lRes, rRes] = await Promise.all([
        api.get("/operator/profile/"),
        api.get("/geography/locations/"),
        api.get("/geography/my-requests/"),
      ]);
      setProfile(pRes.data);
      setLocations(lRes.data);
      setRequests(rRes.data?.results || rRes.data || []);
      if (lRes.data.states?.length && !pickupForm.state) {
        const stId = String(lRes.data.states[0].id);
        const dist = lRes.data.districts?.find((d) => String(d.state) === stId);
        const city = lRes.data.cities?.find((c) => String(c.district) === String(dist?.id));
        setPickupForm((prev) => ({
          ...prev,
          state: stId,
          district: dist ? String(dist.id) : "",
          city: city ? String(city.id) : "",
        }));
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submitCustomPickup = async (e) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    try {
      await api.post("/geography/stops/custom-request/", {
        ...pickupForm,
        state: Number(pickupForm.state),
        district: Number(pickupForm.district),
        city: pickupForm.city ? Number(pickupForm.city) : null,
        latitude: Number(pickupForm.latitude),
        longitude: Number(pickupForm.longitude),
      });
      setSuccess("Custom pickup point submitted for Admin review.");
      setPickupForm((p) => ({ ...p, name: "", address: "", latitude: "", longitude: "", change_reason: "" }));
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  const submitCoordUpdate = async (e) => {
    e.preventDefault();
    if (!coordEdit) return;
    setError("");
    setSuccess("");
    try {
      await api.patch(`/geography/stops/${coordEdit.bus_stop}/request-coordinate-change/`, {
        latitude: Number(coordEdit.latitude),
        longitude: Number(coordEdit.longitude),
        change_reason: coordEdit.reason || "Operator coordinate update",
      });
      setSuccess("Coordinate change submitted for admin re-approval.");
      setCoordEdit(null);
      load();
    } catch (err) {
      setError(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingSpinner label="Loading operator profile..." />;

  return (
    <div>
      <h1 style={{ marginTop: 0 }}>Operator Profile & Custom Pickup Points</h1>
      <ErrorAlert message={error} onRetry={load} />
      <SuccessAlert message={success} />

      <div className="grid grid-2" style={{ alignItems: "start" }}>
        <div className="card">
          <h3 style={{ marginTop: 0 }}>Company Details</h3>
          <p><strong>Company:</strong> {profile?.company_name}</p>
          <p><strong>License:</strong> {profile?.license_number || "N/A"}</p>
          <p><strong>Contact Phone:</strong> {profile?.contact_phone}</p>
          <p><strong>Verification Status:</strong> <StatusBadge status={profile?.verification_status} /></p>
        </div>

        <form onSubmit={submitCustomPickup} className="card">
          <h3 style={{ marginTop: 0 }}>Request Custom Pickup Point</h3>
          <p style={{ fontSize: "0.85rem", color: "var(--text-muted)" }}>
            Submitted pickup points require Admin review before becoming selectable for customers.
          </p>
          <div className="form-group">
            <label className="form-label" htmlFor="cp-name">Pickup Point Name</label>
            <input id="cp-name" className="form-control" required value={pickupForm.name} onChange={(e) => setPickupForm({ ...pickupForm, name: e.target.value })} />
          </div>
          <div className="grid grid-3">
            <div className="form-group">
              <label className="form-label" htmlFor="cp-state">State</label>
              <select id="cp-state" className="form-control" value={pickupForm.state} onChange={(e) => setPickupForm({ ...pickupForm, state: e.target.value })}>
                {locations.states.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="cp-dist">District</label>
              <select id="cp-dist" className="form-control" value={pickupForm.district} onChange={(e) => setPickupForm({ ...pickupForm, district: e.target.value })}>
                {locations.districts.filter((d) => String(d.state) === String(pickupForm.state)).map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="cp-city">City</label>
              <select id="cp-city" className="form-control" value={pickupForm.city} onChange={(e) => setPickupForm({ ...pickupForm, city: e.target.value })}>
                <option value="">Optional</option>
                {locations.cities.filter((c) => String(c.district) === String(pickupForm.district)).map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="grid grid-2">
            <div className="form-group">
              <label className="form-label" htmlFor="cp-lat">Latitude</label>
              <input id="cp-lat" type="number" step="0.000001" className="form-control" required value={pickupForm.latitude} onChange={(e) => setPickupForm({ ...pickupForm, latitude: e.target.value })} />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="cp-lng">Longitude</label>
              <input id="cp-lng" type="number" step="0.000001" className="form-control" required value={pickupForm.longitude} onChange={(e) => setPickupForm({ ...pickupForm, longitude: e.target.value })} />
            </div>
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="cp-addr">Address / Landmark</label>
            <input id="cp-addr" className="form-control" value={pickupForm.address} onChange={(e) => setPickupForm({ ...pickupForm, address: e.target.value })} />
          </div>
          <button type="submit" className="btn btn-primary">Submit for Admin Approval</button>
        </form>
      </div>

      {requests.length > 0 && (
        <div className="card" style={{ marginTop: "1.25rem" }}>
          <h3 style={{ marginTop: 0 }}>My Location Approval Requests</h3>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Proposed Name</th>
                  <th>Coordinates</th>
                  <th>Status</th>
                  <th>Review Notes</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {requests.map((r) => (
                  <tr key={r.id}>
                    <td>{r.proposed_name}</td>
                    <td>{r.proposed_latitude}, {r.proposed_longitude}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td>{r.review_notes || "--"}</td>
                    <td>
                      <button
                        type="button"
                        className="btn btn-sm btn-outline"
                        onClick={() =>
                          setCoordEdit({
                            bus_stop: r.bus_stop,
                            name: r.proposed_name,
                            latitude: r.proposed_latitude,
                            longitude: r.proposed_longitude,
                            reason: "",
                          })
                        }
                      >
                        Update Coordinates
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {coordEdit && (
            <form onSubmit={submitCoordUpdate} style={{ marginTop: "1rem", paddingTop: "1rem", borderTop: "1px solid var(--border-color)" }}>
              <h4>Request Coordinate Re-Approval for {coordEdit.name}</h4>
              <div className="grid grid-3">
                <input className="form-control" type="number" step="0.000001" required value={coordEdit.latitude} onChange={(e) => setCoordEdit({ ...coordEdit, latitude: e.target.value })} placeholder="New Latitude" />
                <input className="form-control" type="number" step="0.000001" required value={coordEdit.longitude} onChange={(e) => setCoordEdit({ ...coordEdit, longitude: e.target.value })} placeholder="New Longitude" />
                <input className="form-control" value={coordEdit.reason} onChange={(e) => setCoordEdit({ ...coordEdit, reason: e.target.value })} placeholder="Reason for coordinate update" />
              </div>
              <div style={{ display: "flex", gap: "0.5rem", marginTop: "0.6rem" }}>
                <button type="submit" className="btn btn-sm btn-primary">Submit Re-Approval Request</button>
                <button type="button" className="btn btn-sm btn-secondary" onClick={() => setCoordEdit(null)}>Cancel</button>
              </div>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
