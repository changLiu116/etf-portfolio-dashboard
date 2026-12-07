import { useEffect, useRef, useState } from "react";
import { addHolding, deleteHolding } from "./api";
import type { Holding } from "./types";

type DialogKind = "add" | "delete";

export default function HoldingDialog({ kind, holdings, portfolioId, onClose, onChanged }: {
  kind: DialogKind;
  holdings: Holding[];
  portfolioId: string;
  onClose: () => void;
  onChanged: () => Promise<void>;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [ticker, setTicker] = useState("");
  const [exchange, setExchange] = useState("");
  const [currency, setCurrency] = useState<"CAD" | "USD">("USD");
  const [quantity, setQuantity] = useState("");
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    dialog.showModal();
    return () => { if (dialog.open) dialog.close(); };
  }, []);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setError(null);
    try {
      if (kind === "add") {
        const normalizedTicker = ticker.trim().toUpperCase();
        const normalizedExchange = exchange.trim().toUpperCase();
        if (!normalizedTicker || !normalizedExchange) throw new Error("Ticker and exchange are required.");
        if (quantity && (!Number.isFinite(Number(quantity)) || Number(quantity) <= 0)) throw new Error("Quantity must be greater than zero.");
        await addHolding(portfolioId, { ticker: normalizedTicker, exchange: normalizedExchange, currency, ...(quantity.trim() ? { quantity: quantity.trim() } : {}) });
      } else {
        if (!selectedId) throw new Error("Select a holding to delete.");
        await deleteHolding(portfolioId, selectedId);
      }
      onClose();
      void onChanged();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The holding could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <dialog ref={dialogRef} className="holding-dialog pixel-frame" onClose={onClose} onCancel={(event) => { if (saving) event.preventDefault(); }} aria-labelledby="holding-dialog-title">
      <div className="dialog-top"><h2 id="holding-dialog-title">{kind === "add" ? "Add ticker" : "Delete ticker"}</h2><button type="button" className="dialog-x pixel-frame" onClick={onClose} disabled={saving} aria-label="Close dialog">×</button></div>
      <form onSubmit={(event) => void submit(event)}>
        {kind === "add" ? <>
          <label className="dialog-field">Ticker <span className="required">*</span><input autoFocus required maxLength={20} placeholder="e.g. VOO" value={ticker} onChange={(event) => setTicker(event.target.value)} autoCapitalize="characters" /></label>
          <label className="dialog-field">Exchange <span className="required">*</span><input required maxLength={20} placeholder="e.g. NYSE or NASDAQ" value={exchange} onChange={(event) => setExchange(event.target.value)} autoCapitalize="characters" /></label>
          <label className="dialog-field">Currency <span className="required">*</span><select value={currency} onChange={(event) => setCurrency(event.target.value as "CAD" | "USD")}><option value="USD">USD</option><option value="CAD">CAD</option></select></label>
          <label className="dialog-field">Quantity <span className="optional">(optional)</span><input inputMode="decimal" type="number" min="0.00000001" step="any" placeholder="e.g. 100" value={quantity} onChange={(event) => setQuantity(event.target.value)} /></label>
          <p className="dialog-hint"><span aria-hidden="true">ⓘ</span> Quantity may be left blank to keep your position private.</p>
        </> : <>
          <p className="dialog-explanation">Select the holding you want to remove. This removes it from this portfolio.</p>
          <label className="dialog-field">Holding <span className="required">*</span><select required value={selectedId} onChange={(event) => setSelectedId(event.target.value)}><option value="">Choose a holding</option>{holdings.map((holding) => <option key={holding.holding_id} value={holding.holding_id}>{holding.ticker} · {holding.exchange} · {holding.currency}{holding.account ? ` · ${holding.account}` : ""}</option>)}</select></label>
        </>}
        {error && <p className="dialog-error" role="alert">{error}</p>}
        <div className="dialog-actions"><button className="dialog-cancel pixel-frame" type="button" onClick={onClose} disabled={saving}>Cancel</button><button className={kind === "add" ? "dialog-confirm pixel-frame" : "dialog-confirm danger pixel-frame"} type="submit" disabled={saving}>{saving ? "Saving…" : kind === "add" ? "Add ticker" : "Delete ticker"}</button></div>
      </form>
    </dialog>
  );
}
