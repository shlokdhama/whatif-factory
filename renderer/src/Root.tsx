import React from "react";
import { Composition } from "remotion";
import { episodes } from "./episodes/registry";
import type { Timeline } from "./blocky/timeline";

export const Root: React.FC = () => {
  return (
    <>
      {Object.entries(episodes).map(([id, ep]) => (
        <Composition
          key={id}
          id={`ep-${id}`}
          component={ep.Episode as React.FC<{ timeline: Timeline }>}
          width={1080}
          height={1920}
          fps={ep.timeline.fps}
          durationInFrames={ep.timeline.duration_frames}
          defaultProps={{ timeline: ep.timeline as Timeline }}
        />
      ))}
    </>
  );
};
