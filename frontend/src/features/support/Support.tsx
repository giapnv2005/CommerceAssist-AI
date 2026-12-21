import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { useAuth } from "../../shared/auth";

type Ticket = { id: string; message: string; reply: string | null; created_at: string };

export function Support({ operations = false }: { operations?: boolean }) {
  const { api } = useAuth();
  const [tickets, setTickets] = useState<Ticket[]>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const base = operations ? "/api/shop/operations/support" : "/api/shop/support";
  useEffect(() => {
    const abort = new AbortController();
    api.get(base, { signal: abort.signal }).then(({ data }) => setTickets(data))
      .catch(() => { if (!abort.signal.aborted) setError("Không tải được yêu cầu hỗ trợ."); });
    return () => abort.abort();
  }, [api, base]);
  async function submit(event: FormEvent<HTMLFormElement>, id?: string) {
    event.preventDefault(); setBusy(true); setError("");
    const form = event.currentTarget;
    const message = new FormData(form).get("message");
    try {
      const { data } = id ? await api.patch(`${base}/${id}`, { message }) : await api.post(base, { message });
      setTickets(previous => id ? previous?.map(ticket => ticket.id === id ? data : ticket) : [data, ...(previous ?? [])]);
      form.reset();
    } catch { setError("Không gửi được nội dung."); }
    finally { setBusy(false); }
  }
  return <section className="page-section"><h1>{operations ? "Yêu cầu hỗ trợ" : "Hỗ trợ khách hàng"}</h1>
    {error && <p role="alert" className="error">{error}</p>}
    {!operations && <form className="panel form-stack" onSubmit={e => void submit(e)}>
      <label>Nội dung yêu cầu<textarea name="message" minLength={3} maxLength={2000} required /></label>
      <button className="primary" disabled={busy}>Gửi yêu cầu</button>
    </form>}
    <div className="record-list">{tickets?.map(ticket => <article className="panel record" key={ticket.id}>
      <small>{new Date(ticket.created_at).toLocaleString("vi-VN")}</small><p>{ticket.message}</p>
      <p>{ticket.reply ? `Nhân viên: ${ticket.reply}` : "Đang chờ phản hồi"}</p>
      {operations && <form className="form-stack" onSubmit={e => void submit(e, ticket.id)}>
        <label>Phản hồi<textarea name="message" defaultValue={ticket.reply ?? ""} minLength={3} maxLength={2000} required /></label>
        <button className="secondary" disabled={busy}>Lưu phản hồi</button>
      </form>}
    </article>)}</div>
    {tickets?.length === 0 && <p>Chưa có yêu cầu hỗ trợ.</p>}
  </section>;
}
