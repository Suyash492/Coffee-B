import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { LAST_UPDATED, POLICIES, POLICY_LINKS } from "@/content/policies";
import { useStorefront } from "@/hooks/useShop";
import NotFoundPage from "@/pages/NotFoundPage";

const REQUIRED = [["email", "SELLER_EMAIL"], ["phone", "SELLER_PHONE"], ["address", "SELLER_ADDRESS"],
  ["grievance_officer", "GRIEVANCE_OFFICER"]];

export default function PolicyPage() {
  const { slug } = useParams();
  const { data: storefront, isLoading } = useStorefront();
  const build = POLICIES[slug];

  useEffect(() => {
    const title = POLICY_LINKS.find(([key]) => key === slug)?.[1];
    if (title) document.title = `${title} — Elysian Roasters`;
  }, [slug]);

  if (!build) return <NotFoundPage />;
  if (isLoading || !storefront) return <main className="page narrow"><p className="muted">Loading…</p></main>;

  const store = { ...storefront, ...storefront.seller };
  const policy = build(store);
  const missing = REQUIRED.filter(([key]) => !store[key]).map(([, env]) => env);

  return (
    <main className="page policy-page" data-testid={`policy-${slug}`}>
      <nav className="policy-nav" aria-label="Store policies">
        {POLICY_LINKS.map(([key, label]) => (
          <Link key={key} to={`/policies/${key}`} className={key === slug ? "active" : ""}>{label}</Link>
        ))}
      </nav>
      <article className="policy">
        <h1 className="page-title">{policy.title}</h1>
        {slug !== "contact" && <p className="muted small">Last updated {LAST_UPDATED}</p>}
        {missing.length > 0 && (
          <p className="dev-note">
            Not ready to publish: set {missing.join(", ")} in backend/.env, and have these policies reviewed
            before launch.
          </p>
        )}
        {policy.sections.map((section) => (
          <section key={section.heading}>
            <h2>{section.heading}</h2>
            {section.body.map((paragraph) => <p key={paragraph}>{paragraph}</p>)}
          </section>
        ))}
      </article>
    </main>
  );
}
