import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  assetFileUrl,
  exportFileUrl,
  getActiveProjectId,
  listAssets,
  listExports,
  listMotionRenders,
  listProjects,
  motionRenderFileUrl,
  setActiveProjectId,
  type Asset,
  type ExportRecord,
  type Project,
} from "@/lib/api";

type SourceKind = "export" | "asset" | "motion";

interface PreviewSource {
  kind: SourceKind;
  id: string;
  label: string;
  url: string;
  meta?: string;
}

export function PreviewPage() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectId, setProjectId] = useState(getActiveProjectId() ?? "");
  const [assets, setAssets] = useState<Asset[]>([]);
  const [exports, setExports] = useState<ExportRecord[]>([]);
  const [motion, setMotion] = useState<Array<Record<string, unknown>>>([]);
  const [selectedKey, setSelectedKey] = useState("");
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async (pid: string) => {
    if (!pid) {
      setAssets([]);
      setExports([]);
      setMotion([]);
      return;
    }
    const [a, e, m] = await Promise.all([
      listAssets(pid),
      listExports(pid),
      listMotionRenders(pid).catch(() => []),
    ]);
    setAssets(a.filter((x) => x.kind === "video"));
    setExports(e.filter((x) => x.status === "completed" && x.output_path));
    setMotion(m);
  }, []);

  useEffect(() => {
    void listProjects().then((list) => {
      setProjects(list);
      const active = getActiveProjectId() ?? list[0]?.id ?? "";
      if (active) {
        setProjectId(active);
        setActiveProjectId(active);
      }
    });
  }, []);

  useEffect(() => {
    void refresh(projectId).catch((err) => setError(String(err)));
  }, [projectId, refresh]);

  const playable = useMemo(() => {
    const items: PreviewSource[] = [];
    for (const exp of exports) {
      items.push({
        kind: "export",
        id: exp.id,
        label: `Export · ${exp.output_path.split(/[\\/]/).pop() ?? exp.id}`,
        url: exportFileUrl(exp.id),
        meta: exp.message ?? exp.status,
      });
    }
    for (const asset of assets) {
      items.push({
        kind: "asset",
        id: asset.id,
        label: `Source · ${asset.filename ?? asset.path}`,
        url: assetFileUrl(asset.id),
        meta:
          asset.width && asset.height
            ? `${asset.width}×${asset.height}`
            : asset.proxy_status ?? undefined,
      });
    }
    for (const render of motion) {
      const id = String(render.id ?? "");
      const previewPath = String(render.preview_path ?? render.output_path ?? "");
      if (!id || !previewPath) continue;
      items.push({
        kind: "motion",
        id,
        label: `Motion · ${previewPath.split(/[\\/]/).pop() ?? id}`,
        url: motionRenderFileUrl(id),
        meta: "ASS/ffmpeg motion slate",
      });
    }
    return items;
  }, [assets, exports, motion]);

  useEffect(() => {
    if (!playable.length) {
      setSelectedKey("");
      return;
    }
    if (!playable.some((s) => `${s.kind}:${s.id}` === selectedKey)) {
      setSelectedKey(`${playable[0].kind}:${playable[0].id}`);
    }
  }, [playable, selectedKey]);

  const current = playable.find((s) => `${s.kind}:${s.id}` === selectedKey) ?? null;

  return (
    <>
      <div className="panel">
        <h2>Program preview</h2>
        <p className="muted">
          Plays completed exports, imported source clips, and ASS motion slates
          through the local API stream. Requires the FastAPI server
          (scripts/dev-api.sh). This is an HTML5 scrubber — not a frame-accurate
          NLE monitor.
        </p>
        <div className="form-stack">
          <label>
            Project
            <select
              value={projectId}
              onChange={(e) => {
                setProjectId(e.target.value);
                setActiveProjectId(e.target.value);
              }}
            >
              <option value="">Select…</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Clip
            <select
              value={selectedKey}
              onChange={(e) => setSelectedKey(e.target.value)}
              disabled={!playable.length}
            >
              {!playable.length ? <option value="">No playable media</option> : null}
              {playable.map((s) => (
                <option key={`${s.kind}:${s.id}`} value={`${s.kind}:${s.id}`}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <div className="btn-row">
            <Link className="btn" to="/export">
              Export
            </Link>
            <Link className="btn" to="/auto-edit">
              Auto Edit
            </Link>
            <Link className="btn" to="/qa">
              QA Review
            </Link>
            <button
              type="button"
              className="btn"
              onClick={() => void refresh(projectId)}
            >
              Refresh
            </button>
          </div>
        </div>
        {error ? <p className="error-text">{error}</p> : null}
      </div>

      <div className="panel">
        {!current ? (
          <p className="muted">
            No completed exports or video assets yet.{" "}
            <Link to="/import">Import</Link> footage, then{" "}
            <Link to="/export">export</Link> or render Auto Edit.
          </p>
        ) : (
          <>
            <video
              key={current.url}
              className="preview-player"
              controls
              preload="metadata"
              src={current.url}
            >
              Preview not supported in this environment.
            </video>
            <p className="muted mono" style={{ marginTop: "0.75rem" }}>
              {current.label}
              {current.meta ? ` · ${current.meta}` : ""}
            </p>
          </>
        )}
      </div>
    </>
  );
}
