import { useState } from "react";
import type { FormEvent, ReactNode } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../shared/auth";
import "./accounts.css";

export function Access({ roles, children }: { roles: string[]; children: ReactNode }) {
  const { user, isRestoring } = useAuth();
  const location = useLocation();
  if (isRestoring) return <p>Đang kiểm tra phiên đăng nhập…</p>;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  if (!roles.includes(String(user.role))) return <p role="alert">Tài khoản của bạn không có quyền truy cập trang này.</p>;
  return children;
}

export function Account({ register = false }: { register?: boolean }) {
  const { api, user, restoreFromToken } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const destination = location.state?.from || "/";
  if (user) return <Navigate to={destination} replace />;
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError("");
    const fields = new FormData(event.currentTarget);
    const username = String(fields.get("username"));
    const password = String(fields.get("password"));
    try {
      if (register) await api.post("/auth/register", { username, password, confirm_password: fields.get("confirm_password") });
      const { data } = await api.post("/auth/token", new URLSearchParams({ username, password }));
      await restoreFromToken(data.access_token);
      navigate(destination, { replace: true });
    } catch { setError(register ? "Không thể đăng ký. Kiểm tra mật khẩu xác nhận hoặc chọn tên khác." : "Tên đăng nhập hoặc mật khẩu chưa đúng."); }
    finally { setBusy(false); }
  }
  return <section className="page-section account">
    <form className="panel form-stack" onSubmit={submit} key={String(register)}>
      <h1>{register ? "Tạo tài khoản" : "Đăng nhập"}</h1>
      <label>Tên đăng nhập<input name="username" required pattern="[a-zA-Z0-9_]{3,20}" autoComplete="username" /></label>
      <label>Mật khẩu<input name="password" type="password" required minLength={8} autoComplete={register ? "new-password" : "current-password"} /></label>
      {register && <label>Xác nhận mật khẩu<input name="confirm_password" type="password" required minLength={8} autoComplete="new-password" /></label>}
      {error && <p className="error" role="alert">{error}</p>}
      <button className="primary" disabled={busy}>{register ? "Đăng ký" : "Đăng nhập"}</button>
      <Link to={register ? "/login" : "/register"} state={location.state}>
        {register ? "Đã có tài khoản? Đăng nhập" : "Chưa có tài khoản? Đăng ký"}
      </Link>
    </form>
  </section>;
}
