import axios from "axios";

const apiBase = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://127.0.0.1:8000/api/v1" : "");
export const mediaBase = apiBase.replace(/\/api\/v1\/?$/, "");
export const api = axios.create({ baseURL: apiBase, timeout: 15000 });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const request = error.config;
    const refresh = localStorage.getItem("refresh");
    if (error.response?.status === 401 && refresh && request && !request._retried) {
      request._retried = true;
      try {
        const response = await axios.post(`${apiBase}/auth/token/refresh/`, { refresh });
        localStorage.setItem("access", response.data.access);
        if (response.data.refresh) localStorage.setItem("refresh", response.data.refresh);
        request.headers.Authorization = `Bearer ${response.data.access}`;
        return api(request);
      } catch {
        localStorage.removeItem("access");
        localStorage.removeItem("refresh");
      }
    }
    return Promise.reject(error);
  },
);

export async function list<T>(path: string, params?: Record<string, string>) {
  const { data } = await api.get(path, { params });
  return (Array.isArray(data) ? data : data.results ?? []) as T[];
}

export function errorMessage(error: unknown) {
  if (!apiBase) return "Не задан адрес Backend. Укажите VITE_API_URL в настройках Frontend.";
  if (axios.isAxiosError(error)) {
    const data = error.response?.data;
    if (typeof data?.detail === "string") return data.detail;
    if (data && typeof data === "object") {
      const first = Object.values(data as Record<string, unknown>)[0];
      if (Array.isArray(first)) return String(first[0]);
      if (typeof first === "string") return first;
    }
    if (error.code === "ECONNABORTED" || !error.response) return "Не удалось связаться с сервером. Проверьте, запущен ли Backend.";
  }
  return "Произошла ошибка. Попробуйте ещё раз.";
}
