
import {
  ArrowDownRight,
  ArrowUpRight,
  Minus,
} from "lucide-react";

function StatCard({
  title,
  value = "—",
  unit = "",
  change = null,
  icon: Icon,
  description,
}) {
  const hasChange = change !== null && change !== undefined;

  const changeType =
    !hasChange || change === 0
      ? "neutral"
      : change > 0
      ? "positive"
      : "negative";

  return (
    <div className="stat-card">
      <div className="stat-card-top">
        <div>
          <p className="stat-card-title">{title}</p>

          <div className="stat-card-value">
            <h2>{value}</h2>
            {unit && <span>{unit}</span>}
          </div>
        </div>

        <div className="stat-card-icon">
          {Icon && <Icon size={20} />}
        </div>
      </div>

      <div className="stat-card-bottom">
        <p>{description || "Awaiting analysis"}</p>

        {hasChange && (
          <span className={`stat-card-change ${changeType}`}>
            {change > 0 ? (
              <ArrowUpRight size={14} />
            ) : change < 0 ? (
              <ArrowDownRight size={14} />
            ) : (
              <Minus size={14} />
            )}
            {Math.abs(change)}%
          </span>
        )}
      </div>
    </div>
  );
}

export default StatCard;
