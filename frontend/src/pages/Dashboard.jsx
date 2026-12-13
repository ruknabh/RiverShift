
import { useState } from "react";

import {
  Waves,
  TrendingDown,
  TrendingUp,
  Activity,
} from "lucide-react";

import StatCard from "../components/dashboard/StatCard";
import StudyAreaSelector from "../components/dashboard/StudyAreaSelector";
import YearSelector from "../components/dashboard/YearSelector";
import HotspotTable from "../components/dashboard/HotspotTable";
import ReachComparison from "../components/dashboard/ReachComparison";

import useDashboardData from "../hooks/useDashboardData";
import "../styles/dashboard.css";

function Dashboard() {
  // Selected study area and observation period.
  const [selectedArea, setSelectedArea] = useState("dhubri");
  const [yearA, setYearA] = useState(2021);
  const [yearB, setYearB] = useState(2025);

  // Fetch metadata, backend status and analysis results.
  const {
    apiStatus,
    metadata,
    analysis,
    loading,
    error,
  } = useDashboardData(selectedArea, yearA, yearB);

  // Keep the comparison years in chronological order.
  const handleYearAChange = (newYear) => {
    const selectedYear = Number(newYear);

    if (selectedYear >= yearB) {
      const nextYear = metadata?.years?.find(
        (year) => year > selectedYear
      );

      if (nextYear) {
        setYearA(selectedYear);
        setYearB(nextYear);
      }
    } else {
      setYearA(selectedYear);
    }
  };

  // Show a loading screen while metadata is being retrieved.
  if (!metadata) {
    return (
      <div className="dashboard-page">
        <header className="dashboard-heading">
          <h1>River Monitoring Dashboard</h1>
          <p>
            Monitor riverbank dynamics using satellite imagery
            and deep learning.
          </p>
        </header>

        <div className="dashboard-panel">
          {apiStatus === "offline"
            ? "Unable to connect to the RiverShift backend."
            : "Loading RiverShift data..."}
        </div>

        {error && (
          <p className="text-sm text-red-500">{error}</p>
        )}
      </div>
    );
  }

  // Read verified model benchmark values from backend metadata.
  const benchmark = metadata.model_benchmark?.unet_test_metrics;

  return (
    <div className="dashboard-page">

      {/* ==========================================
          1. DASHBOARD HEADING
      ========================================== */}
      <header className="dashboard-heading">
        <h1>River Monitoring Dashboard</h1>

        <p>
          Monitor riverbank dynamics using satellite imagery
          and deep learning.
        </p>

        <p className="text-xs text-slate-500">
          Backend:{" "}
          {apiStatus === "online" ? "Connected" : "Unavailable"}
        </p>
      </header>


      {/* ==========================================
          2. STUDY AREA SELECTOR
      ========================================== */}
      <StudyAreaSelector
        reaches={metadata.reaches}
        selectedArea={selectedArea}
        onAreaChange={setSelectedArea}
      />


      {/* ==========================================
          3. TEMPORAL COMPARISON SELECTOR
      ========================================== */}
      <YearSelector
        years={metadata.years}
        yearA={yearA}
        yearB={yearB}
        onYearAChange={handleYearAChange}
        onYearBChange={(value) => setYearB(Number(value))}
      />


      {/* Display analysis errors without hiding the dashboard. */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          Analysis unavailable: {error}
        </div>
      )}


      {/* ==========================================
          4. KEY PERFORMANCE INDICATORS
          Actual measurements from FastAPI
      ========================================== */}
      <section className="stats-grid">

        <StatCard
          title="Water Extent"
          value={
            analysis
              ? analysis.water_extent_year_b_km2.toFixed(2)
              : "—"
          }
          unit="km²"
          icon={Waves}
          description={
            analysis
              ? `${analysis.water_extent_year_a_km2.toFixed(2)} km² in ${yearA}`
              : "Awaiting analysis"
          }
        />

        <StatCard
          title="Erosion Area"
          value={
            analysis
              ? analysis.erosion_area_km2.toFixed(2)
              : "—"
          }
          unit="km²"
          icon={TrendingDown}
          description="Detected erosion between selected years"
        />

        <StatCard
          title="Accretion Area"
          value={
            analysis
              ? analysis.accretion_area_km2.toFixed(2)
              : "—"
          }
          unit="km²"
          icon={TrendingUp}
          description="Detected new land formation"
        />

        <StatCard
          title="Average Displacement"
          value={
            analysis
              ? analysis.avg_displacement_m.toFixed(1)
              : "—"
          }
          unit="m"
          icon={Activity}
          description="Average bankline displacement"
        />

      </section>


      {/* ==========================================
          5. STUDY AREA COMPARISON
          Compare all three monitored reaches
      ========================================== */}
      <ReachComparison
        metadata={metadata}
        yearA={yearA}
        yearB={yearB}
      />


      {/* ==========================================
          6. TEMPORAL CHANGE SUMMARY
      ========================================== */}
      <section className="change-summary">

        <h2>Change Summary</h2>

        <p className="change-summary-description">
          {metadata.reaches[selectedArea]?.name} — {yearA} to {yearB}
        </p>

        {loading ? (
          <div className="analysis-placeholder">
            <Activity size={28} color="#9aa9bd" />

            <p className="placeholder-title">
              Analysing riverbank changes...
            </p>
          </div>
        ) : analysis ? (

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">

            {/* Net water extent change */}
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">
                Net Water Change
              </p>

              <h3 className="mt-2 text-2xl font-bold text-slate-800">
                {analysis.net_water_gain_km2.toFixed(2)}
                <span className="ml-1 text-sm font-normal">
                  km²
                </span>
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                Difference in water extent
              </p>
            </div>


            {/* Maximum measured displacement */}
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">
                Maximum Displacement
              </p>

              <h3 className="mt-2 text-2xl font-bold text-slate-800">
                {analysis.max_displacement_m.toFixed(1)}
                <span className="ml-1 text-sm font-normal">
                  m
                </span>
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                Largest measured displacement
              </p>
            </div>


            {/* Water extent difference */}
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="text-xs text-slate-500">
                Water Extent Difference
              </p>

              <h3 className="mt-2 text-2xl font-bold text-slate-800">
                {(
                  analysis.water_extent_year_b_km2 -
                  analysis.water_extent_year_a_km2
                ).toFixed(2)}

                <span className="ml-1 text-sm font-normal">
                  km²
                </span>
              </h3>

              <p className="mt-1 text-xs text-slate-500">
                {yearB} compared with {yearA}
              </p>
            </div>

          </div>

        ) : (

          <div className="analysis-placeholder">
            <Activity size={28} color="#9aa9bd" />

            <p className="placeholder-title">
              Analysis unavailable
            </p>

            <p className="placeholder-description">
              {error || "No analysis data available for this comparison."}
            </p>
          </div>

        )}

      </section>


      {/* ==========================================
          7. TOP EROSION HOTSPOTS
      ========================================== */}
      <HotspotTable
        hotspots={analysis?.top_hotspots || []}
      />


      {/* ==========================================
          8. U-NET MODEL PERFORMANCE
          Verified backend benchmark information
      ========================================== */}
      {benchmark && (
        <section className="change-summary">

          <h2>U-Net Model Performance</h2>

          <div className="stats-grid mt-5">

            <StatCard
              title="Test mIoU"
              value={benchmark.mIoU.toFixed(2)}
              unit="%"
              icon={Activity}
              description="Mean Intersection over Union"
            />

            <StatCard
              title="Test mDice"
              value={benchmark.mDice.toFixed(2)}
              unit="%"
              icon={Activity}
              description="Mean Dice coefficient"
            />

          </div>

        </section>
      )}

    </div>
  );
}

export default Dashboard;
