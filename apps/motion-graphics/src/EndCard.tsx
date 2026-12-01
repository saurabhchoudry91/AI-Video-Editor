import React from "react";

/** End card placard — Remotion composition scaffold (render pending). */
export const EndCard: React.FC<{ text: string }> = ({ text }) => (
  <div
    style={{
      width: "100%",
      height: "100%",
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      backgroundColor: "#10151d",
      color: "#fff",
      fontFamily: "Arial, sans-serif",
      fontSize: 58,
      fontWeight: 700,
    }}
  >
    {text}
  </div>
);
