import { Link, useSearchParams } from "react-router-dom";
import { RefreshCw, ShieldCheck, Truck, Lock, Headphones } from "lucide-react";
import { storePolicies } from "./policiesData";
import "./policies.css";

const icons: Record<string, typeof ShieldCheck> = {
  warranty: ShieldCheck,
  returns: RefreshCw,
  shipping: Truck,
  privacy: Lock,
};

export function PoliciesPage() {
  const [params, setParams] = useSearchParams();
  const activePolicy = storePolicies.find(policy => policy.id === params.get("tab")) ?? storePolicies[0];
  const ActiveIcon = icons[activePolicy.id] ?? ShieldCheck;

  function selectTab(id: string) {
    setParams({ tab: id });
  }

  return (
    <section className="page-section policies-page">
      <div className="policies-hero panel">
        <h1>Chính sách bán hàng &amp; Hỗ trợ</h1>
        <p>
          Minh bạch về bảo hành chính hãng, đổi trả 1 đổi 1, giao hàng toàn quốc và bảo mật thông
          tin khách hàng tại TechNova.
        </p>
      </div>

      <div className="policies-tabs" role="tablist" aria-label="Danh mục chính sách">
        {storePolicies.map(policy => {
          const Icon = icons[policy.id] ?? ShieldCheck;
          const isActive = policy.id === activePolicy.id;
          return (
            <button
              key={policy.id}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={`policy-tab ${isActive ? "active" : ""}`}
              onClick={() => selectTab(policy.id)}
            >
              <Icon size={17} aria-hidden="true" />
              <span>{policy.title}</span>
            </button>
          );
        })}
      </div>

      <article className="panel policy-content" role="tabpanel">
        <div className="policy-heading">
          <ActiveIcon size={24} aria-hidden="true" />
          <div>
            <h2>{activePolicy.title}</h2>
            <p>{activePolicy.summary}</p>
          </div>
        </div>

        <div className="policy-highlights">
          {activePolicy.highlights.map(item => (
            <div className="policy-highlight-card" key={item.label}>
              <span>{item.label}</span>
              <strong>{item.value}</strong>
            </div>
          ))}
        </div>

        <div className="policy-clauses">
          {activePolicy.clauses.map(clause => (
            <section key={clause.heading} className="policy-clause">
              <h3>{clause.heading}</h3>
              <ul>
                {clause.points.map(point => (
                  <li key={point}>{point}</li>
                ))}
              </ul>
            </section>
          ))}
        </div>

        <div className="policy-footer-cta">
          <div>
            <strong>Cần giải đáp thêm về đơn hàng hoặc bảo hành?</strong>
            <p>Đội ngũ hỗ trợ TechNova sẵn sàng tiếp nhận yêu cầu của bạn.</p>
          </div>
          <Link className="primary" to="/support">
            <Headphones size={16} aria-hidden="true" />
            <span>Gửi yêu cầu hỗ trợ</span>
          </Link>
        </div>
      </article>
    </section>
  );
}
