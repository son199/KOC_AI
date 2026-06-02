import axios from "axios";
import {
  KOCProfileCreate,
  KOCProfileResponse,
  ReadinessCheckResponse
} from "../types/koc";

const api = axios.create({
  baseURL: (import.meta as any).env.VITE_API_URL || "http://localhost:8001",
  timeout: 30000,
  headers: {
    "Content-Type": "application/json"
  }
});

// Request interceptor to attach JWT tokens if present in localstorage
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("koc_token");
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

// Response interceptor to catch global status triggers
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const originalRequest = error.config;
    if (error.response?.status === 401 && !originalRequest._retry) {
      originalRequest._retry = true;
      localStorage.removeItem("koc_token");
      // Optionally redirect to login in standard route layout
      window.location.href = "/login";
    }

    // Extract messaging details
    const errMsg = error.response?.data?.detail || "An unexpected error occurred.";
    return Promise.reject(new Error(errMsg));
  }
);

export const kocApi = {
  create: (data: KOCProfileCreate) =>
    api.post<KOCProfileResponse>("/api/v1/kocs/", data),

  list: (params?: { skip?: number; limit?: number }) =>
    api.get<KOCProfileResponse[]>("/api/v1/kocs/", { params }),

  get: (id: string) =>
    api.get<KOCProfileResponse>(`/api/v1/kocs/${id}`),

  update: (id: string, data: Partial<KOCProfileCreate>) =>
    api.patch<KOCProfileResponse>(`/api/v1/kocs/${id}`, data),

  delete: (id: string) =>
    api.delete<{ message: string }>(`/api/v1/kocs/${id}`),

  checkReadiness: (id: string) =>
    api.get<ReadinessCheckResponse>(`/api/v1/kocs/${id}/readiness-check`)
};

export default api;
