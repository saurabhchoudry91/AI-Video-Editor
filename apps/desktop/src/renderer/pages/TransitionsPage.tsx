import { Link } from "react-router-dom";

export function TransitionsPage() {
  return (
    <div className="panel">
      <h2>Transitions</h2>
      <p className="muted">
        Restrained defaults: cut, fade, and crossfade-style edge fades on Auto
        Edit segment boundaries.
      </p>
      <ul className="list-plain">
        <li>
          <strong>Cut</strong> — hard join (default)
        </li>
        <li>
          <strong>Fade</strong> — short in/out fades per keep segment
        </li>
        <li>
          <strong>Crossfade</strong> — same edge fades (true xfade multi-input
          polish is Phase 5)
        </li>
      </ul>
      <div className="stub-note" style={{ marginTop: "0.85rem" }}>
        Transition gallery / custom durations UI: Not implemented yet. Choose
        transition on the <Link to="/auto-edit">Auto Edit</Link> page.
      </div>
    </div>
  );
}
