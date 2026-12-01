import type { AppPage } from "@/lib/pages";

export function NotImplemented({ page }: { page: AppPage }) {
  return (
    <div className="panel stub">
      <div className="stub-kicker">Phase 1 shell</div>
      <h2>{page.label}</h2>
      <p>{page.description}</p>
      <div className="stub-note" role="status">
        Not implemented yet. This page is routed and navigable, but features and
        actions are intentionally disabled until a later phase.
      </div>
      <p className="muted mono">Route: {page.path}</p>
    </div>
  );
}
