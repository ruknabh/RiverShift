
import { useEffect, useState } from "react";

import MainLayout from "./components/layout/MainLayout";
import Dashboard from "./pages/Dashboard";
import GISExplorer from "./pages/GISExplorer";
import TemporalAnalysis from "./pages/TemporalAnalysis";
import AIModel from "./pages/AIModel";
import Hotspots from "./pages/Hotspots";
import Reports from "./pages/Reports";

import {
  checkAPIHealth,
  getMetadata,
} from "./services/api";

function App() {
  const [metadata, setMetadata] = useState(null);
  const [metadataError, setMetadataError] = useState("");

  // Global backend connection status.
  const [apiStatus, setApiStatus] = useState("checking");

  // Check backend health and load metadata.
  useEffect(() => {
    let cancelled = false;

    async function initializeApp() {
      try {
        const health = await checkAPIHealth();

        if (!cancelled) {
          setApiStatus("online");
        }
      } catch (error) {
        if (!cancelled) {
          setApiStatus("offline");
        }
      }

      try {
        const data = await getMetadata();

        if (!cancelled) {
          setMetadata(data);
          setMetadataError("");
        }
      } catch (error) {
        if (!cancelled) {
          setMetadataError(error.message);
        }
      }
    }

    initializeApp();

    return () => {
      cancelled = true;
    };
  }, []);

  // Manually refresh the backend connection status.
  async function handleRefresh() {
    setApiStatus("checking");

    try {
      await checkAPIHealth();
      setApiStatus("online");
    } catch {
      setApiStatus("offline");
    }
  }

  return (
    <MainLayout
      apiStatus={apiStatus}
      onRefresh={handleRefresh}
    >
      {(activePage) => {
        if (activePage === "GIS Explorer") {
          return metadataError
            ? <p>{metadataError}</p>
            : metadata
              ? <GISExplorer metadata={metadata} />
              : <p>Loading study area metadata...</p>;
        }

        if (activePage === "Temporal Analysis") {
          return metadataError
            ? <p>{metadataError}</p>
            : metadata
              ? <TemporalAnalysis metadata={metadata} />
              : <p>Loading temporal analysis...</p>;
        }

        if (activePage === "AI Model") {
          return metadataError
            ? <p>{metadataError}</p>
            : metadata
              ? <AIModel metadata={metadata} />
              : <p>Loading model information...</p>;
        }

        if (activePage === "Hotspots") {
          return metadataError
            ? <p>{metadataError}</p>
            : metadata
              ? <Hotspots metadata={metadata} />
              : <p>Loading hotspot information...</p>;
        }

        if (activePage === "Reports") {
          return metadataError
            ? <p>{metadataError}</p>
            : metadata
              ? <Reports metadata={metadata} />
              : <p>Loading report information...</p>;
        }

        return <Dashboard />;
      }}
    </MainLayout>
  );
}

export default App;
