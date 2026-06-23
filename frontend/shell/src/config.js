const config = {
  development: {
    apiBaseUrl: "/api", // Use relative URL to avoid CORS issues
  },
  production: {
    apiBaseUrl: "/api",
  },
};

const environment = import.meta.env.MODE || "development";
const apiBaseUrl = import.meta.env.VITE_API_BASE_URL
  ? `${import.meta.env.VITE_API_BASE_URL.replace(/\/$/, "")}/api`
  : config[environment].apiBaseUrl;

export { apiBaseUrl };
