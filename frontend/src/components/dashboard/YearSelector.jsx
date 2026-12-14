
function YearSelector({
  years = [],
  yearA,
  yearB,
  onYearAChange,
  onYearBChange,
}) {
  return (
    <section className="dashboard-panel year-selector">
      <div className="year-selector-description">
        <h3>Temporal Comparison</h3>
        <p>Select two years to analyse riverbank changes.</p>
      </div>

      <div className="year-selector-controls">
        <select
          value={yearA}
          onChange={(e) => onYearAChange(Number(e.target.value))}
        >
          {years
            .filter((year) => year < yearB)
            .map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
        </select>

        <span>to</span>

        <select
          value={yearB}
          onChange={(e) => onYearBChange(Number(e.target.value))}
        >
          {years
            .filter((year) => year > yearA)
            .map((year) => (
              <option key={year} value={year}>
                {year}
              </option>
            ))}
        </select>
      </div>
    </section>
  );
}

export default YearSelector;
