import { Bot, Check, FileSpreadsheet, LockKeyhole, Upload, X } from "lucide-react";
import { useEffect, useState } from "react";

interface UploadDialogProps {
  open: boolean;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  onImport: (name: string, positions: File, history?: File) => Promise<void>;
}

function codexSetupPrompt(name: string): string {
  return `Use $fidelity-positions-export, $fidelity-balance-history, and $fidelity-cash-flow-history to set up my Fidelity account in the local Portfolio Analyst web app as "${name}". Keep every raw or normalized customer file in a user-selected private directory outside the repository with owner-only permissions. Use the same account boundary for positions, BalanceHistory, and Activity & Orders. Resolve every needs_review cash-flow candidate with me, explicitly confirm complete activity coverage, and only then use the repository's guarded make codex-import harness to attach the account. Do not expose credentials, account identifiers, holdings, balances, transaction descriptions, flow amounts, raw rows, filenames, or private paths in chat or diagnostics. Never call balance growth a return or label a date-level Modified Dietz estimate as time-weighted return.`;
}

export function UploadDialog({ open, busy, error, onClose, onImport }: UploadDialogProps) {
  const [name, setName] = useState("");
  const [positions, setPositions] = useState<File>();
  const [history, setHistory] = useState<File>();
  const [mode, setMode] = useState<"codex" | "manual">("codex");
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");

  useEffect(() => {
    if (open) {
      setMode("codex");
      setCopyStatus("idle");
    }
  }, [open]);

  async function copyPrompt() {
    try {
      await navigator.clipboard.writeText(codexSetupPrompt(name.trim()));
      setCopyStatus("copied");
    } catch {
      setCopyStatus("error");
    }
  }

  if (!open) return null;
  return (
    <div className="dialog-backdrop" role="presentation">
      <section className="upload-dialog setup-dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="dialog-heading">
          <div>
            <span>New analysis</span>
            <h2 id="upload-title">Set up Fidelity analysis</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close account setup" disabled={busy}>
            <X size={19} />
          </button>
        </div>
        <label className="field-label">
          Account display name
          <input value={name} onChange={(event) => { setName(event.target.value); setCopyStatus("idle"); }} placeholder="e.g. Joint brokerage" />
        </label>
        <div className="setup-mode" role="tablist" aria-label="Account setup method">
          <button role="tab" aria-selected={mode === "codex"} className={mode === "codex" ? "active" : ""} onClick={() => setMode("codex")}>Use Codex</button>
          <button role="tab" aria-selected={mode === "manual"} className={mode === "manual" ? "active" : ""} onClick={() => setMode("manual")}>Import files manually</button>
        </div>

        {mode === "codex" ? (
          <div className="codex-setup-path">
            <div className="codex-setup-heading">
              <Bot size={24} />
              <div><strong>Codex workflow</strong><span>Recommended for daily returns</span></div>
            </div>
            <p>Codex works from your signed-in Fidelity tab and attaches the result only after every evidence gate passes.</p>
            <ol className="setup-steps">
              <li><span>1</span><div><strong>Current positions</strong><small>One private Fidelity Positions CSV</small></div></li>
              <li><span>2</span><div><strong>Daily account values</strong><small>BalanceHistory response data, not returns</small></div></li>
              <li><span>3</span><div><strong>Complete activity coverage</strong><small>Deposits, withdrawals, transfers, and review candidates</small></div></li>
              <li><span>4</span><div><strong>Reconcile and attach</strong><small>Blocking issues stop the import before anything is stored</small></div></li>
            </ol>
            <button className="primary-button primary-button--wide" disabled={!name.trim()} onClick={() => void copyPrompt()}>
              {copyStatus === "copied" ? <Check size={17} /> : <Bot size={17} />}
              {copyStatus === "copied" ? "Codex prompt copied" : "Copy Codex setup prompt"}
            </button>
            <p className={`copy-status ${copyStatus === "error" ? "copy-status--error" : ""}`} aria-live="polite">
              {copyStatus === "copied" && "Paste the prompt into a Codex task opened from this repository."}
              {copyStatus === "error" && "Clipboard access failed. Open this repository in Codex and ask it to use the three Fidelity skills."}
              {copyStatus === "idle" && "You sign in to Fidelity yourself. Codex never asks for your password or MFA code."}
            </p>
          </div>
        ) : (
          <div className="manual-setup-path">
            <p className="manual-boundary"><strong>Snapshot and monthly estimate only.</strong> Manual files do not create the reviewed daily return series.</p>
            <label className="file-drop">
              <FileSpreadsheet size={24} />
              <strong>{positions?.name ?? "Positions CSV"}</strong>
              <span>Required · Fidelity Portfolio Positions download</span>
              <input type="file" accept=".csv,text/csv" onChange={(event) => setPositions(event.target.files?.[0])} />
            </label>
            <label className="file-drop file-drop--optional">
              <FileSpreadsheet size={22} />
              <strong>{history?.name ?? "Monthly history CSV"}</strong>
              <span>Optional · unlocks a Modified Dietz estimate</span>
              <input type="file" accept=".csv,text/csv" onChange={(event) => setHistory(event.target.files?.[0])} />
            </label>
            {error && <p className="dialog-error">{error}</p>}
            <button
              className="primary-button primary-button--wide"
              disabled={busy || !positions || !name.trim()}
              onClick={() => positions && onImport(name.trim(), positions, history)}
            >
              <Upload size={17} />
              {busy ? "Validating files…" : "Import files"}
            </button>
          </div>
        )}
        <div className="privacy-note setup-privacy-note">
          <LockKeyhole size={17} />
          <span>Raw uploads are parsed in memory and not saved. Normalized analysis stays in this local workspace.</span>
        </div>
      </section>
    </div>
  );
}
