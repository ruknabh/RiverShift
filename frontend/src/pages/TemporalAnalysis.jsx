
import { useEffect, useState } from "react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
} from "recharts";

import { getAnalysis } from "../services/api";

import "../styles/temporal-analysis.css";

// Format numerical values for consistent display.
function formatNumber(value, decimals = 2) {
  if (value === null || value === undefined || !Number.isFinite(Number(value))) {
    return "—";
  }

  return Number(value).toLocaleString("en-IN", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

// Reusable card for displaying an analysis metric.
function MetricCard({ label, value, unit, description }) {
  return (
    <article className="temporal-metric-card">
      <span className="temporal-metric-label">{label}</span>

      <div className="temporal-metric-value">
        {value}
        <small>{unit}</small>
      </div>

      <p>{description}</p>
    </article>
  );
}

function TemporalAnalysis({ metadata }) {
  const [selectedArea, setSelectedArea] = useState("dhubri");
  const [yearA, setYearA] = useState(2021);
  const [yearB, setYearB] = useState(2025);

  const [analysis, setAnalysis] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  // Prepare chart data only when the API has returned an analysis.
const waterExtentData = analysis
  ? [
      {
        year: String(yearA),
        area: analysis.water_extent_year_a_km2,
      },
      {
        year: String(yearB),
        area: analysis.water_extent_year_b_km2,
      },
    ]
  : [];

const bankChangeData = analysis
  ? [
      {
        type: "Erosion",
        area: analysis.erosion_area_km2,
      },
      {
        type: "Accretion",
        area: analysis.accretion_area_km2,
      },
    ]
  : [];

  // Fetch analysis whenever the selected reach or years change.
  useEffect(() => {
    let cancelled = false;

    async function loadAnalysis() {
      setLoading(true);
      setError("");
      setAnalysis(null);

      try {
        const result = await getAnalysis(
          selectedArea,
          yearA,
          yearB
        );

        if (!cancelled) {
          setAnalysis(result);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadAnalysis();

    return () => {
      cancelled = true;
    };
  }, [selectedArea, yearA, yearB]);

  if (!metadata) {
    return <p>Loading study area metadata...</p>;
  }

  // Retrieve the selected study area's metadata.
  const reach = metadata.reaches?.[selectedArea];

  // Display an error if the selected study area is unavailable.
  if (!reach) {
    return <p>Study area information is unavailable.</p>;
  }

  return (
    <div className="temporal-page">

      {/* Page heading */}
      <header className="temporal-heading">
        <div>
          <h1>Temporal Analysis</h1>
          <p>
            Compare riverbank changes across different observation years.
          </p>
        </div>
      </header>

      {/* Analysis filters */}
      <section className="temporal-filters">

        <label>
          <span>Study Area</span>

          <select
            value={selectedArea}
            onChange={(event) => setSelectedArea(event.target.value)}
          >
            {Object.entries(metadata.reaches).map(([id, area]) => (
              <option key={id} value={id}>
                {area.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Earlier Year</span>

          <select
            value={yearA}
            onChange={(event) => setYearA(Number(event.target.value))}
          >
            {metadata.years
              .filter((year) => year < yearB)
              .map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
          </select>
        </label>

        <label>
          <span>Later Year</span>

          <select
            value={yearB}
            onChange={(event) => setYearB(Number(event.target.value))}
          >
            {metadata.years
              .filter((year) => year > yearA)
              .map((year) => (
                <option key={year} value={year}>
                  {year}
                </option>
              ))}
          </select>
        </label>

      </section>

      {/* Selected analysis period */}
      <section className="temporal-period">
        <div>
          <span>Selected Study Area</span>
          <h3>{reach.name}</h3>
        </div>

        <div>
          <span>Observation Period</span>
          <h3>{yearA} — {yearB}</h3>
        </div>
      </section>

      {/* Loading and error states */}
      {loading && (
        <div className="temporal-message">
          Analysing riverbank changes...
        </div>
      )}

      {error && (
        <div className="temporal-error">
          Unable to retrieve analysis: {error}
        </div>
      )}

      {/* Analysis results */}
      {analysis && !loading && (
        <>
          <section className="temporal-section">
            <div className="temporal-section-heading">
              <h2>Water Extent Analysis</h2>
              <p>Water coverage across the selected observation years.</p>
            </div>

            <div className="temporal-metrics-grid">
              <MetricCard
                label={`Water Extent — ${yearA}`}
                value={formatNumber(analysis.water_extent_year_a_km2)}
                unit="km²"
                description="Earlier observation"
              />

              <MetricCard
                label={`Water Extent — ${yearB}`}
                value={formatNumber(analysis.water_extent_year_b_km2)}
                unit="km²"
                description="Later observation"
              />

              <MetricCard
                label="Net Water Change"
                value={formatNumber(analysis.net_water_gain_km2)}
                unit="km²"
                description="Change in water extent"
              />
            </div>
          </section>

          <section className="temporal-section">
            <div className="temporal-section-heading">
              <h2>Bank Change Analysis</h2>
              <p>Spatial changes identified between the two observations.</p>
            </div>

            <div className="temporal-metrics-grid">
              <MetricCard
                label="Erosion Area"
                value={formatNumber(analysis.erosion_area_km2)}
                unit="km²"
                description="Area classified as erosion"
              />

              <MetricCard
                label="Accretion Area"
                value={formatNumber(analysis.accretion_area_km2)}
                unit="km²"
                description="Area classified as accretion"
              />

              <MetricCard
                label="Average Displacement"
                value={formatNumber(analysis.avg_displacement_m, 1)}
                unit="m"
                description="Average measured displacement"
              />

              <MetricCard
                label="Maximum Displacement"
                value={formatNumber(analysis.max_displacement_m, 1)}
                unit="m"
                description="Maximum measured displacement"
              />
            </div>
          </section>

        {/* Visual comparison charts */}
        {analysis && (
        <section className="temporal-charts">
            <div className="chart-card">
            <div className="chart-heading">
                <div>
                <h3>Water Extent Comparison</h3>
                <p>Water-covered area across the selected observation years</p>
                </div>
                <span>Area · km²</span>
            </div>

            <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    data={waterExtentData}
                    margin={{ top: 15, right: 15, left: 5, bottom: 5 }}
                >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="year" />
                    <YAxis />
                    <Tooltip
                    formatter={(value) => [
                        `${Number(value).toFixed(2)} km²`,
                        "Water extent",
                    ]}
                    />
                    <Bar
                    dataKey="area"
                    fill="#2878D0"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={65}
                    />
                </BarChart>
                </ResponsiveContainer>
            </div>
            </div>

            <div className="chart-card">
            <div className="chart-heading">
                <div>
                <h3>Erosion vs Accretion</h3>
                <p>Area classified as erosion and accretion during the period</p>
                </div>
                <span>Area · km²</span>
            </div>

            <div className="chart-container">
                <ResponsiveContainer width="100%" height="100%">
                <BarChart
                    data={bankChangeData}
                    margin={{ top: 15, right: 15, left: 5, bottom: 5 }}
                >
                    <CartesianGrid strokeDasharray="3 3" vertical={false} />
                    <XAxis dataKey="type" />
                    <YAxis />
                    <Tooltip
                    formatter={(value) => [
                        `${Number(value).toFixed(2)} km²`,
                        "Area",
                    ]}
                    />
                    <Bar
                    dataKey="area"
                    fill="#DC6B55"
                    radius={[6, 6, 0, 0]}
                    maxBarSize={65}
                    />
                </BarChart>
                </ResponsiveContainer>
            </div>
            </div>
        </section>
        )}
          <section className="temporal-section">
            <div className="temporal-section-heading">
              <h2>Major Erosion Hotspots</h2>
              <p>
                Locations with the highest reported erosion measurements.
              </p>
            </div>

            <div className="temporal-table-container">
              <table className="temporal-table">
                <thead>
                  <tr>
                    <th>Transect</th>
                    <th>Bank</th>
                    <th>Maximum Erosion</th>
                    <th>Latitude</th>
                    <th>Longitude</th>
                  </tr>
                </thead>

                <tbody>
                  {(analysis.top_hotspots || []).map((hotspot) => (
                    <tr key={hotspot.transect_id}>
                      <td>#{hotspot.transect_id}</td>
                      <td>{hotspot.bank_side}</td>
                      <td>
                        {formatNumber(hotspot.max_erosion_m, 1)} m
                      </td>
                      <td>{formatNumber(hotspot.lat, 5)}</td>
                      <td>{formatNumber(hotspot.lon, 5)}</td>
                    </tr>
                  ))}

                  {(!analysis.top_hotspots ||
                    analysis.top_hotspots.length === 0) && (
                    <tr>
                      <td colSpan="5">No hotspot records available.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

    </div>
  );
}

export default TemporalAnalysis;
