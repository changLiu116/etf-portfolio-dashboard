import { useEffect, useRef, useState } from "react";
import { createPortfolio, deletePortfolio, renamePortfolio } from "./api";
import type { Portfolio } from "./types";

export default function PortfolioDialog({ kind, portfolio, portfolios, onClose, onCreated, onRenamed, onDeleted }: {
  kind: "create" | "rename" | "delete";
  portfolio?: Portfolio;
  portfolios?: Portfolio[];
  onClose: () => void;
  onCreated?: (portfolio: Portfolio) => void;
  onRenamed?: (id: string, name: string) => void;
  onDeleted?: (id: string) => void;
}) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [name, setName] = useState(portfolio?.name ?? "");
  const [selectedId, setSelectedId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    return () => { if (dialog?.open) dialog.close(); };
  }, []);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setError(null);
    try {
      if (kind === "create") onCreated?.(await createPortfolio(name.trim()));
      if (kind === "rename" && portfolio) {
        await renamePortfolio(portfolio.portfolio_id, name.trim());
        onRenamed?.(portfolio.portfolio_id, name.trim());
      }
      if (kind === "delete") {
        const targetId = portfolio?.portfolio_id ?? selectedId;
        if (!targetId) throw new Error("Select a portfolio to delete.");
        await deletePortfolio(targetId);
        onDeleted?.(targetId);
      }
      onClose();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Portfolio could not be changed.");
    } finally {
      setSaving(false);
    }
  }
  return <dialog ref={dialogRef} className="holding-dialog pixel-frame" onClose={onClose} onCancel={(event) => { if (saving) event.preventDefault(); }} aria-labelledby="portfolio-dialog-title">
    <div className="dialog-top"><h2 id="portfolio-dialog-title">{kind === "create" ? "New portfolio" : kind === "rename" ? "Rename portfolio" : "Delete portfolio"}</h2><button className="dialog-x pixel-frame" type="button" disabled={saving} onClick={onClose} aria-label="Close dialog">×</button></div>
    <form onSubmit={(event) => void submit(event)}>
      {kind === "delete" ? <><p className="dialog-explanation">{portfolio ? `Delete ${portfolio.name} and all of its holdings?` : "Select the portfolio you want to delete. Its holdings will also be removed."} This cannot be undone.</p>{!portfolio && <label className="dialog-field">Portfolio <span className="required">*</span><select autoFocus required value={selectedId} onChange={(event) => setSelectedId(event.target.value)}><option value="">Choose a portfolio</option>{portfolios?.map((item) => <option key={item.portfolio_id} value={item.portfolio_id}>{item.name}</option>)}</select></label>}</>
        : <label className="dialog-field">Portfolio name <span className="required">*</span><input autoFocus required maxLength={80} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Core Growth" /></label>}
      {error && <p className="dialog-error" role="alert">{error}</p>}
      <div className="dialog-actions"><button className="dialog-cancel pixel-frame" type="button" disabled={saving} onClick={onClose}>Cancel</button><button className={kind === "delete" ? "dialog-confirm danger pixel-frame" : "dialog-confirm pixel-frame"} type="submit" disabled={saving || (kind !== "delete" && !name.trim()) || (kind === "delete" && !portfolio && !selectedId)}>{saving ? "Saving…" : kind === "create" ? "Create portfolio" : kind === "rename" ? "Save name" : "Delete portfolio"}</button></div>
    </form>
  </dialog>;
}
