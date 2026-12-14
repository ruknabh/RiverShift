
import { useEffect, useState } from "react";
import { getAnalysis } from "../services/api";
import "../styles/hotspots.css";
import HotspotMap from "../features/map/HotspotMap";

// Format distances consistently.
function formatDistance(value) {
  if (value === null || value === undefined) return "—";

  return `${Number(value).toLocaleString("en-IN", {
    maximumFractionDigits: 1,
  })} m`;
}

// Format geographic coordinates.
function formatCoordinate(value) {
  if (value === null || value === undefined) return "—";

  return Number(value).toFixed(5);
}

function Hotspots({ metadata }) {
  const [selectedArea, setSelectedArea] = useState("dhubri");
  const [yearA, setYearA] = useState(2021);
  const [yearB, setYearB] = useState(2025);

  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const reaches = metadata?.reaches || {};
  const years = metadata?.years || [];

  // Fetch hotspot analysis whenever the selected reach or years change.
  useEffect(() => {
    let cancelled = false;

    async function loadHotspots() {
      setLoading(true);
      setError("");
      setAnalysis(null);

      try {
        const data = await getAnalysis(selectedArea, yearA, yearB);

        if (!cancelled) {
          setAnalysis(data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Unable to load hotspot data.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadHotspots();

    return () => {
      cancelled = true;
    };
  }, [selectedArea, yearA, yearB]);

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

  const hotspots = analysis?.top_hotspots || [];

  // Calculate the largest recorded erosion measurement.
  const highestErosion = hotspots.length
    ? Math.max(...hotspots.map((item) => Number(item.max_erosion_m || 0)))
    : null;

  return (
    <div className="hotspots-page">
      {/* Page heading */}
      <section className="hotspots-heading">
        <div>
          <span className="page-eyebrow">EROSION MONITORING</span>
          <h2>Riverbank Hotspots</h2>
          <p>
            Explore locations with the highest recorded bank displacement
            during the selected observation period.
          </p>
        </div>

        <span className="hotspot-period">
          {yearA} — {yearB}
        </span>
      </section>

      {/* Filters */}
      <section className="hotspot-filters">
        <div className="filter-group">
          <label htmlFor="hotspot-area">Study area</label>
          <select
            id="hotspot-area"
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

        <div className="filter-group">
          <label htmlFor="hotspot-year-a">Earlier year</label>
          <select
            id="hotspot-year-a"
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

        <div className="filter-group">
          <label htmlFor="hotspot-year-b">Later year</label>
          <select
            id="hotspot-year-b"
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

      {/* Loading and error states */}
      {loading && (
        <div className="hotspot-message">
          Loading hotspot information...
        </div>
      )}

      {error && (
        <div className="hotspot-error">
          {error}
        </div>
      )}

      {/* Analysis results */}
      {!loading && !error && analysis && (
        <>
          <section className="hotspot-summary-grid">
            <div className="hotspot-stat-card">
              <span>Identified hotspots</span>
              <strong>{hotspots.length}</strong>
              <small>Reported locations</small>
            </div>

            <div className="hotspot-stat-card">
              <span>Maximum erosion</span>
              <strong>
                {highestErosion !== null
                  ? formatDistance(highestErosion)
                  : "—"}
              </strong>
              <small>Highest listed measurement</small>
            </div>

            <div className="hotspot-stat-card">
              <span>Average displacement</span>
              <strong>{formatDistance(analysis.avg_displacement_m)}</strong>
              <small>Across the analysis area</small>
            </div>
          </section>

          {/* Ranked hotspot table */}
          <section className="hotspot-table-card">
            {/* Geographic hotspot map */}
            <HotspotMap
            hotspots={hotspots}
            reach={reaches[selectedArea]}
            />
            <div className="hotspot-table-heading">
              <div>
                <h3>Ranked Erosion Locations</h3>
                <p>
                  Locations ordered by the API's hotspot ranking.
                </p>
              </div>

              <span>{hotspots.length} locations</span>
            </div>

            {hotspots.length > 0 ? (
              <div className="hotspot-table-scroll">
                <table className="hotspot-table">
                  <thead>
                    <tr>
                      <th>Rank</th>
                      <th>Transect</th>
                      <th>Bank side</th>
                      <th>Maximum erosion</th>
                      <th>Latitude</th>
                      <th>Longitude</th>
                    </tr>
                  </thead>

                  <tbody>
                    {hotspots.map((item, index) => (
                      <tr key={`${item.transect_id}-${index}`}>
                        <td>
                          <span className="hotspot-rank">
                            {String(index + 1).padStart(2, "0")}
                          </span>
                        </td>
                        <td>
                          <strong>#{item.transect_id}</strong>
                        </td>
                        <td>
                          <span className="bank-side-label">
                            {item.bank_side}
                          </span>
                        </td>
                        <td className="erosion-value">
                          {formatDistance(item.max_erosion_m)}
                        </td>
                        <td>{formatCoordinate(item.lat)}</td>
                        <td>{formatCoordinate(item.lon)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : (
              <p className="hotspot-empty">
                No hotspot locations were returned for this selection.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}

export default Hotspots;
