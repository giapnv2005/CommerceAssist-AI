/* eslint-disable react-refresh/only-export-components */
import React, {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  useCallback,
} from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";
import type { AxiosInstance } from "axios";

type User = Record<string, unknown> | null;

type AuthContextType = {
  accessToken: string | null;
  user: User;
  isAuthenticated: boolean;
  isRestoring: boolean;
  api: AxiosInstance;
  setAccessToken: (t: string | null) => void;
  setUser: (u: User) => void;
  restoreFromToken: (token: string) => Promise<void>;
  logout: () => void;
};

const authContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider = ({ children }: { children: React.ReactNode }) => {
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [user, setUser] = useState<User>(null);
  const [isRestoring, setIsRestoring] = useState(true);
  const didRestoreRef = useRef(false);

  const BASE_URL = import.meta.env.VITE_BACKEND_URL;

  const api = useMemo(() => {
    const explicitBase = BASE_URL
      ? BASE_URL
      : import.meta.env.DEV
        ? ""
        : BASE_URL;
    return axios.create({
      baseURL: explicitBase,
      withCredentials: true,
    });
  }, [BASE_URL]);

  useEffect(() => {
    if (didRestoreRef.current) return;
    didRestoreRef.current = true;
    api
      .post("/auth/refresh")
      .then((res) => {
        const token = res.data?.access_token ?? null;
        const remoteUser = res.data?.user ?? null;
        if (token) setAccessToken(token);
        if (remoteUser) setUser(remoteUser);
      })
      .catch(() => {
        setAccessToken(null);
        setUser(null);
      })
      .finally(() => setIsRestoring(false));
  }, [api]);

  const navigate = useNavigate();

  const logout = useCallback(() => {
    try {
      api.post("/auth/logout").catch(() => void 0);
    } catch (e) {
      void e;
    }
    setAccessToken(null);
    setUser(null);
    try {
      localStorage.removeItem("cart_items");
    } catch (e) {
      void e;
    }
    navigate("/login");
  }, [api, navigate]);

  const isRefreshingRef = useRef(false);
  const failedQueueRef = useRef<
    Array<{
      resolve: (value?: unknown) => void;
      reject: (reason?: unknown) => void;
    }>
  >([]);

  const processQueue = (error: unknown, token: string | null = null) => {
    failedQueueRef.current.forEach((p) => {
      if (error) p.reject(error);
      else p.resolve(token);
    });
    failedQueueRef.current = [];
  };

  useEffect(() => {
    const reqInterceptor = api.interceptors.request.use((config) => {
      if (accessToken && !config.headers.Authorization) {
        config.headers = config.headers ?? {};
        (config.headers as Record<string, string | undefined>).Authorization =
          `Bearer ${accessToken}`;
      }
      return config;
    });

    const resInterceptor = api.interceptors.response.use(
      (res) => res,
      (error) => {
        const originalRequest = error.config;
        if (!originalRequest) return Promise.reject(error);

        const authEndpoint = ["/auth/token", "/auth/register", "/auth/refresh", "/auth/logout"].includes(originalRequest.url);
        if (error.response?.status === 401 && !authEndpoint && !originalRequest._retry) {
          originalRequest._retry = true;
          if (isRefreshingRef.current) {
            return new Promise((resolve, reject) => {
              failedQueueRef.current.push({ resolve, reject });
            }).then((token) => {
              originalRequest.headers = originalRequest.headers ?? {};
              originalRequest.headers.Authorization = `Bearer ${token}`;
              return api(originalRequest);
            });
          }

          isRefreshingRef.current = true;

          return new Promise((resolve, reject) => {
            (async () => {
              try {
                const refreshRes = await api.post("/auth/refresh");
                const newToken = refreshRes.data?.access_token ?? null;
                const remoteUser = refreshRes.data?.user ?? null;
                setAccessToken(newToken);
                setUser(remoteUser);
                processQueue(null, newToken);
                originalRequest.headers = originalRequest.headers ?? {};
                originalRequest.headers.Authorization = `Bearer ${newToken}`;
                resolve(api(originalRequest));
              } catch (err) {
                processQueue(err, null);
                logout();
                reject(err);
              } finally {
                isRefreshingRef.current = false;
              }
            })();
          });
        }

        return Promise.reject(error);
      }
    );

    return () => {
      api.interceptors.request.eject(reqInterceptor);
      api.interceptors.response.eject(resInterceptor);
    };
  }, [accessToken, api, logout]);

  const restoreFromToken = useCallback(
    async (token: string) => {
      setAccessToken(token);
      try {
        const me = await api.get("/auth/me", {
          headers: { Authorization: `Bearer ${token}` },
        });
        setUser(me.data);
      } catch (e) {
        setUser(null);
        throw e;
      }
    },
    [api]
  );

  const value: AuthContextType = {
    accessToken,
    user,
    isAuthenticated: !!accessToken,
    isRestoring,
    api,
    setAccessToken,
    setUser,
    restoreFromToken,
    logout,
  };

  return <authContext.Provider value={value}>{children}</authContext.Provider>;
};

export const useAuth = () => {
  const ctx = useContext(authContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
};

export default useAuth;
