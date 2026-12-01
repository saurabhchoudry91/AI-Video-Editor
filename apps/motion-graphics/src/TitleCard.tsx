import React from "react";

/** Opening title placard — Remotion composition scaffold (render pending). */
export const TitleCard: React.FC<{ title: string }> = ({ title }) => (
  <div
    style={{
      width: "100%",
      height: "100%",
      display: "flex",
      alignItems: "flex-start",
      justifyContent: "center",
      paddingTop: "12%",
      backgroundColor: "#10151d",
      color: "#fff",
      fontFamily: "Arial, sans-serif",
      fontSize: 64,
      fontWeight: 700,
    }}
  >
    {title}
  </div>
);
