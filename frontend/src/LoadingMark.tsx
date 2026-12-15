import loadingGif from "./assets/foliolo-loading.gif";

export default function LoadingMark({ label = "Loading" }: { label?: string }) {
  return (
    <div className="loading-mark" role="status" aria-label={label}>
      <img src={loadingGif} alt="" aria-hidden="true" width="240" height="68" />
      <span className="loading-caption" aria-hidden="true">{label}</span>
    </div>
  );
}
