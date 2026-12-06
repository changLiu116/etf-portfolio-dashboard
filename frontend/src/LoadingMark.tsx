const frames = ["fOliolo", "foliOlo", "foliolO"];

export default function LoadingMark() {
  return (
    <div className="loading-mark" role="status" aria-label="Loading portfolio">
      {frames.map((frame) => <span key={frame} aria-hidden="true">{frame}</span>)}
    </div>
  );
}
