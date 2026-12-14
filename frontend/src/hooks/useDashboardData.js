
import { useEffect, useState } from "react";
import {
  checkAPIHealth,
  getMetadata,
  getAnalysis,
} from "../services/api";

function useDashboardData(reach, yearA, yearB) {
  const [apiStatus, setApiStatus] = useState("checking");
  const [metadata, setMetadata] = useState(null);
  const [analysis, setAnalysis] = useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  // Check backend health and fetch metadata on startup.
  useEffect(() => {
    let cancelled = false;

    async function initializeDashboard() {
      try {
        setApiStatus("checking");

        await checkAPIHealth();
        const metadataResult = await getMetadata();

        if (cancelled) return;

        setMetadata(metadataResult);
        setApiStatus("online");
      } catch (err) {
        if (cancelled) return;

        setApiStatus("offline");
        setError(err.message);
      }
    }

    initializeDashboard();

    return () => {
      cancelled = true;
    };
  }, []);

  // Fetch analysis whenever the user changes the selected reach or years.
  useEffect(() => {
    let cancelled = false;

    async function loadAnalysis() {
      setLoading(true);
      setError(null);

      try {
        const result = await getAnalysis(reach, yearA, yearB);

        if (!cancelled) {
          setAnalysis(result);
        }
      } catch (err) {
        if (!cancelled) {
          setAnalysis(null);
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
  }, [reach, yearA, yearB]);

  return {
    apiStatus,
    metadata,
    analysis,
    loading,
    error,
  };
}

export default useDashboardData;
