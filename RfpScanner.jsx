import React, { useState, useEffect } from "react";

export default function RfpScanner({ onRfpProcessed }) {
  const [url, setUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");

  const [catalogFile, setCatalogFile] = useState(null);
  const [catalogStatus, setCatalogStatus] = useState("");
  const [catalogInfo, setCatalogInfo] = useState({
    has_catalog: false,
    total_products: 0,
  });

  // ---------- Load catalogue status on page load ----------
  const fetchCatalogStatus = async () => {
    try {
      const res = await fetch("http://127.0.0.1:5000/catalog/status");
      const data = await res.json();
      if (res.ok) {
        setCatalogInfo(data);
      }
    } catch (err) {
      console.error("Failed to load catalog status", err);
    }
  };

  useEffect(() => {
    fetchCatalogStatus();
  }, []);

  // ---------- Upload or Replace catalogue ----------
  const handleCatalogUpload = async (replaceFlag) => {
    if (!catalogFile && !replaceFlag) {
      setCatalogStatus("Please choose a CSV file first.");
      return;
    }

    setCatalogStatus(
      replaceFlag
        ? "Replacing existing catalogue..."
        : "Uploading catalogue..."
    );

    const formData = new FormData();
    if (catalogFile) {
      formData.append("file", catalogFile);
    }

    try {
      const res = await fetch(
        `http://127.0.0.1:5000/catalog/upload?replace=${
          replaceFlag ? "true" : "false"
        }`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await res.json();

      if (res.ok) {
        const total = data.total_products || 0;
        const inserted = data.inserted || 0;

        setCatalogInfo({
          has_catalog: total > 0,
          total_products: total,
        });

        if (replaceFlag && !catalogFile) {
          setCatalogStatus("Catalogue cleared.");
        } else if (inserted === 0) {
          setCatalogStatus(
            "No valid product rows found. Please check your CSV columns."
          );
        } else {
          setCatalogStatus(
            `${replaceFlag ? "Catalogue replaced." : "Catalogue updated."} ${inserted} products stored (total ${total}).`
          );
        }
      } else {
        setCatalogStatus(data.error || "Upload failed.");
      }
    } catch (err) {
      console.error(err);
      setCatalogStatus("Failed to connect to backend.");
    }
  };

  // ---------- Scan RFP URL ----------
  const handleScan = async () => {
    if (!url.trim()) {
      setError("Please enter a valid URL.");
      return;
    }

    setLoading(true);
    setError("");
    setMessage("");

    try {
      const response = await fetch("http://127.0.0.1:5000/rfps/detect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });

      const data = await response.json();

      if (response.ok) {
        setMessage("RFP processed and prioritized successfully.");
        setUrl("");

        // 🔁 Tell parent (App) to refresh list.
        // This does NOT navigate or scroll.
        if (typeof onRfpProcessed === "function") {
          onRfpProcessed();
        }
      } else {
        setError(data.error || "Something went wrong.");
      }
    } catch (err) {
      setError("Failed to connect to backend.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: "40px 24px", maxWidth: "900px", margin: "0 auto" }}>
      <h2>Sales Agent — RFP URL Scanner</h2>
      <p>
        Step 1: Upload your company catalogue once. Step 2: Paste RFP URLs to
        auto-prioritize and send to Technical Agent.
      </p>

      {/* Catalogue upload block */}
      <div
        style={{
          marginTop: "16px",
          marginBottom: "24px",
          padding: "20px",
          borderRadius: "12px",
          border: "1px solid #e5e7eb",
          background: "#f9fafb",
        }}
      >
        <h3 style={{ marginTop: 0, fontSize: "1rem" }}>
          Upload Product Catalogue (CSV)
        </h3>

        <p style={{ fontSize: "0.9rem", color: "#4b5563", marginTop: "4px" }}>
          Current catalogue:{" "}
          {catalogInfo.has_catalog
            ? `${catalogInfo.total_products} products available for matching.`
            : "no catalogue uploaded yet."}
        </p>

        <input
          type="file"
          accept=".csv"
          onChange={(e) => {
            setCatalogFile(e.target.files[0] || null);
            setCatalogStatus("");
          }}
          style={{ marginTop: "8px" }}
        />

        <div style={{ marginTop: "10px" }}>
          <button
            onClick={() => handleCatalogUpload(false)}
            style={{
              padding: "8px 16px",
              borderRadius: "8px",
              border: "none",
              backgroundColor: "#0b63d1",
              color: "#fff",
              cursor: "pointer",
              fontSize: "0.9rem",
              marginRight: "8px",
            }}
          >
            Upload Catalogue
          </button>

          <button
            onClick={() => handleCatalogUpload(true)}
            style={{
              padding: "8px 16px",
              borderRadius: "8px",
              border: "1px solid #dc2626",
              backgroundColor: "#fff",
              color: "#dc2626",
              cursor: "pointer",
              fontSize: "0.9rem",
            }}
          >
            Replace Catalogue
          </button>
        </div>

        {catalogStatus && (
          <p style={{ marginTop: "8px", fontSize: "0.9rem" }}>
            {catalogStatus}
          </p>
        )}
      </div>

      {/* RFP URL input + scanner */}
      <input
        type="text"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        placeholder="Paste RFP website URL here..."
        style={{
          width: "100%",
          maxWidth: "900px",
          padding: "12px",
          marginTop: "10px",
          marginBottom: "12px",
          borderRadius: "8px",
          border: "1px solid #ccc",
        }}
      />

      <button
        type="button"
        onClick={handleScan}
        disabled={loading}
        style={{
          padding: "12px 20px",
          borderRadius: "8px",
          background: "#0b63d1",
          color: "white",
          cursor: loading ? "not-allowed" : "pointer",
          border: "none",
        }}
      >
        {loading ? "Processing..." : "Run Sales Agent"}
      </button>

      {message && (
        <p style={{ color: "green", marginTop: "15px" }}>{message}</p>
      )}

      {error && <p style={{ color: "red", marginTop: "15px" }}>{error}</p>}
    </div>
  );
}
