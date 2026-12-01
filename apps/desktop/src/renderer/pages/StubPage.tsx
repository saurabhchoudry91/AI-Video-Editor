import { useLocation } from "react-router-dom";
import { NotImplemented } from "@/components/NotImplemented";
import { APP_PAGES } from "@/lib/pages";

export function StubPage() {
  const { pathname } = useLocation();
  const page = APP_PAGES.find((p) => p.path === pathname);
  if (!page) {
    return (
      <div className="panel stub">
        <div className="stub-kicker">Unknown route</div>
        <h2>Page not found</h2>
        <p className="stub-note">Not implemented yet.</p>
      </div>
    );
  }
  return <NotImplemented page={page} />;
}
