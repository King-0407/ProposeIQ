import React, { useState, useEffect } from "react";

/* ============================
   AGENT TIMING CONFIG
============================ */
const AGENT_DELAYS = {
  SALES_PROCESSING: 8000,
  SALES_TO_TECHNICAL: 2000,
  TECHNICAL_PROCESSING: 12000,
  TECHNICAL_TO_PRICING: 2000,
  PRICING_PROCESSING: 10000,
  PRICING_TO_MASTER: 2000,
  MASTER_PROCESSING: 6000,
};

export default function AgenticWorkflow() {
  const [catalogFile, setCatalogFile] = useState(null);
  const [rfpUrl, setRfpUrl] = useState("");
  const [catalogStatus, setCatalogStatus] = useState("");
  const [error, setError] = useState("");

  const [catalogInfo, setCatalogInfo] = useState({
    has_catalog: false,
    total_products: 0,
  });

  const [currentStage, setCurrentStage] = useState("idle");
  const [showUploadSection, setShowUploadSection] = useState(true);

  const [workflowData, setWorkflowData] = useState({
    sales: null,
    technical: null,
    pricing: null,
    final: null,
  });

  const [selectedRfp, setSelectedRfp] = useState(null);

  /* ============================
     LOAD CATALOG STATUS
  ============================ */
  useEffect(() => {
    fetch("http://127.0.0.1:5000/catalog/status")
      .then((res) => res.json())
      .then(setCatalogInfo)
      .catch(() => {});
  }, []);

  /* ============================
     PERSIST FINAL REPORT
  ============================ */
  useEffect(() => {
    if (workflowData.final) {
      localStorage.setItem(
        "last_rfp_report",
        JSON.stringify(workflowData)
      );
    }
  }, [workflowData.final]);

  useEffect(() => {
    const saved = localStorage.getItem("last_rfp_report");
    if (saved) {
      setWorkflowData(JSON.parse(saved));
      setShowUploadSection(false);
      setCurrentStage("complete");
    }
  }, []);

  /* ============================
     CATALOG UPLOAD
  ============================ */
  const handleCatalogUpload = async (replace) => {
    if (!catalogFile && !replace) {
      setCatalogStatus("Please select a CSV file");
      return;
    }

    const formData = new FormData();
    if (catalogFile) formData.append("file", catalogFile);

    const res = await fetch(
      `http://127.0.0.1:5000/catalog/upload?replace=${replace}`,
      { method: "POST", body: formData }
    );

    const data = await res.json();
    if (res.ok) {
      setCatalogInfo({
        has_catalog: data.total_products > 0,
        total_products: data.total_products,
      });
      setCatalogStatus(`✓ ${data.inserted} products uploaded`);
    } else {
      setCatalogStatus("❌ Upload failed");
    }
  };

  /* ============================
     RUN WORKFLOW (SSE)
  ============================ */
  const runAgenticWorkflow = async () => {
    if (!rfpUrl || !catalogInfo.has_catalog) {
      setError("Upload catalog and enter RFP URL");
      return;
    }

    setShowUploadSection(false);
    setError("");
    setCurrentStage("sales_processing");
    setWorkflowData({ sales: null, technical: null, pricing: null, final: null });

    const res = await fetch("http://127.0.0.1:5000/workflow/execute", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url: rfpUrl }),
    });

    const reader = res.body.getReader();
    const decoder = new TextDecoder();

    let timers = { sales: Date.now() };

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value);
      for (const line of chunk.split("\n")) {
        if (!line.startsWith("data: ")) continue;

        const { stage, data } = JSON.parse(line.slice(6));

        /* SALES */
        if (stage === "sales") {
          if (data.top_3_rfps) {
            setWorkflowData((p) => ({ ...p, sales: data }));
            setSelectedRfp(data.selected_rfp);
          }

          if (data.sales_complete) {
            setTimeout(() => {
              setCurrentStage("sales_complete");
              setTimeout(() => {
                setCurrentStage("technical_processing");
                timers.technical = Date.now();
              }, AGENT_DELAYS.SALES_TO_TECHNICAL);
            }, Math.max(0, AGENT_DELAYS.SALES_PROCESSING - (Date.now() - timers.sales)));
          }
        }

        /* TECHNICAL */
        if (stage === "technical" && data.technical_complete) {
          setTimeout(() => {
            setWorkflowData((p) => ({ ...p, technical: data }));
            setCurrentStage("technical_complete");
            setTimeout(() => {
              setCurrentStage("pricing_processing");
              timers.pricing = Date.now();
            }, AGENT_DELAYS.TECHNICAL_TO_PRICING);
          }, AGENT_DELAYS.TECHNICAL_PROCESSING);
        }

        /* PRICING */
        if (stage === "pricing" && data.pricing_complete) {
          setTimeout(() => {
            setWorkflowData((p) => ({ ...p, pricing: data }));
            setCurrentStage("pricing_complete");
            setTimeout(() => {
              setCurrentStage("master_processing");
            }, AGENT_DELAYS.PRICING_TO_MASTER);
          }, AGENT_DELAYS.PRICING_PROCESSING);
        }

        /* MASTER */
        if (stage === "master" || stage === "complete") {
          setTimeout(() => {
            setWorkflowData((p) => ({ ...p, final: data }));
            setCurrentStage("complete");
          }, AGENT_DELAYS.MASTER_PROCESSING);
        }
      }
    }
  };

  /* ============================
     DOWNLOAD HANDLERS
  ============================ */
  const downloadPDF = async () => {
    const res = await fetch("http://127.0.0.1:5000/download/pdf", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(workflowData.final),
    });
    const blob = await res.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "proposal.pdf";
    a.click();
  };

  const downloadWord = async () => {
    const res = await fetch("http://127.0.0.1:5000/download/word", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(workflowData.final),
    });
    const blob = await res.blob();
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = "report.docx";
    a.click();
  };

  const resetWorkflow = () => {
    localStorage.removeItem("last_rfp_report");
    setWorkflowData({ sales: null, technical: null, pricing: null, final: null });
    setShowUploadSection(true);
    setCurrentStage("idle");
    setRfpUrl("");
    setError("");
  };

  /* ============================
     UI
  ============================ */
  return (
    <div style={{ padding: 30, maxWidth: 900, margin: "auto" }}>
      {showUploadSection && (
        <>
          <h2>Sales Agent — RFP URL Scanner</h2>
          <input
            value={rfpUrl}
            onChange={(e) => setRfpUrl(e.target.value)}
            placeholder="Paste RFP URL"
            style={{ width: "100%", padding: 12, marginBottom: 12 }}
          />
          <input type="file" onChange={(e) => setCatalogFile(e.target.files[0])} />
          <br /><br />
          <button onClick={() => handleCatalogUpload(false)}>Upload Catalogue</button>
          <button onClick={() => handleCatalogUpload(true)}>Replace Catalogue</button>
          <br /><br />
          <button onClick={runAgenticWorkflow}>Run Sales Agent</button>
          {error && <p style={{ color: "red" }}>{error}</p>}
        </>
      )}

      {currentStage === "complete" && workflowData.final && (
        <>
          <h2>✅ Process Complete</h2>
          <button onClick={downloadPDF}>Download PDF</button>
          <button onClick={downloadWord}>Download Word</button>
          <br /><br />
          <button onClick={resetWorkflow}>Process New RFP</button>
        </>
      )}
    </div>
  );
}
