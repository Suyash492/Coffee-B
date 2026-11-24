import axios from "axios";

export const TOKEN_KEY = "elysian.token";

export const api = axios.create({
  baseURL: `${process.env.REACT_APP_BACKEND_URL}/api`,
  timeout: 15000,
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

/** Turn any API error into one readable sentence. */
export function errorMessage(error, fallback = "Something went wrong. Please try again.") {
  const detail = error?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail.map((d) => String(d.msg || "").replace(/^Value error, /, "")).join(". ");
  }
  if (error?.code === "ECONNABORTED" || error?.message === "Network Error") {
    return "Can't reach the shop right now. Check your connection and try again.";
  }
  return fallback;
}
