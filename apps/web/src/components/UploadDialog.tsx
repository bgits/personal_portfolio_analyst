import { Bot, Check, ClipboardPaste, FileSpreadsheet, LockKeyhole, Upload, X } from "lucide-react";
import { useEffect, useState } from "react";

interface UploadDialogProps {
  open: boolean;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  onImport: (
    name: string,
    positions: File,
    balanceHistoryPayload: string,
    cashFlows: File,
  ) => Promise<void>;
}

function codexSetupPrompt(name: string): string {
  return `Use $fidelity-positions-export, $fidelity-balance-history, and $fidelity-cash-flow-history to set up my Fidelity account in the local Portfolio Analyst web app as "${name}". Keep every raw or normalized customer file in a user-selected private directory outside the repository with owner-only permissions. Use the same account boundary for positions, BalanceHistory, and Activity & Orders. Resolve every needs_review cash-flow candidate with me, explicitly confirm complete activity coverage, and only then use the repository's guarded make codex-import harness to attach the account. Do not expose credentials, account identifiers, holdings, balances, transaction descriptions, flow amounts, raw rows, filenames, or private paths in chat or diagnostics. Never call balance growth a return or label a date-level Modified Dietz estimate as time-weighted return.`;
}

export function UploadDialog({ open, busy, error, onClose, onImport }: UploadDialogProps) {
  const [name, setName] = useState("");
  const [positions, setPositions] = useState<File>();
  const [balanceHistoryPayload, setBalanceHistoryPayload] = useState("");
  const [cashFlows, setCashFlows] = useState<File>();
  const [flowReviewComplete, setFlowReviewComplete] = useState(false);
  const [mode, setMode] = useState<"codex" | "manual">("manual");
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");

  useEffect(() => {
    if (open) {
      setMode("manual");
      setCopyStatus("idle");
      setPositions(undefined);
      setBalanceHistoryPayload("");
      setCashFlows(undefined);
      setFlowReviewComplete(false);
    } else {
      setBalanceHistoryPayload("");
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
          <button role="tab" aria-selected={mode === "manual"} className={mode === "manual" ? "active" : ""} onClick={() => setMode("manual")}>Import files manually</button>
          <button role="tab" aria-selected={mode === "codex"} className={mode === "codex" ? "active" : ""} onClick={() => setMode("codex")}>Use Codex</button>
        </div>

        {mode === "codex" ? (
          <div className="codex-setup-path">
            <div className="codex-setup-heading">
              <Bot size={24} />
              <div><strong>Codex workflow</strong><span>Guided Fidelity collection</span></div>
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
            <p className="manual-boundary"><strong>Recommended setup: provide the three-part evidence bundle.</strong> The API validates it atomically and stores normalized account values, holdings, and the derived daily series.</p>
            <label className="balance-paste">
              <span className="balance-paste__heading">
                <ClipboardPaste size={22} />
                <span><strong>Paste BalanceHistory response</strong><small>1 of 3 · DevTools Response JSON, not request headers</small></span>
              </span>
              <textarea
                aria-label="Fidelity BalanceHistory response JSON"
                value={balanceHistoryPayload}
                onChange={(event) => setBalanceHistoryPayload(event.target.value)}
                placeholder={'{"balHistoryDetail":{"balances":[{"date":"MM/DD/YYYY","value":0}]}}'}
                spellCheck={false}
              />
              <span className="balance-paste__status">
                {balanceHistoryPayload.trim() ? "Response ready to validate" : "Click here and paste the copied response object"}
              </span>
            </label>
            <label className="file-drop">
              <FileSpreadsheet size={24} />
              <strong>{positions?.name ?? "Positions CSV"}</strong>
              <span>2 of 3 · Fidelity Portfolio Positions download</span>
              <input type="file" accept=".csv,text/csv" onChange={(event) => setPositions(event.target.files?.[0])} />
            </label>
            <label className="file-drop">
              <FileSpreadsheet size={22} />
              <strong>{cashFlows?.name ?? "Reviewed cash flows CSV"}</strong>
              <span>3 of 3 · normalized Activity &amp; Orders candidates</span>
              <input type="file" accept=".csv,text/csv" onChange={(event) => setCashFlows(event.target.files?.[0])} />
            </label>
            <label className="review-attestation">
              <input
                type="checkbox"
                checked={flowReviewComplete}
                onChange={(event) => setFlowReviewComplete(event.target.checked)}
              />
              <span>I reviewed every cash-flow candidate and confirmed complete activity coverage for this account and date range.</span>
            </label>
            {error && <p className="dialog-error">{error}</p>}
            <button
              className="primary-button primary-button--wide"
              disabled={busy || !positions || !balanceHistoryPayload.trim() || !cashFlows || !flowReviewComplete || !name.trim()}
              onClick={() => positions && cashFlows && onImport(name.trim(), positions, balanceHistoryPayload.trim(), cashFlows)}
            >
              <Upload size={17} />
              {busy ? "Validating data…" : "Import data"}
            </button>
          </div>
        )}
        <div className="privacy-note setup-privacy-note">
          <LockKeyhole size={17} />
          <span>The pasted response and raw uploads are parsed in memory and discarded. Normalized account values, holdings, and derived analysis stay in local SQLite.</span>
        </div>
      </section>
    </div>
  );
}
