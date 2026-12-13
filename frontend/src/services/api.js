
/*
 * RiverShift API Service
 *
 * Centralises communication between the React frontend
 * and the FastAPI backend.
 *
 * Vite proxies /api requests to http://127.0.0.1:8000.
 */

const API_BASE_URL = "/api";

/**
 * Generic GET request handler.
 *
 * Handles HTTP errors and converts JSON responses
 * into JavaScript objects.
 */
async function getRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
    ...options,
  });

  // Convert unsuccessful HTTP responses into useful errors.
  if (!response.ok) {
    let message = `API request failed: ${response.status}`;

    try {
      const errorData = await response.json();
      message = errorData.detail || message;
    } catch {
      // Keep the default error if the response is not JSON.
    }

    throw new Error(message);
  }

  return response.json();
}

/**
 * Check whether the FastAPI backend is running.
 */
export function checkAPIHealth() {
  return getRequest("/health");
}

/**
 * Retrieve available study areas, years and model metrics.
 */
export function getMetadata() {
  return getRequest("/metadata");
}

/**
 * Retrieve riverbank analysis for a selected study area
 * and comparison period.
 *
 * @param {string} reach - dhubri, goalpara or guwahati
 * @param {number} yearA - Earlier comparison year
 * @param {number} yearB - Later comparison year
 */
export function getAnalysis(reach, yearA, yearB) {
  const params = new URLSearchParams({
    reach,
    year_a: String(yearA),
    year_b: String(yearB),
  });

  return getRequest(`/analyze?${params.toString()}`);
}

/**
 * Retrieve map layers for the selected comparison.
 */
export function getMapLayers(reach, yearA, yearB) {
  return getRequest(
    `/layers/${reach}/${yearA}/${yearB}`
  );
}

/**
 * Download an analysis report.
 *
 * Returns the response as a Blob because the report
 * is HTML rather than a JSON API response.
 */
export async function getReport(reach, yearA, yearB) {
  const response = await fetch(
    `${API_BASE_URL}/export/report/${reach}/${yearA}/${yearB}`
  );

  if (!response.ok) {
    throw new Error("Unable to generate analysis report.");
  }

  return response.blob();
}



/**
 * Download a GeoJSON layer for a selected reach and observation period.
 *
 * Available layer names:
 * bankline_a, bankline_b, erosion_zones, accretion_zones, hotspots
 */
export async function getGeoJSON(reach, yearA, yearB, layerName) {
  const endpoint =
    `/export/geojson/${reach}/${yearA}/${yearB}/${layerName}`;

  const response = await fetch(`${API_BASE_URL}${endpoint}`);

  if (!response.ok) {
    let message = "Unable to export GeoJSON.";

    try {
      const errorData = await response.json();
      message = errorData.detail || message;
    } catch {
      // Keep the default error if the response is not JSON.
    }

    throw new Error(message);
  }

  return response.blob();
}

/**
 * Trigger a browser download from a returned file blob.
 */
export function downloadBlob(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);

  const link = document.createElement("a");
  link.href = objectUrl;
  link.download = filename;

  document.body.appendChild(link);
  link.click();
  link.remove();

  // Release the temporary browser URL.
  URL.revokeObjectURL(objectUrl);
}
