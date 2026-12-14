import "../styles/ai-model.css";

// Reusable metric card for model evaluation results.
function ModelMetric({ label, value, description }) {
  return (
    <div className="model-metric-card">
      <p className="model-metric-label">{label}</p>
      <h3>{value}</h3>
      <p className="model-metric-description">{description}</p>
    </div>
  );
}

function AIModel({ metadata }) {
  const benchmark = metadata?.model_benchmark;
  const unet = benchmark?.unet_test_metrics;
  const ndwi = benchmark?.ndwi_baseline_test_metrics;

  // Do not display fabricated values if benchmark data is unavailable.
  if (!benchmark || !unet || !ndwi) {
    return (
      <div className="ai-model-page">
        <h2>AI Model Performance</h2>
        <p>Model benchmark information is currently unavailable.</p>
      </div>
    );
  }

  const classMetrics = [
    { name: "Water", ...unet.per_class.Water },
    { name: "Sediment", ...unet.per_class.Sediment },
    { name: "Land", ...unet.per_class.Land },
  ];

  return (
    <div className="ai-model-page">
      {/* Page introduction */}
      <section className="ai-model-heading">
        <div>
          <span className="page-eyebrow">MACHINE LEARNING</span>
          <h2>AI Model Performance</h2>
          <p>
            Evaluation of RiverShift's U-Net satellite image segmentation
            model against a traditional NDWI baseline.
          </p>
        </div>

        <span className="model-status">
          <span className="status-dot" />
          Benchmark available
        </span>
      </section>

      {/* Model overview */}
      <section className="model-overview-card">
        <div>
          <span className="section-eyebrow">SEGMENTATION ARCHITECTURE</span>
          <h3>U-Net Semantic Segmentation</h3>
          <p>
            The model uses multispectral satellite imagery and NDWI
            information to classify each pixel into three land-cover classes.
          </p>
        </div>

        <div className="model-spec-grid">
          <div>
            <span>Architecture</span>
            <strong>U-Net</strong>
          </div>
          <div>
            <span>Input channels</span>
            <strong>6</strong>
          </div>
          <div>
            <span>Patch size</span>
            <strong>256 × 256</strong>
          </div>
          <div>
            <span>Output classes</span>
            <strong>3</strong>
          </div>
        </div>

        <div className="model-class-list">
          <span><i className="class-dot water-dot" /> Water</span>
          <span><i className="class-dot sediment-dot" /> Exposed Sediment</span>
          <span><i className="class-dot land-dot" /> Surrounding Land</span>
        </div>
      </section>

      {/* Overall model performance */}
      <section className="model-section">
        <div className="section-title">
          <div>
            <h3>Overall Performance</h3>
            <p>Reported U-Net test-set metrics</p>
          </div>
          <span>Test evaluation</span>
        </div>

        <div className="model-metrics-grid">
          <ModelMetric
            label="Mean IoU"
            value={`${unet.mIoU}%`}
            description="Mean Intersection over Union"
          />
          <ModelMetric
            label="Mean Dice"
            value={`${unet.mDice}%`}
            description="Mean Dice coefficient"
          />
          <ModelMetric
            label="Best Validation mIoU"
            value={`${benchmark.best_val_miou}%`}
            description={`Best epoch: ${benchmark.best_epoch}`}
          />
        </div>
      </section>

      {/* Class-wise evaluation */}
      <section className="model-section">
        <div className="section-title">
          <div>
            <h3>Class-wise Performance</h3>
            <p>U-Net evaluation for each segmentation class</p>
          </div>
        </div>

        <div className="class-metrics-card">
          <div className="class-metrics-header">
            <span>Class</span>
            <span>IoU</span>
            <span>Dice</span>
            <span>Precision</span>
            <span>Recall</span>
          </div>

          {classMetrics.map((item) => (
            <div className="class-metrics-row" key={item.name}>
              <strong>{item.name}</strong>
              <span>{item.IoU}%</span>
              <span>{item.Dice}%</span>
              <span>{item.Precision}%</span>
              <span>{item.Recall}%</span>
            </div>
          ))}
        </div>
      </section>

      {/* U-Net versus NDWI */}
      <section className="model-section">
        <div className="section-title">
          <div>
            <h3>U-Net vs NDWI Baseline</h3>
            <p>Water-class performance comparison</p>
          </div>
        </div>

        <div className="comparison-card">
          <div className="comparison-header">
            <span>Metric</span>
            <span>U-Net</span>
            <span>NDWI</span>
          </div>

          {[
            {
              label: "Water IoU",
              unet: unet.per_class.Water.IoU,
              ndwi: ndwi.Water_IoU,
            },
            {
              label: "Water Dice",
              unet: unet.per_class.Water.Dice,
              ndwi: ndwi.Water_Dice,
            },
            {
              label: "Water Precision",
              unet: unet.per_class.Water.Precision,
              ndwi: ndwi.Water_Precision,
            },
            {
              label: "Water Recall",
              unet: unet.per_class.Water.Recall,
              ndwi: ndwi.Water_Recall,
            },
          ].map((item) => (
            <div className="comparison-row" key={item.label}>
              <strong>{item.label}</strong>
              <span>{item.unet}%</span>
              <span>{item.ndwi}%</span>
            </div>
          ))}
        </div>
      </section>

      <p className="model-footnote">
        Values are taken from the backend model benchmark metadata.
        They represent reported evaluation results, not a live model run.
      </p>
    </div>
  );
}

export default AIModel;