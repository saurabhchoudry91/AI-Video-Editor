import { FormEvent, useState } from "react";
import { useNavigate } from "react-router-dom";
import { createProject } from "@/lib/api";

export function NewProjectPage() {
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const project = await createProject(name.trim());
      navigate("/media");
      void project;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <h2>New Project</h2>
      <p className="muted">
        Creates a local SQLite project record. Media files stay at their original
        paths — nothing is copied or modified on import.
      </p>
      <form className="form-stack" onSubmit={onSubmit}>
        <label>
          Project name
          <input
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="My first cut"
            required
            minLength={1}
            maxLength={200}
          />
        </label>
        <div className="btn-row">
          <button type="submit" className="btn primary" disabled={busy || !name.trim()}>
            {busy ? "Creating…" : "Create project"}
          </button>
        </div>
        {error ? <p className="error-text">{error}</p> : null}
      </form>
    </div>
  );
}
