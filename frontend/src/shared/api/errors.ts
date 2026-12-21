import { isAxiosError } from "axios";

export function errorMessage(error: unknown, fallback: string) {
  if (!isAxiosError(error)) return fallback;
  const detail = error.response?.data?.detail;
  if (typeof detail === "string") return detail;
  return fallback;
}
