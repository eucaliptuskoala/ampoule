import React from 'react';
import {AbsoluteFill, Composition, OffthreadVideo, Series, registerRoot, staticFile, useCurrentFrame} from 'remotion';

const source = staticFile('Ampoule.mp4');
const format = {width: 1920, height: 1080, fps: 24};
const end = 5128;

// Original scene boundaries at 24 fps. Skip the Java detour in the cleanup cut.
const javaStart = 2028;
const crashStart = 3046;

const Full = () => <OffthreadVideo src={source} />;

const Cleanup = () => {
  const frame = useCurrentFrame();
  const dark = frame < 252 || (frame >= 634 && frame < 984) ||
    (frame >= 1674 && frame < 2700) || frame >= 3862;
  return (
  <AbsoluteFill><Series>
    <Series.Sequence durationInFrames={javaStart} name="Docker baseline">
      <Full />
    </Series.Sequence>
    <Series.Sequence durationInFrames={end - crashStart} name="Crash and recovery">
      <OffthreadVideo src={source} trimBefore={crashStart} />
    </Series.Sequence>
  </Series>
    {/* Hide the original chapter numbers after cutting scenes 7–9. */}
    <div style={{position: 'absolute', top: 50, right: 70, width: 240, height: 74,
      background: dark ? '#302723' : '#F2EDE9'}} />
  </AbsoluteFill>
  );
};

registerRoot(() => (
  <>
    <Composition id="Cleanup" component={Cleanup} {...format}
      durationInFrames={javaStart + end - crashStart} />
    <Composition id="Full" component={Full} {...format} durationInFrames={end} />
  </>
));
