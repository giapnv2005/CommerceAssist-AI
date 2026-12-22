import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money } from "../../shared/catalog";
import "./orders.css";

type SandboxSession = {
  order_id: string;
  amount: number;
  status: string;
  payment_status: string;
  signature: string;
  qr_payload: string;
  recipient: string;
};

export function SandboxPaymentPage() {
  const { orderId } = useParams();
  const { api } = useAuth();
  const navigate = useNavigate();
  const [session, setSession] = useState<SandboxSession>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get(`/api/shop/orders/${orderId}/sandbox-payment`, { signal: abort.signal })
      .then(({ data }) => setSession(data))
      .catch(err => {
        if (!abort.signal.aborted) setError(errorMessage(err, "Không tải được phiên thanh toán."));
      });
    return () => abort.abort();
  }, [api, orderId]);

  async function trigger(action: "success" | "cancel") {
    if (!session) return;
    setBusy(true);
    setError("");
    try {
      await api.post(`/api/shop/orders/${session.order_id}/sandbox-payment/callback`, {
        action,
        signature: session.signature,
      });
      navigate("/orders", {
        replace: true,
        state: { success: action === "success", cancelled: action === "cancel" },
      });
    } catch (err) {
      setError(errorMessage(err, "Không thể xác nhận giao dịch."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page-section">
      <h1>Cổng thanh toán Sandbox (VNPay / QR)</h1>
      {error && <p className="error" role="alert">{error}</p>}
      {!session ? (
        !error && <div className="panel">Đang khởi tạo phiên thanh toán…</div>
      ) : (
        <div className="panel form-stack">
          <p><strong>Mã đơn hàng:</strong> {session.order_id.slice(0, 8).toUpperCase()}</p>
          <p><strong>Người nhận:</strong> {session.recipient}</p>
          <p><strong>Số tiền thanh toán:</strong> <strong className="detail-price">{money(session.amount)}</strong></p>
          <p><strong>Trạng thái thanh toán:</strong> {session.payment_status === "paid" ? "Đã thanh toán" : "Chờ xác nhận"}</p>
          <div className="panel" style={{ fontFamily: "monospace", wordBreak: "break-all" }}>
            <strong>Mã QR Sandbox (HMAC-SHA256)</strong>
            <p>{session.qr_payload}</p>
          </div>
          {session.payment_status === "paid" ? (
            <Link className="primary" to="/orders">Xem đơn hàng</Link>
          ) : (
            <div className="button-row">
              <button type="button" className="primary" disabled={busy} onClick={() => void trigger("success")}>
                {busy ? "Đang xử lý…" : "Xác nhận thanh toán thành công"}
              </button>
              <button type="button" className="secondary" disabled={busy} onClick={() => void trigger("cancel")}>
                Hủy giao dịch
              </button>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
