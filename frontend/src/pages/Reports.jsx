
import { useState } from "react";
import { getReport, getGeoJSON, downloadBlob } from "../services/api";
import "../styles/reports.css";

const GEOJSON_LAYERS = [
  {
    name: "bankline_a",
    title: "Earlier Bankline",
    description: "Riverbank boundary for the earlier observation year.",
  },
  {
    name: "bankline_b",
    title: "Later Bankline",
    description: "Riverbank boundary for the later observation year.",
  },
  {
    name: "erosion_zones",
    title: "Erosion Zones",
    description: "Areas classified as riverbank erosion.",
  },
  {
    name: "accretion_zones",
    title: "Accretion Zones",
    description: "Areas classified as riverbank accretion.",
  },
  {
    name: "hotspots",
    title: "Hotspot Locations",
    description: "Identified erosion hotspot points.",
  },
];

function Reports({ metadata }) {
  const [selectedArea, setSelectedArea] = useState("dhubri");
  const [yearA, setYearA] = useState(2021);
  const [yearB, setYearB] = useState(2025);

  const [loadingReport, setLoadingReport] = useState(false);
  const [loadingLayer, setLoadingLayer] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const reaches = metadata?.reaches || {};
  const years = metadata?.years || [];

  // Download the generated analysis report.
  async function handleReportDownload() {
    setLoadingReport(true);
    setError("");
    setSuccess("");

    try {
      const blob = await getReport(selectedArea, yearA, yearB);

      downloadBlob(
        blob,
        `RiverShift_${selectedArea}_${yearA}_${yearB}_Report.pdf`
      );

      setSuccess("Analysis report download started.");
    } catch (err) {
      setError(err.message || "Unable to download the report.");
    } finally {
      setLoadingReport(false);
    }
  }

  // Download an individual GeoJSON layer.
  async function handleLayerDownload(layerName) {
    setLoadingLayer(layerName);
    setError("");
    setSuccess("");

    try {
      const blob = await getGeoJSON(
        selectedArea,
        yearA,
        yearB,
        layerName
      );

      downloadBlob(
        blob,
        `RiverShift_${selectedArea}_${yearA}_${yearB}_${layerName}.geojson`
      );

      setSuccess(`${layerName} download started.`);
    } catch (err) {
      setError(err.message || `Unable to download ${layerName}.`);
    } finally {
      setLoadingLayer("");
    }
  }

  // Keep the selected years in chronological order.
  function handleYearAChange(value) {
    const nextYear = Number(value);

    if (nextYear < yearB) {
      setYearA(nextYear);
    } else {
      setYearA(yearB);
      setYearB(nextYear);
    }
  }

  function handleYearBChange(value) {
    const nextYear = Number(value);

    if (nextYear > yearA) {
      setYearB(nextYear);
    } else {
      setYearB(yearA);
      setYearA(nextYear);
    }
  }

  return (
    <div className="reports-page">
      {/* Page heading */}
      <section className="reports-heading">
        <div>
          <span className="page-eyebrow">DATA EXPORT CENTRE</span>
          <h2>Reports & Downloads</h2>
          <p>
            Export RiverShift analysis reports and geospatial datasets
            for further analysis in GIS software.
          </p>
        </div>
      </section>

      {/* Export filters */}
      <section className="report-filters">
        <div className="report-filter">
          <label htmlFor="report-area">Study area</label>
          <select
            id="report-area"
            value={selectedArea}
            onChange={(event) => setSelectedArea(event.target.value)}
          >
            {Object.entries(reaches).map(([key, reach]) => (
              <option key={key} value={key}>
                {reach.name}
              </option>
            ))}
          </select>
        </div>

        <div className="report-filter">
          <label htmlFor="report-year-a">Earlier year</label>
          <select
            id="report-year-a"
            value={yearA}
            onChange={(event) => handleYearAChange(event.target.value)}
          >
            {years.map((year) => (
              <option key={year} value={year} disabled={year >= yearB}>
                {year}
              </option>
            ))}
          </select>
        </div>

        <div className="report-filter">
          <label htmlFor="report-year-b">Later year</label>
          <select
            id="report-year-b"
            value={yearB}
            onChange={(event) => handleYearBChange(event.target.value)}
          >
            {years.map((year) => (
              <option key={year} value={year} disabled={year <= yearA}>
                {year}
              </option>
            ))}
          </select>
        </div>
      </section>

      {/* Notifications */}
      {error && <div className="report-error">{error}</div>}
      {success && <div className="report-success">{success}</div>}

      {/* PDF report */}
      <section className="report-feature-card">
        <div className="report-icon pdf-icon">PDF</div>

        <div className="report-feature-content">
          <h3>Analysis Report</h3>
          <p>
            Download the generated analysis report for{" "}
            {reaches[selectedArea]?.name || selectedArea}, covering{" "}
            {yearA} to {yearB}.
          </p>
          <span className="report-file-type">PDF document</span>
        </div>

        <button
          className="report-download-button"
          onClick={handleReportDownload}
          disabled={loadingReport || Boolean(loadingLayer)}
        >
          {loadingReport ? "Preparing..." : "Download Report"}
        </button>
      </section>

      {/* GeoJSON downloads */}
      <section className="report-section">
        <div className="report-section-heading">
          <div>
            <h3>Geospatial Data</h3>
            <p>
              Download individual map layers in GeoJSON format.
              Compatible with QGIS and other GIS software.
            </p>
          </div>
          <span>GEOJSON</span>
        </div>

        <div className="report-layer-list">
          {GEOJSON_LAYERS.map((layer) => (
            <div className="report-layer-item" key={layer.name}>
              <div className="geojson-icon">
                <span>G</span>
              </div>

              <div className="report-layer-info">
                <strong>{layer.title}</strong>
                <p>{layer.description}</p>
                <small>{layer.name}.geojson</small>
              </div>

              <button
                className="layer-download-button"
                onClick={() => handleLayerDownload(layer.name)}
                disabled={Boolean(loadingLayer) || loadingReport}
              >
                {loadingLayer === layer.name
                  ? "Preparing..."
                  : "Download"}
              </button>
            </div>
          ))}
        </div>
      </section>

      <p className="reports-footnote">
        Export availability depends on the corresponding processed
        geospatial files being present on the backend.
      </p>
    </div>
  );
}

export default Reports;
