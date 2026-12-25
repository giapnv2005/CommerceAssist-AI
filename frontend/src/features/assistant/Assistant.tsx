import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import { money, ProductImage } from "../../shared/catalog";
import type { Product } from "../../shared/catalog";
import "./assistant.css";

type Settings = {
  assistant_enabled: boolean;
  assistant_message: string;
  assistant_mode: "catalog" | "ollama";
  model_available?: boolean;
};

type Exchange = { question: string; answer: string; products: Product[] };

const GUEST_CHAT_KEY = "tech-assistant:guest-history";

function readGuestHistory(): Exchange[] {
  try {
    return JSON.parse(sessionStorage.getItem(GUEST_CHAT_KEY) || "[]");
  } catch {
    return [];
  }
}

export function Assistant({ onAddToCart }: { onAddToCart?: (product: Product) => boolean }) {
  const { api, user } = useAuth();
  const isCustomer = user?.role === "customer";
  const [settings, setSettings] = useState<Settings>();
  const [exchanges, setExchanges] = useState<Exchange[]>(() => (isCustomer ? [] : readGuestHistory()));
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [addedId, setAddedId] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/assistant/settings", { signal: abort.signal })
      .then(({ data }) => setSettings(data))
      .catch(() => {
        if (!abort.signal.aborted) setError("Không tải được trợ lý.");
      });
    return () => abort.abort();
  }, [api]);

  useEffect(() => {
    if (!isCustomer) return;
    const abort = new AbortController();
    api
      .get("/api/shop/assistant/history", { signal: abort.signal })
      .then(({ data }) => setExchanges(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, isCustomer]);

  async function clearHistory() {
    if (isCustomer) {
      await api.delete("/api/shop/assistant/history").catch(() => void 0);
    } else {
      sessionStorage.removeItem(GUEST_CHAT_KEY);
    }
    setExchanges([]);
  }

  async function ask(event: FormEvent) {
    event.preventDefault();
    const question = message.trim();
    if (question.length < 2 || busy) return;
    setMessage("");
    setBusy(true);
    setError("");
    const historyPayload = exchanges.slice(-4).map(turn => ({
      question: turn.question,
      answer: turn.answer,
    }));
    const exchange: Exchange = { question, answer: "", products: [] };
    const publish = () =>
      setExchanges(previous => {
        const next = [...previous.slice(0, -1), { ...exchange }];
        if (!isCustomer) {
          try {
            sessionStorage.setItem(GUEST_CHAT_KEY, JSON.stringify(next.slice(-10)));
          } catch {
            void 0;
          }
        }
        return next;
      });
    setExchanges(previous => [...previous, { ...exchange }]);
    try {
      const { data } = await api.post<ReadableStream<Uint8Array>>(
        "/api/shop/assistant/stream",
        { message: question, history: historyPayload },
        { adapter: "fetch", responseType: "stream" },
      );
      const reader = data.getReader();
      const decoder = new TextDecoder();
      let pending = "";
      let completed = false;
      try {
        while (!completed) {
          const chunk = await reader.read();
          if (chunk.done) break;
          pending += decoder.decode(chunk.value, { stream: true });
          const events = pending.split("\n\n");
          pending = events.pop() ?? "";
          for (const item of events) {
            const [eventName, payload] = item.split("\n");
            if (!payload) continue;
            const value = JSON.parse(payload.slice(6));
            if (eventName === "event: text") exchange.answer += String(value);
            if (eventName === "event: products") exchange.products = value;
            if (eventName === "event: done") completed = true;
            publish();
          }
        }
        if (!completed) throw new Error("Incomplete stream");
      } finally {
        await reader.cancel();
      }
    } catch {
      setError("Trợ lý không thể trả lời lúc này. Bạn có thể gửi yêu cầu hỗ trợ.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="page-section assistant">
      <div className="section-title">
        <h1>Trợ lý mua sắm</h1>
        {exchanges.length > 0 && (
          <button type="button" className="secondary" disabled={busy} onClick={() => void clearHistory()}>
            Xóa lịch sử chat
          </button>
        )}
      </div>
      <div className="panel form-stack">
        <p>
          {settings?.assistant_enabled
            ? settings.assistant_message
            : settings
              ? "Trợ lý đang tạm dừng."
              : "Đang tải trợ lý…"}
        </p>
        <div aria-live="polite">
          {exchanges.map((entry, index) => (
            <article className="exchange" key={index}>
              <p className="question">{entry.question}</p>
              <p>{entry.answer || (busy ? "Đang tìm sản phẩm…" : "")}</p>
              {entry.products.map(product => (
                <div className="basket-line" key={product.id}>
                  <ProductImage product={product} />
                  <div>
                    <Link to={`/product/${product.id}`}>
                      {product.title} · {money(product.price, product.currency)}
                      {!product.can_order && " · Tham khảo"}
                    </Link>
                  </div>
                  {product.has_variants && (
                    <Link className="secondary" to={`/product/${product.id}`}>Chọn phiên bản</Link>
                  )}
                  {product.can_order && !product.has_variants && onAddToCart && (
                    <button
                      type="button"
                      className="secondary"
                      onClick={() => {
                        if (onAddToCart(product)) setAddedId(product.id);
                      }}
                    >
                      {addedId === product.id ? "Đã thêm" : "Thêm vào giỏ"}
                    </button>
                  )}
                </div>
              ))}
            </article>
          ))}
        </div>
        {error && <p className="error" role="alert">{error}</p>}
        <form className="button-row" onSubmit={ask}>
          <input
            aria-label="Câu hỏi"
            placeholder="Ví dụ: laptop từ 15 đến 25 triệu, điện thoại dưới 10 triệu…"
            value={message}
            onChange={e => setMessage(e.target.value)}
            maxLength={500}
            required
          />
          <button className="primary" disabled={busy || !settings?.assistant_enabled}>Gửi</button>
        </form>
        {isCustomer ? (
          <Link to="/support">Liên hệ nhân viên hỗ trợ</Link>
        ) : (
          <p>
            <Link to="/login" state={{ from: { pathname: "/assistant" } }}>Đăng nhập</Link> để lưu lịch sử trò chuyện lâu dài và đặt hàng nhanh hơn.
          </p>
        )}
      </div>
    </section>
  );
}

export function AssistantAdmin() {
  const { api } = useAuth();
  const [settings, setSettings] = useState<Settings>();
  const [notice, setNotice] = useState("");
  useEffect(() => {
    const abort = new AbortController();
    api
      .get("/api/shop/operations/assistant", { signal: abort.signal })
      .then(({ data }) => setSettings(data))
      .catch(() => {
        if (!abort.signal.aborted) setNotice("Không tải được cấu hình.");
      });
    return () => abort.abort();
  }, [api]);
  return (
    <section className="page-section assistant-admin">
      <h1>Cấu hình trợ lý</h1>
      {settings && (
        <form
          className="panel form-stack"
          onSubmit={async e => {
            e.preventDefault();
            try {
              await api.put("/api/shop/assistant/settings", settings);
              setNotice("Đã lưu cấu hình.");
            } catch (error) {
              setNotice(errorMessage(error, "Không lưu được cấu hình."));
            }
          }}
        >
          <label className="checkbox">
            <input
              type="checkbox"
              checked={settings.assistant_enabled}
              onChange={e => setSettings({ ...settings, assistant_enabled: e.target.checked })}
            />{" "}
            Bật trợ lý mua sắm
          </label>
          <label>
            Lời chào
            <textarea
              value={settings.assistant_message}
              required
              maxLength={500}
              onChange={e => setSettings({ ...settings, assistant_message: e.target.value })}
            />
          </label>
          <label>
            Chế độ trả lời
            <select
              value={settings.assistant_mode}
              onChange={e => setSettings({ ...settings, assistant_mode: e.target.value === "ollama" ? "ollama" : "catalog" })}
            >
              <option value="catalog">Tra cứu danh mục</option>
              <option value="ollama" disabled={!settings.model_available}>Mô hình Ollama</option>
            </select>
          </label>
          <button className="primary">Lưu cấu hình</button>
        </form>
      )}
      {notice && <p role="status">{notice}</p>}
    </section>
  );
}
