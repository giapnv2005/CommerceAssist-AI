import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";

type TicketMsg = { id: string; sender_role: string; message: string; created_at: string };
type Ticket = {
  id: string;
  order_id?: string | null;
  status: string;
  message: string;
  reply: string | null;
  created_at: string;
  messages?: TicketMsg[];
};

const statusLabels: Record<string, string> = {
  open: "Đang mở",
  in_progress: "Đang xử lý",
  resolved: "Đã giải quyết",
};

export function Support({ operations = false }: { operations?: boolean }) {
  const { api } = useAuth();
  const [tickets, setTickets] = useState<Ticket[]>();
  const [statusFilter, setStatusFilter] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = operations ? "/api/shop/operations/support" : "/api/shop/support";

  useEffect(() => {
    const abort = new AbortController();
    const params = operations && statusFilter ? { status: statusFilter } : undefined;
    api
      .get(base, { params, signal: abort.signal })
      .then(({ data }) => {
        setTickets(data);
        setError("");
      })
      .catch(() => {
        if (!abort.signal.aborted) setError("Không tải được yêu cầu hỗ trợ.");
      });
    return () => abort.abort();
  }, [api, base, operations, statusFilter]);

  async function submitNew(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    const orderId = String(fields.get("order_id") || "").trim();
    try {
      const { data } = await api.post(base, {
        message: fields.get("message"),
        order_id: orderId || null,
      });
      setTickets(previous => [data, ...(previous ?? [])]);
      form.reset();
    } catch (err) {
      setError(errorMessage(err, "Không gửi được yêu cầu."));
    } finally {
      setBusy(false);
    }
  }

  async function submitReply(event: FormEvent<HTMLFormElement>, id: string) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = operations
        ? await api.patch(`${base}/${id}`, {
            message: fields.get("message"),
            status: fields.get("status") || "in_progress",
          })
        : await api.post(`${base}/${id}/messages`, { message: fields.get("message") });
      setTickets(previous => previous?.map(ticket => (ticket.id === id ? data : ticket)));
      form.reset();
    } catch (err) {
      setError(errorMessage(err, "Không gửi được phản hồi."));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page-section">
      <h1>{operations ? "Yêu cầu hỗ trợ" : "Hỗ trợ khách hàng"}</h1>
      {operations && (
        <div className="button-row" style={{ marginBottom: "1rem" }}>
          <select aria-label="Lọc trạng thái hỗ trợ" value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
            <option value="">Tất cả trạng thái</option>
            <option value="open">Đang mở</option>
            <option value="in_progress">Đang xử lý</option>
            <option value="resolved">Đã giải quyết</option>
          </select>
        </div>
      )}
      {error && <p role="alert" className="error">{error}</p>}
      {!operations && (
        <form className="panel form-stack" onSubmit={e => void submitNew(e)}>
          <label>
            Nội dung yêu cầu
            <textarea name="message" minLength={3} maxLength={2000} required />
          </label>
          <label>
            Mã đơn hàng liên quan (UUID đầy đủ, tùy chọn)
            <input name="order_id" placeholder="Bỏ trống nếu hỏi chung" />
          </label>
          <button className="primary" disabled={busy}>Gửi yêu cầu</button>
        </form>
      )}
      <div className="record-list">
        {tickets?.map(ticket => (
          <article className="panel record" key={ticket.id}>
            <div className="section-title">
              <small>
                {new Date(ticket.created_at).toLocaleString("vi-VN")}
                {ticket.order_id && <> · Đơn {ticket.order_id.slice(0, 8)}</>}
              </small>
              <span className="status">{statusLabels[ticket.status] ?? ticket.status}</span>
            </div>
            {ticket.messages && ticket.messages.length > 0 ? (
              <div className="form-stack">
                {ticket.messages.map(msg => (
                  <p key={msg.id}>
                    <strong>{msg.sender_role === "customer" ? "Khách hàng" : "Nhân viên"}:</strong> {msg.message}
                  </p>
                ))}
              </div>
            ) : (
              <>
                <p>{ticket.message}</p>
                <p>{ticket.reply ? `Nhân viên: ${ticket.reply}` : "Đang chờ phản hồi"}</p>
              </>
            )}
            <form className="form-stack" onSubmit={e => void submitReply(e, ticket.id)}>
              <label>
                {operations ? "Phản hồi khách hàng" : "Gửi thêm tin nhắn"}
                <textarea name="message" minLength={3} maxLength={2000} required />
              </label>
              {operations && (
                <label>
                  Trạng thái yêu cầu
                  <select name="status" defaultValue={ticket.status === "open" ? "in_progress" : ticket.status}>
                    <option value="in_progress">Đang xử lý</option>
                    <option value="resolved">Đã giải quyết</option>
                  </select>
                </label>
              )}
              <button className="secondary" disabled={busy}>Gửi</button>
            </form>
          </article>
        ))}
      </div>
      {tickets?.length === 0 && <p>Chưa có yêu cầu hỗ trợ.</p>}
    </section>
  );
}
