
import { useEffect, useState } from "react";
import { getAnalysis } from "../../services/api";
import "./ReachComparison.css";

function ReachComparison({ metadata, yearA = 2021, yearB = 2025 }) {
  const [results, setResults] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    async function loadComparison() {
      setLoading(true);
      setError("");

      const reaches = Object.entries(metadata?.reaches || {});

      try {
        // Request the same observation period for every study area.
        const responses = await Promise.all(
          reaches.map(async ([key, reach]) => {
            try {
              const analysis = await getAnalysis(key, yearA, yearB);

              return {
                key,
                name: reach.name,
                analysis,
                error: null,
              };
            } catch (err) {
              // Preserve other reach results if one request fails.
              return {
                key,
                name: reach.name,
                analysis: null,
                error: err.message,
              };
            }
          })
        );

        if (!cancelled) {
          setResults(responses);

          const available = responses.some((item) => item.analysis);
          if (!available) {
            setError("No comparison data is currently available.");
          }
        }
      } catch {
        if (!cancelled) {
          setError("Unable to load study-area comparisons.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadComparison();

    return () => {
      cancelled = true;
    };
  }, [metadata, yearA, yearB]);

  // Find the largest erosion area among successfully loaded reaches.
  const availableResults = results.filter((item) => item.analysis);

  const maxErosion = availableResults.length
    ? Math.max(
        ...availableResults.map((item) =>
          Number(item.analysis.erosion_area_km2)
        )
      )
    : 0;

  return (
    <section className="reach-comparison">
      <div className="reach-comparison-heading">
        <div>
          <h3>Study Area Comparison</h3>
          <p>
            Erosion and accretion across monitored reaches,
            {` ${yearA}–${yearB}`}
          </p>
        </div>

        <span>Area · km²</span>
      </div>

      {loading && (
        <p className="comparison-message">
          Loading study-area comparisons...
        </p>
      )}

      {error && !loading && (
        <p className="comparison-message comparison-error">{error}</p>
      )}

      {!loading && availableResults.length > 0 && (
        <div className="reach-comparison-list">
          {results.map((item) => {
            if (!item.analysis) {
              return (
                <div className="reach-comparison-item" key={item.key}>
                  <div className="reach-comparison-name">
                    <strong>{item.name}</strong>
                    <small>Analysis unavailable</small>
                  </div>
                  <span className="comparison-unavailable">—</span>
                </div>
              );
            }

            const erosion = Number(item.analysis.erosion_area_km2);
            const accretion = Number(item.analysis.accretion_area_km2);

            // Scale bars against the largest erosion value in this comparison.
            const barWidth =
              maxErosion > 0 ? (erosion / maxErosion) * 100 : 0;

            return (
              <div className="reach-comparison-item" key={item.key}>
                <div className="reach-comparison-name">
                  <strong>{item.name}</strong>
                  <small>
                    Erosion: {erosion.toFixed(2)} km²
                  </small>
                </div>

                <div className="comparison-bar-area">
                  <div className="comparison-bar-track">
                    <div
                      className="comparison-bar-fill"
                      style={{ width: `${barWidth}%` }}
                    />
                  </div>

                  <span>
                    Accretion: {accretion.toFixed(2)} km²
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      )}

      <p className="comparison-footnote">
        Bar length represents relative erosion area among available
        reaches. Accretion is displayed separately.
      </p>
    </section>
  );
}

export default ReachComparison;
