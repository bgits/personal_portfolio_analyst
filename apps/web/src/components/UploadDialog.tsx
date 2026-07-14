import { Bot, Check, CircleHelp, ClipboardPaste, FileSpreadsheet, LockKeyhole, Upload, X } from "lucide-react";
import { useCallback, useEffect, useId, useRef, useState } from "react";
import type { DragEvent } from "react";
import { createPortal } from "react-dom";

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

interface EvidenceHelpProps {
  label: string;
  text: string;
}

interface TooltipPosition {
  left: number;
  side: "bottom" | "right" | "top";
  top: number;
  width: number;
}

type CsvTarget = "cashFlows" | "positions";

function EvidenceHelp({ label, text }: EvidenceHelpProps) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLButtonElement>(null);
  const [visible, setVisible] = useState(false);
  const [position, setPosition] = useState<TooltipPosition>({ left: 0, side: "right", top: 0, width: 360 });

  const updatePosition = useCallback(() => {
    const trigger = triggerRef.current;
    if (!trigger) return;

    const rect = trigger.getBoundingClientRect();
    const viewportPadding = 16;
    const gap = 12;
    const maxWidth = Math.min(360, window.innerWidth - viewportPadding * 2);
    const availableRight = window.innerWidth - rect.right - gap - viewportPadding;

    if (availableRight >= 280) {
      setPosition({
        left: rect.right + gap,
        side: "right",
        top: Math.min(Math.max(rect.top - 12, viewportPadding), window.innerHeight - 220),
        width: Math.min(maxWidth, availableRight),
      });
      return;
    }

    const side = rect.top > window.innerHeight / 2 ? "top" : "bottom";
    setPosition({
      left: Math.min(Math.max(rect.right - maxWidth, viewportPadding), window.innerWidth - maxWidth - viewportPadding),
      side,
      top: side === "top" ? rect.top - gap : rect.bottom + gap,
      width: maxWidth,
    });
  }, []);

  function showTooltip() {
    updatePosition();
    setVisible(true);
  }

  useEffect(() => {
    if (!visible) return;
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [updatePosition, visible]);

  return (
    <span className="evidence-help">
      <button
        ref={triggerRef}
        type="button"
        className="evidence-help__trigger"
        aria-label={label}
        aria-describedby={tooltipId}
        onBlur={() => setVisible(false)}
        onFocus={showTooltip}
        onMouseEnter={showTooltip}
        onMouseLeave={() => setVisible(false)}
      >
        <CircleHelp size={16} aria-hidden="true" />
      </button>
      {createPortal(
        <span
          id={tooltipId}
          className={`evidence-help__tooltip evidence-help__tooltip--${position.side}${visible ? " is-visible" : ""}`}
          role="tooltip"
          style={{ left: position.left, top: position.top, width: position.width }}
        >
          {text}
        </span>,
        document.body,
      )}
    </span>
  );
}

export function UploadDialog({ open, busy, error, onClose, onImport }: UploadDialogProps) {
  const [name, setName] = useState("");
  const [positions, setPositions] = useState<File>();
  const [balanceHistoryPayload, setBalanceHistoryPayload] = useState("");
  const [cashFlows, setCashFlows] = useState<File>();
  const [flowReviewComplete, setFlowReviewComplete] = useState(false);
  const [mode, setMode] = useState<"codex" | "manual">("manual");
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");
  const [dragTarget, setDragTarget] = useState<CsvTarget | null>(null);
  const [fileDropError, setFileDropError] = useState<{ message: string; target: CsvTarget } | null>(null);

  useEffect(() => {
    if (open) {
      setMode("manual");
      setCopyStatus("idle");
      setPositions(undefined);
      setBalanceHistoryPayload("");
      setCashFlows(undefined);
      setFlowReviewComplete(false);
      setDragTarget(null);
      setFileDropError(null);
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

  function selectCsv(target: CsvTarget, file: File | undefined) {
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".csv")) {
      setFileDropError({
        target,
        message: `Choose a CSV file for ${target === "positions" ? "Positions" : "reviewed cash flows"}.`,
      });
      return;
    }

    if (target === "positions") setPositions(file);
    else setCashFlows(file);
    setFileDropError(null);
  }

  function handleDragOver(event: DragEvent<HTMLLabelElement>, target: CsvTarget) {
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    setDragTarget(target);
  }

  function handleDragLeave(event: DragEvent<HTMLLabelElement>, target: CsvTarget) {
    const nextTarget = event.relatedTarget;
    if (nextTarget instanceof Node && event.currentTarget.contains(nextTarget)) return;
    setDragTarget((current) => current === target ? null : current);
  }

  function handleDrop(event: DragEvent<HTMLLabelElement>, target: CsvTarget) {
    event.preventDefault();
    setDragTarget(null);
    const files = Array.from(event.dataTransfer.files);
    if (files.length !== 1) {
      setFileDropError({ target, message: "Drop one CSV file at a time." });
      return;
    }
    selectCsv(target, files[0]);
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
            <div className="evidence-control">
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
              <EvidenceHelp
                label="Where to get the BalanceHistory response"
                text="In Fidelity, open Portfolio Summary and find the Balance card. Open DevTools (Command-Option-I), choose Network → Fetch/XHR, filter for BalanceHistory, and switch the chart to its longest range. Select the successful request, open Response, and copy only the response JSON—never headers, cookies, request variables, or cURL."
              />
            </div>
            <div className="evidence-control">
              <label
                className={`file-drop${dragTarget === "positions" ? " is-dragging" : ""}`}
                onDragEnter={(event) => handleDragOver(event, "positions")}
                onDragOver={(event) => handleDragOver(event, "positions")}
                onDragLeave={(event) => handleDragLeave(event, "positions")}
                onDrop={(event) => handleDrop(event, "positions")}
              >
                <FileSpreadsheet size={24} />
                <strong>{positions?.name ?? "Positions CSV"}</strong>
                <span>2 of 3 · Fidelity Portfolio Positions download</span>
                <small>{dragTarget === "positions" ? "Drop CSV to select it" : "Drag and drop here, or click to browse"}</small>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  aria-label="Choose Positions CSV"
                  onChange={(event) => selectCsv("positions", event.target.files?.[0])}
                />
              </label>
              {fileDropError?.target === "positions" && <p className="file-drop-error" role="alert">{fileDropError.message}</p>}
              <EvidenceHelp
                label="Where to get the Positions CSV"
                text="In Fidelity, open Portfolio → Positions and confirm the intended account or account group has a populated holdings table. In the Positions grid's actions or overflow menu, choose Download. Upload that CSV here; do not substitute a balances, activity, orders, tax-lot, or statement export."
              />
            </div>
            <div className="evidence-control">
              <label
                className={`file-drop${dragTarget === "cashFlows" ? " is-dragging" : ""}`}
                onDragEnter={(event) => handleDragOver(event, "cashFlows")}
                onDragOver={(event) => handleDragOver(event, "cashFlows")}
                onDragLeave={(event) => handleDragLeave(event, "cashFlows")}
                onDrop={(event) => handleDrop(event, "cashFlows")}
              >
                <FileSpreadsheet size={22} />
                <strong>{cashFlows?.name ?? "Reviewed cash flows CSV"}</strong>
                <span>3 of 3 · normalized Activity &amp; Orders candidates</span>
                <small>{dragTarget === "cashFlows" ? "Drop CSV to select it" : "Drag and drop here, or click to browse"}</small>
                <input
                  type="file"
                  accept=".csv,text/csv"
                  aria-label="Choose reviewed cash flows CSV"
                  onChange={(event) => selectCsv("cashFlows", event.target.files?.[0])}
                />
              </label>
              {fileDropError?.target === "cashFlows" && <p className="file-drop-error" role="alert">{fileDropError.message}</p>}
              <EvidenceHelp
                label="Where to get the reviewed cash flows CSV"
                text="In Fidelity, open Activity & Orders for the same account and dates as BalanceHistory. Choose a Custom range, leave every activity category enabled, then select Download → Download as CSV. Fidelity allows up to 365 days per export, so longer periods need contiguous files. Normalize them and resolve every review candidate before uploading the reviewed CSV."
              />
            </div>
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
