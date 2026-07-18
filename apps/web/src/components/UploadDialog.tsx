import { Bot, Check, CircleAlert, ClipboardPaste, FileSpreadsheet, LockKeyhole, RefreshCcw, Upload, X } from "lucide-react";
import { useEffect, useState } from "react";
import type { DragEvent } from "react";
import type {
  CashFlowResolution,
  CashFlowReviewPreview,
  PortfolioRecord,
  PortfolioUpdatePreview,
  ProviderReadiness,
} from "../types";
import { HelpTooltip } from "./HelpTooltip";

interface UploadDialogProps {
  open: boolean;
  busy: boolean;
  error: string | null;
  onClose: () => void;
  selectedPortfolio?: PortfolioRecord;
  providerReadiness?: ProviderReadiness | null;
  onPreviewCashFlows: (
    cashFlows: File[],
    reusePriorDecisions: boolean,
  ) => Promise<CashFlowReviewPreview>;
  onImport: (
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
  ) => Promise<void>;
  onPreviewUpdate?: (
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
  ) => Promise<PortfolioUpdatePreview>;
  onUpdate?: (
    name: string,
    positions: File[],
    balanceHistoryPayload: string,
    cashFlows: File[],
    cashFlowResolutions: Record<string, CashFlowResolution>,
    preview: PortfolioUpdatePreview,
  ) => Promise<void>;
}

function codexSetupPrompt(name: string): string {
  return `Use $fidelity-positions-export, $fidelity-balance-history, and $fidelity-cash-flow-history to set up my Fidelity account in the local Portfolio Analyst web app as "${name}". Keep every raw or normalized customer file in a user-selected private directory outside the repository with owner-only permissions. Use the same account boundary for positions, BalanceHistory, and Activity & Orders. Resolve every needs_review cash-flow candidate with me, explicitly confirm complete activity coverage, and only then use the repository's guarded make codex-import harness to attach the account. Do not expose credentials, account identifiers, holdings, balances, transaction descriptions, flow amounts, raw rows, filenames, or private paths in chat or diagnostics. Never call balance growth a return or label date-level flow-adjusted estimates as time-weighted returns.`;
}

type CsvTarget = "cashFlows" | "positions";

function formatRequirements(items: string[]): string {
  if (items.length === 1) return items[0];
  if (items.length === 2) return `${items[0]} and ${items[1]}`;
  return `${items.slice(0, -1).join(", ")}, and ${items.at(-1)}`;
}

const cashFlowAmountFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
});

function formatCashFlowRule(rule: string | null): string {
  return (rule ?? "review needed")
    .replaceAll("_", " ")
    .replace("requires boundary review", "needs review");
}

export function UploadDialog({
  open,
  busy,
  error,
  onClose,
  selectedPortfolio,
  providerReadiness,
  onPreviewCashFlows,
  onImport,
  onPreviewUpdate,
  onUpdate,
}: UploadDialogProps) {
  const [name, setName] = useState("");
  const [positions, setPositions] = useState<File[]>([]);
  const [balanceHistoryPayload, setBalanceHistoryPayload] = useState("");
  const [cashFlows, setCashFlows] = useState<File[]>([]);
  const [flowReviewComplete, setFlowReviewComplete] = useState(false);
  const [mode, setMode] = useState<"codex" | "manual">("codex");
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "error">("idle");
  const [dragTarget, setDragTarget] = useState<CsvTarget | null>(null);
  const [fileDropError, setFileDropError] = useState<{ message: string; target: CsvTarget } | null>(null);
  const [cashFlowPreview, setCashFlowPreview] = useState<CashFlowReviewPreview | null>(null);
  const [cashFlowResolutions, setCashFlowResolutions] = useState<Record<string, CashFlowResolution>>({});
  const [cashFlowPreviewBusy, setCashFlowPreviewBusy] = useState(false);
  const [cashFlowPreviewError, setCashFlowPreviewError] = useState<string | null>(null);
  const [operation, setOperation] = useState<"create" | "update">("create");
  const [updatePreview, setUpdatePreview] = useState<PortfolioUpdatePreview | null>(null);
  const [updatePreviewBusy, setUpdatePreviewBusy] = useState(false);
  const [updatePreviewError, setUpdatePreviewError] = useState<string | null>(null);

  useEffect(() => {
    if (open) {
      const nextOperation = selectedPortfolio && !selectedPortfolio.is_demo ? "update" : "create";
      setOperation(nextOperation);
      setName(nextOperation === "update" ? selectedPortfolio?.name ?? "" : "");
      setMode(nextOperation === "update" ? "manual" : "codex");
      setCopyStatus("idle");
      setPositions([]);
      setBalanceHistoryPayload("");
      setCashFlows([]);
      setFlowReviewComplete(false);
      setDragTarget(null);
      setFileDropError(null);
      setCashFlowPreview(null);
      setCashFlowResolutions({});
      setCashFlowPreviewBusy(false);
      setCashFlowPreviewError(null);
      setUpdatePreview(null);
      setUpdatePreviewBusy(false);
      setUpdatePreviewError(null);
    } else {
      setBalanceHistoryPayload("");
    }
  }, [open, selectedPortfolio]);

  useEffect(() => {
    if (!open) return;
    const priorOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = priorOverflow;
    };
  }, [open]);

  async function copyPrompt() {
    try {
      await navigator.clipboard.writeText(codexSetupPrompt(name.trim()));
      setCopyStatus("copied");
    } catch {
      setCopyStatus("error");
    }
  }

  function resetCashFlowReview() {
    setCashFlowPreview(null);
    setCashFlowResolutions({});
    setCashFlowPreviewError(null);
    setFlowReviewComplete(false);
    setUpdatePreview(null);
    setUpdatePreviewError(null);
  }

  function addCsvs(target: CsvTarget, files: File[]) {
    if (!files.length) return;
    if (files.some((file) => !file.name.toLowerCase().endsWith(".csv"))) {
      setFileDropError({
        target,
        message: `Every selected file for ${target === "positions" ? "Positions" : "reviewed cash flows"} must be a CSV.`,
      });
      return;
    }

    const addUnique = (current: File[]) => {
      const known = new Set(current.map((file) => `${file.name}:${file.size}:${file.lastModified}`));
      return [
        ...current,
        ...files.filter((file) => !known.has(`${file.name}:${file.size}:${file.lastModified}`)),
      ];
    };
    if (target === "positions") {
      setPositions(addUnique);
      setUpdatePreview(null);
    }
    else {
      setCashFlows(addUnique);
      resetCashFlowReview();
    }
    setFileDropError(null);
  }

  function removeCsv(target: CsvTarget, index: number) {
    if (target === "positions") {
      setPositions((current) => current.filter((_, itemIndex) => itemIndex !== index));
      setUpdatePreview(null);
    }
    else {
      setCashFlows((current) => current.filter((_, itemIndex) => itemIndex !== index));
      resetCashFlowReview();
    }
    setFileDropError((current) => current?.target === target ? null : current);
  }

  function handleDragOver(event: DragEvent<HTMLDivElement>, target: CsvTarget) {
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    setDragTarget(target);
  }

  function handleDragLeave(event: DragEvent<HTMLDivElement>, target: CsvTarget) {
    const nextTarget = event.relatedTarget;
    if (nextTarget instanceof Node && event.currentTarget.contains(nextTarget)) return;
    setDragTarget((current) => current === target ? null : current);
  }

  function handleDrop(event: DragEvent<HTMLDivElement>, target: CsvTarget) {
    event.preventDefault();
    setDragTarget(null);
    const files = Array.from(event.dataTransfer.files);
    addCsvs(target, files);
  }

  async function previewCashFlows() {
    if (!cashFlows.length) return;
    setCashFlowPreviewBusy(true);
    setCashFlowPreviewError(null);
    setFlowReviewComplete(false);
    try {
      const preview = await onPreviewCashFlows(cashFlows, operation === "update");
      setCashFlowPreview(preview);
      setCashFlowResolutions(Object.fromEntries(
        preview.review_candidates
          .filter((candidate) => candidate.reused_resolution)
          .map((candidate) => [candidate.id, candidate.reused_resolution!]),
      ));
    } catch (previewError) {
      setCashFlowPreview(null);
      setCashFlowPreviewError(
        previewError instanceof Error ? previewError.message : "Cash-flow preview failed",
      );
    } finally {
      setCashFlowPreviewBusy(false);
    }
  }

  const cashFlowDecisionsComplete = Boolean(
    cashFlowPreview
    && cashFlowPreview.review_candidates.every((candidate) => cashFlowResolutions[candidate.id]),
  );

  const missingManualRequirements = [
    !name.trim() && "an account display name",
    !balanceHistoryPayload.trim() && "a BalanceHistory response",
    !positions.length && "at least one Positions CSV",
    !cashFlows.length && "at least one Fidelity Activity or reviewed cash-flow CSV",
    cashFlows.length && !cashFlowPreview && "a cash-flow preview",
    cashFlowPreview && !cashFlowDecisionsComplete && "a review choice for every flagged cash flow",
    !flowReviewComplete && "the completed cash-flow review confirmation",
  ].filter((requirement): requirement is string => Boolean(requirement));
  const manualReady = missingManualRequirements.length === 0;

  async function previewUpdate() {
    if (!onPreviewUpdate) return;
    setUpdatePreviewBusy(true);
    setUpdatePreviewError(null);
    try {
      setUpdatePreview(await onPreviewUpdate(
        name.trim(),
        positions,
        balanceHistoryPayload.trim(),
        cashFlows,
        cashFlowResolutions,
      ));
    } catch (previewError) {
      setUpdatePreviewError(
        previewError instanceof Error ? previewError.message : "Update preview failed",
      );
    } finally {
      setUpdatePreviewBusy(false);
    }
  }

  if (!open) return null;
  return (
    <div className="dialog-backdrop setup-backdrop" role="presentation">
      <section className="upload-dialog setup-dialog" role="dialog" aria-modal="true" aria-labelledby="upload-title">
        <div className="dialog-heading">
          <div>
            <span>{operation === "update" ? "Returning workflow" : "New analysis"}</span>
            <h2 id="upload-title">{operation === "update" ? "Update Fidelity data" : "Set up Fidelity analysis"}</h2>
          </div>
          <button className="icon-button" onClick={onClose} aria-label="Close account setup" disabled={busy}>
            <X size={19} />
          </button>
        </div>
        {selectedPortfolio && (
          <div className="update-operation" role="group" aria-label="Data workflow">
            <button
              className={operation === "update" ? "active" : ""}
              onClick={() => {
                setOperation("update");
                setName(selectedPortfolio.name);
                setMode("manual");
                resetCashFlowReview();
              }}
            >
              <RefreshCcw size={17} />
              <span><strong>Update this portfolio</strong><small>Keep its history and identity</small></span>
            </button>
            <button
              className={operation === "create" ? "active" : ""}
              onClick={() => {
                setOperation("create");
                setName("");
                setMode("codex");
                resetCashFlowReview();
              }}
            >
              <Upload size={17} />
              <span><strong>Create another portfolio</strong><small>Start a separate account history</small></span>
            </button>
          </div>
        )}
        <div className="setup-mode" role="tablist" aria-label="Account setup method">
          <button role="tab" aria-selected={mode === "codex"} className={mode === "codex" ? "active" : ""} onClick={() => setMode("codex")}>Guided import (AI assistant)</button>
          <button role="tab" aria-selected={mode === "manual"} className={mode === "manual" ? "active" : ""} onClick={() => setMode("manual")}>Import files yourself</button>
        </div>

        {providerReadiness && !providerReadiness.market_data_configured && (
          <div className="provider-readiness-warning" role="status">
            <CircleAlert size={18} aria-hidden="true" />
            <div>
              <strong>Market data is not connected</strong>
              <p>Your account can still be imported. {providerReadiness.unavailable_capabilities.join(", ")} will remain unavailable until the market data connection is configured.</p>
            </div>
          </div>
        )}

        {mode === "codex" ? (
          <div className="codex-setup-path">
            <div className="codex-setup-heading">
              <Bot size={24} />
              <div><strong>Guided Fidelity import</strong><span>AI assistant</span></div>
            </div>
            <p>The assistant gathers and checks information from your signed-in Fidelity tab, then asks you to review any transfers before finishing.</p>
            <ol className="setup-steps">
              <li><span>1</span><div><strong>Current holdings</strong><small>Your latest Fidelity positions file</small></div></li>
              <li><span>2</span><div><strong>Account history</strong><small>Daily values from your Fidelity balance chart</small></div></li>
              <li><span>3</span><div><strong>Deposits and withdrawals</strong><small>Review transfers or other activity that may have moved money</small></div></li>
              <li><span>4</span><div><strong>Check and finish</strong><small>Nothing is added to your analysis until the required information fits together</small></div></li>
            </ol>
            <label className="field-label setup-action-name">
              Account display name
              <input aria-label="Account display name" required value={name} onChange={(event) => { setName(event.target.value); setCopyStatus("idle"); }} placeholder="e.g. Joint brokerage" />
              <small>Used only as the local label for this analysis.</small>
            </label>
            <button className="primary-button primary-button--wide" disabled={!name.trim()} onClick={() => void copyPrompt()}>
              {copyStatus === "copied" ? <Check size={17} /> : <Bot size={17} />}
              {copyStatus === "copied" ? "Instructions copied" : "Copy setup instructions"}
            </button>
            <p className={`copy-status ${copyStatus === "error" ? "copy-status--error" : ""}`} aria-live="polite">
              {copyStatus === "copied" && "Paste the instructions into a Codex task opened from this project."}
              {copyStatus === "error" && "We couldn't copy the instructions. Open this project in Codex and ask it to use the three Fidelity skills."}
              {copyStatus === "idle" && "You sign in to Fidelity yourself. The assistant never asks for your password or verification code."}
            </p>
          </div>
        ) : (
          <div className="manual-setup-path">
            <p className="manual-boundary"><strong>Provide the three required pieces of account information.</strong> We check that they fit together before anything is saved.</p>
            <div className="evidence-control">
              <label className="balance-paste">
                <span className="balance-paste__heading">
                  <ClipboardPaste size={22} />
                  <span><strong>Paste BalanceHistory response</strong><small>1 of 3 · DevTools Response JSON, not request headers</small></span>
                </span>
                <textarea
                  aria-label="Fidelity BalanceHistory response JSON"
                  value={balanceHistoryPayload}
                  onChange={(event) => {
                    setBalanceHistoryPayload(event.target.value);
                    setUpdatePreview(null);
                  }}
                  placeholder={'{"balHistoryDetail":{"balances":[{"date":"MM/DD/YYYY","value":0}]}}'}
                  spellCheck={false}
                />
                <span className="balance-paste__status">
                  {balanceHistoryPayload.trim() ? "Response ready to validate" : "Click here and paste the copied response object"}
                </span>
              </label>
              <HelpTooltip
                label="Where to get the BalanceHistory response"
                text="In Fidelity, open Portfolio Summary and find the Balance card. Open DevTools (Command-Option-I), choose Network → Fetch/XHR, filter for BalanceHistory, and switch the chart to its longest range. Select the successful request, open Response, and copy only the response JSON—never headers, cookies, request variables, or cURL."
              />
            </div>
            <div className="evidence-control">
              <div
                className={`file-drop${dragTarget === "positions" ? " is-dragging" : ""}`}
                onDragEnter={(event) => handleDragOver(event, "positions")}
                onDragOver={(event) => handleDragOver(event, "positions")}
                onDragLeave={(event) => handleDragLeave(event, "positions")}
                onDrop={(event) => handleDrop(event, "positions")}
              >
                <label className="file-drop__target">
                  <FileSpreadsheet size={24} />
                  <strong>Positions CSVs</strong>
                  <span>
                    2 of 3 · {positions.length ? `${positions.length} ${positions.length === 1 ? "file" : "files"} selected` : "Fidelity Portfolio Positions downloads"}
                  </span>
                  <small>{dragTarget === "positions" ? "Drop CSVs to add them" : positions.length ? "Drop or browse to add more CSVs" : "Drag and drop here, or click to browse"}</small>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    multiple
                    aria-label="Choose Positions CSV"
                    onChange={(event) => {
                      addCsvs("positions", Array.from(event.target.files ?? []));
                      event.target.value = "";
                    }}
                  />
                </label>
                {positions.length > 0 && (
                  <ul className="file-selection-list" aria-label="Selected Positions CSVs">
                    {positions.map((file, index) => (
                      <li key={`${file.name}:${file.size}:${file.lastModified}`}>
                        <FileSpreadsheet size={15} />
                        <span title={file.name}>{file.name}</span>
                        <button type="button" aria-label={`Remove ${file.name} from Positions CSVs`} onClick={() => removeCsv("positions", index)}>
                          <X size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {fileDropError?.target === "positions" && <p className="file-drop-error" role="alert">{fileDropError.message}</p>}
              </div>
              <HelpTooltip
                label="Where to get the Positions CSV"
                text="In Fidelity, open Portfolio → Positions and confirm the intended account or account group has a populated holdings table. In the Positions grid's actions or overflow menu, choose Download. Upload the current positions files here; every file must cover the same account or account group and the same point in time. Do not substitute balances, activity, orders, tax-lot, or statement exports."
              />
            </div>
            <div className="evidence-control">
              <div
                className={`file-drop${dragTarget === "cashFlows" ? " is-dragging" : ""}`}
                onDragEnter={(event) => handleDragOver(event, "cashFlows")}
                onDragOver={(event) => handleDragOver(event, "cashFlows")}
                onDragLeave={(event) => handleDragLeave(event, "cashFlows")}
                onDrop={(event) => handleDrop(event, "cashFlows")}
              >
                <label className="file-drop__target">
                  <FileSpreadsheet size={22} />
                  <strong>Activity & reviewed cash flow CSVs</strong>
                  <span>
                    3 of 3 · {cashFlows.length ? `${cashFlows.length} ${cashFlows.length === 1 ? "file" : "files"} selected` : "Fidelity Activity exports or reviewed cash-flow files"}
                  </span>
                  <small>{dragTarget === "cashFlows" ? "Drop CSVs to add them" : cashFlows.length ? "Drop or browse to add more CSVs" : "Drag and drop here, or click to browse"}</small>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    multiple
                    aria-label="Choose Fidelity activity or reviewed cash flows CSV"
                    onChange={(event) => {
                      addCsvs("cashFlows", Array.from(event.target.files ?? []));
                      event.target.value = "";
                    }}
                  />
                </label>
                {cashFlows.length > 0 && (
                  <ul className="file-selection-list" aria-label="Selected Fidelity activity or reviewed cash flow CSVs">
                    {cashFlows.map((file, index) => (
                      <li key={`${file.name}:${file.size}:${file.lastModified}`}>
                        <FileSpreadsheet size={15} />
                        <span title={file.name}>{file.name}</span>
                        <button type="button" aria-label={`Remove ${file.name} from Fidelity activity or reviewed cash flow CSVs`} onClick={() => removeCsv("cashFlows", index)}>
                          <X size={14} />
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {fileDropError?.target === "cashFlows" && <p className="file-drop-error" role="alert">{fileDropError.message}</p>}
                <button
                  type="button"
                  className="secondary-button cash-flow-preview-button"
                  disabled={!cashFlows.length || cashFlowPreviewBusy}
                  onClick={() => void previewCashFlows()}
                >
                  {cashFlowPreviewBusy ? "Inspecting activity…" : cashFlowPreview ? "Review again" : "Review selected activity"}
                </button>
              </div>
              <HelpTooltip
                label="Where to get the Fidelity activity CSV"
                text="In Fidelity, open Activity & Orders for the same account and dates as BalanceHistory. Choose a Custom range, leave every activity category enabled, then select Download → Download as CSV. Fidelity allows up to 365 days per export, so longer periods need contiguous files. Upload the raw exports here; we check them locally and ask you to review any activity that could have moved money into or out of the account."
              />
              {cashFlowPreviewError && <p className="cash-flow-review-error" role="alert">{cashFlowPreviewError}</p>}
              {cashFlowPreview && (
                <div className="cash-flow-review-panel" aria-label="Cash-flow review">
                  <div className="cash-flow-review-summary">
                    <strong>
                      {cashFlowPreview.input_kind === "fidelity_activity" ? "Activity checked" : "Reviewed activity checked"}
                    </strong>
                    <span>
                      {cashFlowPreview.accepted_external_flows} confirmed deposits or withdrawals · {cashFlowPreview.review_candidates.length} need {cashFlowPreview.review_candidates.length === 1 ? "review" : "reviews"}
                    </span>
                  </div>
                  {cashFlowPreview.review_candidates.map((candidate) => {
                    const amount = candidate.amount === null ? null : Number(candidate.amount);
                    return (
                      <label className="cash-flow-review-row" key={candidate.id}>
                        <span>
                          <strong>{candidate.date}</strong>
                          <small>{amount === null ? "Amount unavailable" : cashFlowAmountFormatter.format(amount)} · {formatCashFlowRule(candidate.rule)}</small>
                          {candidate.reused_resolution && <small className="cash-flow-reused">Prior decision reused · change if needed</small>}
                        </span>
                        <select
                          aria-label={`Review cash-flow item ${candidate.id}`}
                          value={cashFlowResolutions[candidate.id] ?? ""}
                          onChange={(event) => {
                            const resolution = event.target.value as CashFlowResolution | "";
                            setCashFlowResolutions((current) => {
                              if (!resolution) {
                                const next = { ...current };
                                delete next[candidate.id];
                                return next;
                              }
                              return { ...current, [candidate.id]: resolution };
                            });
                            setFlowReviewComplete(false);
                            setUpdatePreview(null);
                          }}
                        >
                          <option value="">Choose how to treat this activity</option>
                          {amount !== null && amount > 0 && <option value="deposit">External deposit</option>}
                          {amount !== null && amount < 0 && <option value="withdrawal">External withdrawal</option>}
                          <option value="non_external">Not external</option>
                        </select>
                      </label>
                    );
                  })}
                  {cashFlowDecisionsComplete && <p className="cash-flow-review-ready">All flagged activity has been reviewed. Confirm the date range below.</p>}
                </div>
              )}
            </div>
            <label className={`review-attestation${cashFlowDecisionsComplete ? "" : " is-disabled"}`}>
              <input
                type="checkbox"
                checked={flowReviewComplete}
                disabled={!cashFlowDecisionsComplete}
                onChange={(event) => {
                  setFlowReviewComplete(event.target.checked);
                  setUpdatePreview(null);
                }}
              />
              <span>
                {cashFlowDecisionsComplete
                  ? "I reviewed every flagged item and confirmed that the uploaded activity covers this account and date range."
                  : "Check the selected activity and review every flagged item before confirming the date range."}
              </span>
            </label>
            <label className="field-label setup-action-name">
              Account display name
              <input aria-label="Account display name" required value={name} onChange={(event) => { setName(event.target.value); setCopyStatus("idle"); setUpdatePreview(null); }} placeholder="e.g. Joint brokerage" />
              <small>Used only as the local label for this analysis.</small>
            </label>
            {error && <p className="dialog-error">{error}</p>}
            <p
              id="manual-import-readiness"
              className={`import-readiness ${manualReady ? "import-readiness--ready" : "import-readiness--blocked"}`}
              role="status"
            >
              {manualReady
                ? "Everything is ready to check and import."
                : `Still needed: ${formatRequirements(missingManualRequirements)}.`}
            </p>
            {updatePreviewError && <p className="dialog-error" role="alert">{updatePreviewError}</p>}
            {operation === "update" && updatePreview && (
              <div className="update-preview" aria-label="Proposed portfolio changes">
                <div><span>Saved version</span><strong>{updatePreview.current_revision_number} → {updatePreview.next_revision_number}</strong></div>
                <div><span>New valuation days</span><strong>{updatePreview.added_valuation_dates}</strong></div>
                <div><span>Holdings added</span><strong>{updatePreview.holdings_added.length}</strong></div>
                <div><span>Holdings removed</span><strong>{updatePreview.holdings_removed.length}</strong></div>
                <p>
                  {updatePreview.holdings_changed.length} changed · {updatePreview.reused_cash_flow_decisions} prior cash-flow {updatePreview.reused_cash_flow_decisions === 1 ? "decision" : "decisions"} reused
                </p>
                {(updatePreview.factor_analysis_invalidated || updatePreview.passive_replica_invalidated) && (
                  <p>Factor or passive-comparison results based on the previous holdings will be cleared. You can rebuild them after the update.</p>
                )}
              </div>
            )}
            <button
              className="primary-button primary-button--wide"
              aria-describedby="manual-import-readiness"
              disabled={busy || updatePreviewBusy || !manualReady}
              onClick={() => {
                if (!positions.length || !cashFlows.length) return;
                if (operation === "update") {
                  if (!updatePreview) void previewUpdate();
                  else if (onUpdate) void onUpdate(name.trim(), positions, balanceHistoryPayload.trim(), cashFlows, cashFlowResolutions, updatePreview);
                } else {
                  void onImport(name.trim(), positions, balanceHistoryPayload.trim(), cashFlows, cashFlowResolutions);
                }
              }}
            >
              {operation === "update" ? <RefreshCcw size={17} /> : <Upload size={17} />}
              {busy
                ? "Applying update…"
                : updatePreviewBusy
                  ? "Comparing changes…"
                  : operation === "update"
                    ? updatePreview
                      ? "Apply update"
                      : "Review proposed update"
                    : "Import data"}
            </button>
          </div>
        )}
        <div className="privacy-note setup-privacy-note">
          <LockKeyhole size={17} />
          <span>{mode === "codex"
            ? "Requires Codex desktop. Your Fidelity files remain in the private folder you choose; the dashboard saves only the account history, holdings, and analysis it needs."
            : "Your original response and files are checked on this device, then discarded. Only the account history, holdings, and analysis needed for your dashboard are saved locally."}</span>
        </div>
      </section>
    </div>
  );
}
