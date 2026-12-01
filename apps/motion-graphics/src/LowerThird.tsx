import React from "react";

/** Lower-third placard — Remotion composition scaffold (render pending). */
export const LowerThird: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      width: "100%",
      height: "100%",
      position: "relative",
      backgroundColor: "transparent",
    }}
  >
    <div
      style={{
        position: "absolute",
        left: "8%",
        bottom: "12%",
        backgroundColor: "rgba(0,0,0,0.45)",
        color: "#fff",
        fontFamily: "Arial, sans-serif",
        fontSize: 42,
        padding: "12px 20px",
      }}
    >
      {text}
    </div>
  </div>
);
