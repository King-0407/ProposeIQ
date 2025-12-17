import React, { useState } from "react";

export default function CatalogUpload() {
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState("");

  const handleUpload = async () => {
    if (!file) {
      setStatus("Please choose a CSV file first.");
      return;
    }

    setStatus("Uploading catalogue...");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const res = await fetch("http://127.0.0.1:5000/catalog/upload", {
        method: "POST",
        body: formData,
      });

      const data = await res.json();

      if (res.ok) {
        setStatus(`Uploaded successfully. ${data.inserted} products stored.`);
      } else {
        setStatus(data.error || "Upload failed.");
      }
    } catch (err) {
      console.error(err);
      setStatus("Failed to connect to backend.");
    }
  };

  return (
    <div
      style={{
        padding: "40px",
        maxWidth: "700px",
        margin: "40px auto",
        borderTop: "1px solid #e5e7eb",
      }}
    >
      <h3>Technical Agent — Upload Product Catalogue</h3>
      <p style={{ fontSize: "0.9rem", color: "#4b5563" }}>
        Upload your company&apos;s cable &amp; wire catalogue as a CSV file.
        Columns like <code>SKU</code>, <code>Name</code>,{" "}
        <code>Description</code> will be used for spec matching.
      </p>

      <input
        type="file"
        accept=".csv"
        onChange={(e) => setFile(e.target.files[0] || null)}
        style={{ marginTop: "10px" }}
      />

      <button
        onClick={handleUpload}
        style={{
          marginLeft: "10px",
          padding: "8px 16px",
          borderRadius: "8px",
          border: "none",
          backgroundColor: "#0b63d1",
          color: "#fff",
          cursor: "pointer",
        }}
      >
        Upload Catalogue
      </button>

      {status && (
        <p style={{ marginTop: "10px", fontSize: "0.9rem" }}>{status}</p>
      )}
    </div>
  );
}
