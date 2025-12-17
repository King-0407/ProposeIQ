import React from "react";

export default function RfpList({ rfps = [], onRefresh }) {
  // sort by created_at (newest first)
  const sorted = [...rfps].sort((a, b) => {
    const da = new Date(a.created_at || 0).getTime();
    const db = new Date(b.created_at || 0).getTime();
    return db - da;
  });

  const top3 = sorted.slice(0, 3);
  const other = sorted.slice(3);

  const formatDeadline = (d) => {
    if (!d) return "Not specified";
    const dt = new Date(d);
    if (isNaN(dt.getTime())) return d; // already human text
    return dt.toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    });
  };

  return (
    <div style={{ padding: "0 24px 40px", maxWidth: "1100px", margin: "0 auto" }}>
      {/* Top 3 section */}
      <section style={{ marginTop: "40px" }}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: "16px",
          }}
        >
          <h2 style={{ margin: 0 }}>
            Top 3 RFPs (Automatically Sent to Technical)
          </h2>

          <button
            type="button"
            onClick={onRefresh}
            style={{
              padding: "6px 16px",
              borderRadius: "999px",
              border: "1px solid #e5e7eb",
              background: "#fff",
              cursor: "pointer",
            }}
          >
            Refresh
          </button>
        </div>

        {top3.length === 0 && (
          <p style={{ color: "#6b7280" }}>No RFPs found yet.</p>
        )}

        {top3.map((rfp, index) => (
          <div
            key={rfp._id || index}
            style={{
              borderRadius: "16px",
              border: "1px solid #e5e7eb",
              background: "#f9fafb",
              padding: "20px 24px",
              marginBottom: "16px",
              display: "flex",
              justifyContent: "space-between",
              alignItems: "flex-start",
              gap: "16px",
            }}
          >
            <div style={{ flex: 1 }}>
              <h3 style={{ marginTop: 0 }}>
                {index + 1}. {rfp.project_title || "Untitled RFP"}
              </h3>
              <p style={{ margin: 0, fontWeight: 600 }}>
                Buyer:{" "}
                <span style={{ fontWeight: 400 }}>
                  {rfp.buyer_name || "Unknown buyer"}
                </span>
              </p>
              <p style={{ marginTop: "6px", marginBottom: "6px" }}>
                {rfp.scope_short ||
                  "No short scope description available for this RFP."}
              </p>
              <p style={{ margin: 0, fontSize: "0.9rem", color: "#4b5563" }}>
                <strong>Deadline:</strong> {formatDeadline(rfp.submission_deadline)}
                {"  |  "}
                <strong>Budget:</strong>{" "}
                {rfp.budget || "Not provided"}
              </p>
              {rfp.url && (
                <p style={{ marginTop: "8px", fontSize: "0.9rem" }}>
                  <a href={rfp.url} target="_blank" rel="noreferrer">
                    View Source →
                  </a>
                </p>
              )}
            </div>

            <div>
              <span
                style={{
                  display: "inline-block",
                  padding: "6px 14px",
                  borderRadius: "999px",
                  background: "#e0efff",
                  color: "#2563eb",
                  fontSize: "0.85rem",
                  fontWeight: 500,
                  whiteSpace: "nowrap",
                }}
              >
                {rfp.status === "SENT_TO_TECHNICAL"
                  ? "Sent to Technical Agent"
                  : "Processing…"}
              </span>
            </div>
          </div>
        ))}
      </section>

      {/* Other RFPs section */}
      <section style={{ marginTop: "40px" }}>
        <h3>Other RFPs Detected</h3>
        {other.length === 0 && (
          <p style={{ color: "#6b7280" }}>No additional RFPs detected yet.</p>
        )}

        {other.map((rfp, index) => (
          <div
            key={rfp._id || `other-${index}`}
            style={{
              borderRadius: "12px",
              border: "1px solid #e5e7eb",
              padding: "14px 18px",
              marginBottom: "10px",
            }}
          >
            <h4 style={{ marginTop: 0, marginBottom: "4px" }}>
              {rfp.project_title || "Untitled RFP"}
            </h4>
            <p style={{ margin: 0, fontSize: "0.9rem" }}>
              <strong>Buyer:</strong> {rfp.buyer_name || "Unknown buyer"}
            </p>
            <p style={{ margin: "4px 0 0", fontSize: "0.85rem", color: "#4b5563" }}>
              Deadline: {formatDeadline(rfp.submission_deadline)} | Budget:{" "}
              {rfp.budget || "Not provided"}
            </p>
          </div>
        ))}
      </section>
    </div>
  );
}
