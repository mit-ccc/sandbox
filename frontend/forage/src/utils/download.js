import { apiBaseUrl } from "../config";

/**
 * Creates a downloadable blob and triggers browser download.
 *
 * @param {string} content - Content to download
 * @param {string} filename - Name for the downloaded file
 * @param {string} mimeType - MIME type of the content
 * @returns {void}
 */
const createDownload = (content, filename, mimeType) => {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
};

/**
 * Downloads data as a file. For CSV, converts via backend API; for other types, downloads directly.
 *
 * @async
 * @param {string} type - File type ('csv' or other text types)
 * @param {Array|string} data - Data to download (array for CSV, string for text)
 * @param {string} filename - Name for the downloaded file
 * @returns {Promise<void>}
 */
const downloadFile = async (type, data, filename) => {
  try {
    if (type === "csv") {
      // For CSV downloads, call the backend API to convert data to CSV
      const response = await fetch(`${apiBaseUrl}/download-csv`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ results: data }),
      });

      if (!response.ok) {
        throw new Error(`CSV download failed: ${response.status}`);
      }

      const result = await response.json();
      createDownload(result.csvData, filename, "text/csv");
    } else {
      // For other file types (like text), handle directly
      createDownload(data, filename, "text/plain");
    }
  } catch (error) {
    console.error("Download error:", error);
  }
};

export { downloadFile };
