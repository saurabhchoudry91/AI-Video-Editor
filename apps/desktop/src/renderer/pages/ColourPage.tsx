import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { fetchColourPresets, previewColour } from "@/lib/api";

interface Preset {
  id: string;
  label: string;
  brightness: number;
  contrast: number;
  saturation: number;
  temperature: number;
}

export function ColourPage() {
  const [presets, setPresets] = useState<Preset[]>([]);
  const [preset, setPreset] = useState("natural");
  const [brightness, setBrightness] = useState(0);
  const [contrast, setContrast] = useState(1);
  const [saturation, setSaturation] = useState(1);
  const [temperature, setTemperature] = useState(6500);
  const [grade, setGrade] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    void fetchColourPresets().then((list) => {
      setPresets(list);
      const nat = list.find((p) => p.id === "natural");
      if (nat) applyPreset(nat);
    });
  }, []);

  function applyPreset(p: Preset) {
    setPreset(p.id);
    setBrightness(p.brightness);
    setContrast(p.contrast);
    setSaturation(p.saturation);
    setTemperature(p.temperature);
  }

  async function preview() {
    const g = await previewColour({
      preset,
      brightness,
      contrast,
      saturation,
      temperature,
    });
    setGrade(g);
  }

  return (
    <div className="panel">
      <h2>Colour</h2>
      <p className="muted">
        Safe exposure / contrast / saturation / temperature controls. No unknown
        log conversions. Apply via Auto Edit render colour preset.
      </p>
      <div className="form-stack">
        <div className="btn-row wrap">
          {presets.map((p) => (
            <button
              key={p.id}
              type="button"
              className={`btn ${preset === p.id ? "primary" : ""}`}
              onClick={() => applyPreset(p)}
            >
              {p.label}
            </button>
          ))}
        </div>
        <label>
          Brightness ({brightness.toFixed(2)})
          <input
            type="range"
            min={-0.3}
            max={0.3}
            step={0.01}
            value={brightness}
            onChange={(e) => setBrightness(Number(e.target.value))}
          />
        </label>
        <label>
          Contrast ({contrast.toFixed(2)})
          <input
            type="range"
            min={0.7}
            max={1.4}
            step={0.01}
            value={contrast}
            onChange={(e) => setContrast(Number(e.target.value))}
          />
        </label>
        <label>
          Saturation ({saturation.toFixed(2)})
          <input
            type="range"
            min={0.5}
            max={1.5}
            step={0.01}
            value={saturation}
            onChange={(e) => setSaturation(Number(e.target.value))}
          />
        </label>
        <label>
          Temperature K ({temperature})
          <input
            type="range"
            min={4000}
            max={9000}
            step={50}
            value={temperature}
            onChange={(e) => setTemperature(Number(e.target.value))}
          />
        </label>
        <div className="btn-row">
          <button type="button" className="btn primary" onClick={() => void preview()}>
            Preview grade JSON
          </button>
          <Link className="btn" to="/auto-edit">
            Use in Auto Edit
          </Link>
        </div>
        <div className="stub-note">
          Live scopes / secondary wheels: Not implemented yet.
        </div>
        {grade ? <pre className="log-block">{JSON.stringify(grade, null, 2)}</pre> : null}
      </div>
    </div>
  );
}
