/**
 * Remotion Root — scaffold only.
 * Full Remotion render is pending; Phase 5 uses ASS + ffmpeg for deterministic previews.
 */
import React from "react";
import { TitleCard } from "./TitleCard";
import { LowerThird } from "./LowerThird";
import { EndCard } from "./EndCard";

export const RemotionRoot: React.FC = () => {
  // When @remotion/cli is installed, register compositions here via <Composition />.
  return (
    <>
      <TitleCard title="Title" />
      <LowerThird text="Lower third" />
      <EndCard text="Thanks for watching" />
    </>
  );
};

export default RemotionRoot;
