import { FileSpreadsheet, LockKeyhole, Upload, X } from "lucide-react";
import { useState } from "react";

interface UploadDialogProps {
  open: boolean;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  onImport: (name: string, positions: File, history?: File) => Promise<void>;
}

export function UploadDialog({ open, busy, error, onClose, onImport }: UploadDialogProps) {
  const [name, setName] = useState("");
  const [positions, setPositions] = useState<File>();
  const [history, setHistory] = useState<File>();
  if (!open) return null;
  return (
    <div className="dialog-backdrop" role="presentation">
      <section className="upload-dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="dialog-heading">
          <div>
            <span>New analysis</span>
            <h2 id="upload-title">Import a Fidelity account</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close import dialog" disabled={busy}>
            <X size={19} />
          </button>
        </div>
        <label className="field-label">
          Account name
          <input value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. Joint brokerage" />
        </label>
        <label className="file-drop">
          <FileSpreadsheet size={24} />
          <strong>{positions?.name ?? "Positions CSV"}</strong>
          <span>Required · Fidelity Portfolio Positions download</span>
          <input type="file" accept=".csv,text/csv" onChange={(event) => setPositions(event.target.files?.[0])} />
        </label>
        <label className="file-drop file-drop--optional">
          <FileSpreadsheet size={22} />
          <strong>{history?.name ?? "Monthly history CSV"}</strong>
          <span>Optional · unlocks Modified Dietz estimates</span>
          <input type="file" accept=".csv,text/csv" onChange={(event) => setHistory(event.target.files?.[0])} />
        </label>
        <div className="privacy-note">
          <LockKeyhole size={17} />
          <span>Files are parsed in memory. Raw uploads are not saved.</span>
        </div>
        {error && <p className="dialog-error">{error}</p>}
        <button
          className="primary-button primary-button--wide"
          disabled={busy || !positions || !name.trim()}
          onClick={() => positions && onImport(name.trim(), positions, history)}
        >
          <Upload size={17} />
          {busy ? "Validating account…" : "Import and analyze"}
        </button>
      </section>
    </div>
  );
}
