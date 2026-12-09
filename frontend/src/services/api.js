import axios from "axios";

const configuredApiOrigin = import.meta.env.VITE_API_BASE_URL?.trim();
if (!configuredApiOrigin) {
  throw new Error("VITE_API_BASE_URL must be configured for this Vite environment.");
}

function resolveApiBaseURL(configuredOrigin) {
  const normalizedOrigin = configuredOrigin.replace(/\/+$/, "");
  if (!/^https?:\/\//i.test(normalizedOrigin)) {
    return normalizedOrigin;
  }
  return normalizedOrigin.endsWith("/api/v1")
    ? normalizedOrigin
    : `${normalizedOrigin}/api/v1`;
}

const apiBaseURL = resolveApiBaseURL(configuredApiOrigin);

const api = axios.create({
  baseURL: apiBaseURL,
  timeout: 10000,
});

export const apiOrigin = new URL(apiBaseURL, window.location.origin).origin;

api.interceptors.request.use((config) => {
  const token = sessionStorage.getItem("accessToken");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(undefined, async (error) => {
  const request = error.config;
  const refresh = sessionStorage.getItem("refreshToken");
  if (error.response?.status !== 401 || !request || request._retry || !refresh || request.url?.includes("/auth/token")) {
    return Promise.reject(error);
  }
  request._retry = true;
  try {
    const { data } = await axios.post(`${apiBaseURL}/auth/token/refresh/`, { refresh });
    sessionStorage.setItem("accessToken", data.access);
    if (data.refresh) sessionStorage.setItem("refreshToken", data.refresh);
    request.headers.Authorization = `Bearer ${data.access}`;
    return api(request);
  } catch (refreshError) {
    sessionStorage.removeItem("accessToken");
    sessionStorage.removeItem("refreshToken");
    sessionStorage.removeItem("user");
    window.dispatchEvent(new Event("auth:expired"));
    return Promise.reject(refreshError);
  }
});

export function getErrorMessage(error) {
  const data = error?.response?.data;
  if (typeof data?.detail === "string") return data.detail;
  if (typeof data === "object" && data) {
    const first = Object.values(data).flat()[0];
    if (typeof first === "string") return first;
  }
  return error?.message || "The request could not be completed.";
}

export default api;
