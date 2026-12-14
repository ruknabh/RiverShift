
import { MapPin } from "lucide-react";

function StudyAreaSelector({
  reaches = {},
  selectedArea,
  onAreaChange,
}) {
  return (
    <section className="dashboard-panel">
      <div className="panel-heading">
        <MapPin size={18} color="#4779e8" />
        <h3>Study Area</h3>
      </div>

      <div className="study-area-grid">
        {Object.entries(reaches).map(([id, area]) => (
          <button
            key={id}
            type="button"
            onClick={() => onAreaChange(id)}
            className={`study-area-option ${
              selectedArea === id ? "active" : ""
            }`}
          >
            <span className="study-area-name">
              {area.name}
            </span>

            <span className="study-area-description">
              {area.lat.toFixed(4)}, {area.lon.toFixed(4)}
            </span>
          </button>
        ))}
      </div>
    </section>
  );
}

export default StudyAreaSelector;
