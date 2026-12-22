import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../../shared/api/errors";
import { useAuth } from "../../shared/auth";
import "./accounts.css";

type AddressRecord = {
  id: string;
  label: string;
  recipient: string;
  phone: string;
  address: string;
  is_default: boolean;
};

export function ProfilePage() {
  const { api, user, setUser } = useAuth();
  const isCustomer = user?.role === "customer";
  const [email, setEmail] = useState(String(user?.email ?? ""));
  const [profileNotice, setProfileNotice] = useState("");
  const [passwordNotice, setPasswordNotice] = useState("");
  const [addresses, setAddresses] = useState<AddressRecord[]>([]);
  const [addressNotice, setAddressNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!isCustomer) return;
    const abort = new AbortController();
    api
      .get("/api/shop/addresses", { signal: abort.signal })
      .then(({ data }) => setAddresses(data))
      .catch(() => void 0);
    return () => abort.abort();
  }, [api, isCustomer]);

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setProfileNotice("");
    try {
      const { data } = await api.patch("/api/shop/profile", { email: email.trim() || null });
      setUser(data);
      setProfileNotice("Đã cập nhật hồ sơ.");
    } catch (err) {
      setProfileNotice(errorMessage(err, "Không thể cập nhật hồ sơ."));
    } finally {
      setBusy(false);
    }
  }

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setPasswordNotice("");
    const form = event.currentTarget;
    const fields = Object.fromEntries(new FormData(form));
    try {
      await api.post("/auth/change-password", fields);
      form.reset();
      setPasswordNotice("Đã đổi mật khẩu thành công.");
    } catch (err) {
      setPasswordNotice(errorMessage(err, "Không thể đổi mật khẩu."));
    } finally {
      setBusy(false);
    }
  }

  async function addAddress(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setAddressNotice("");
    const form = event.currentTarget;
    const fields = new FormData(form);
    try {
      const { data } = await api.post("/api/shop/addresses", {
        label: fields.get("label"),
        recipient: fields.get("recipient"),
        phone: fields.get("phone"),
        address: fields.get("address"),
        is_default: fields.has("is_default"),
      });
      setAddresses(prev =>
        data.is_default
          ? [data, ...prev.map(item => ({ ...item, is_default: false }))]
          : [...prev, data],
      );
      form.reset();
      setAddressNotice("Đã thêm địa chỉ giao hàng.");
    } catch (err) {
      setAddressNotice(errorMessage(err, "Không thể thêm địa chỉ."));
    } finally {
      setBusy(false);
    }
  }

  async function setDefault(id: string) {
    try {
      await api.patch(`/api/shop/addresses/${id}/default`);
      setAddresses(prev => prev.map(item => ({ ...item, is_default: item.id === id })));
    } catch (err) {
      setAddressNotice(errorMessage(err, "Không thể cập nhật địa chỉ mặc định."));
    }
  }

  async function removeAddress(id: string) {
    try {
      await api.delete(`/api/shop/addresses/${id}`);
      setAddresses(prev => prev.filter(item => item.id !== id));
    } catch (err) {
      setAddressNotice(errorMessage(err, "Không thể xóa địa chỉ."));
    }
  }

  return (
    <section className="page-section">
      <h1>Hồ sơ tài khoản</h1>
      <div className="checkout-grid">
        <form className="panel form-stack" onSubmit={saveProfile}>
          <h2>Thông tin chung</h2>
          <p><strong>Tên đăng nhập:</strong> {String(user?.username ?? "")}</p>
          <p><strong>Vai trò:</strong> {String(user?.role ?? "")}</p>
          <label>
            Email liên hệ
            <input
              type="email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              placeholder="name@example.com"
              maxLength={255}
            />
          </label>
          {profileNotice && <p role="status">{profileNotice}</p>}
          <button className="primary" disabled={busy}>Lưu hồ sơ</button>
        </form>

        <form className="panel form-stack" onSubmit={changePassword}>
          <h2>Đổi mật khẩu</h2>
          <label>
            Mật khẩu hiện tại
            <input name="current_password" type="password" required autoComplete="current-password" />
          </label>
          <label>
            Mật khẩu mới (≥ 8 ký tự)
            <input name="new_password" type="password" required minLength={8} autoComplete="new-password" />
          </label>
          <label>
            Xác nhận mật khẩu mới
            <input name="confirm_password" type="password" required minLength={8} autoComplete="new-password" />
          </label>
          {passwordNotice && <p role="status">{passwordNotice}</p>}
          <button className="primary" disabled={busy}>Đổi mật khẩu</button>
        </form>
      </div>

      {isCustomer && (
        <section style={{ marginTop: "1.5rem" }}>
          <h2>Sổ địa chỉ giao hàng</h2>
          {addressNotice && <p role="status">{addressNotice}</p>}
          <div className="checkout-grid">
            <div className="panel record-list">
              {addresses.length === 0 ? (
                <p>Chưa có địa chỉ giao hàng nào được lưu.</p>
              ) : (
                addresses.map(item => (
                  <article className="panel record" key={item.id}>
                    <div className="section-title">
                      <strong>{item.label}</strong>
                      {item.is_default && <span className="status">Mặc định</span>}
                    </div>
                    <p>{item.recipient} · {item.phone}</p>
                    <p>{item.address}</p>
                    <div className="button-row">
                      {!item.is_default && (
                        <button type="button" className="secondary" onClick={() => void setDefault(item.id)}>
                          Đặt mặc định
                        </button>
                      )}
                      <button type="button" className="secondary" onClick={() => void removeAddress(item.id)}>
                        Xóa
                      </button>
                    </div>
                  </article>
                ))
              )}
            </div>

            <form className="panel form-stack" onSubmit={addAddress}>
              <h3>Thêm địa chỉ mới</h3>
              <label>
                Nhãn địa chỉ
                <input name="label" defaultValue="Nhà riêng" required maxLength={40} />
              </label>
              <label>
                Họ tên người nhận
                <input name="recipient" required minLength={2} maxLength={120} />
              </label>
              <label>
                Điện thoại
                <input name="phone" type="tel" required pattern="\+?[0-9]{9,15}" />
              </label>
              <label>
                Địa chỉ chi tiết
                <textarea name="address" required minLength={8} maxLength={500} />
              </label>
              <label className="checkbox">
                <input type="checkbox" name="is_default" /> Đặt làm địa chỉ mặc định
              </label>
              <button className="primary" disabled={busy}>Lưu địa chỉ</button>
            </form>
          </div>
        </section>
      )}
    </section>
  );
}
