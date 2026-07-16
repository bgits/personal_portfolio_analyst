export interface ReturnViewCsvRow {
  symbol: string;
  name: string;
  currentWeight: number;
  expectedReturnPct: string;
  confidencePct: string;
}

const HEADERS = [
  "symbol",
  "name",
  "current_weight_pct",
  "expected_return_pct",
  "confidence_pct",
  "rationale",
  "source_url",
  "as_of_date",
];

function spreadsheetSafe(value: string, numeric = false): string {
  const trimmed = value.trimStart();
  const isNumber = numeric && value.trim() !== "" && Number.isFinite(Number(value));
  if (!isNumber && ["=", "+", "-", "@"].some((prefix) => trimmed.startsWith(prefix))) {
    return `'${value}`;
  }
  return value;
}

function csvCell(value: string): string {
  if (!/[",\n\r]/.test(value)) return value;
  return `"${value.replaceAll("\"", "\"\"")}"`;
}

function formatPercentage(value: number): string {
  return Number((value * 100).toFixed(6)).toString();
}

export function buildReturnViewsCsv(rows: ReturnViewCsvRow[]): string {
  const lines = [
    HEADERS.join(","),
    ...rows.map((row) => [
      spreadsheetSafe(row.symbol),
      spreadsheetSafe(row.name),
      spreadsheetSafe(formatPercentage(row.currentWeight), true),
      spreadsheetSafe(row.expectedReturnPct, true),
      spreadsheetSafe(row.expectedReturnPct ? row.confidencePct : "", true),
      "",
      "",
      "",
    ].map(csvCell).join(",")),
  ];
  return `${lines.join("\n")}\n`;
}

export function downloadReturnViewsCsv(content: string): void {
  const url = URL.createObjectURL(new Blob([content], { type: "text/csv;charset=utf-8" }));
  const link = document.createElement("a");
  link.href = url;
  link.download = "return-views.csv";
  link.click();
  URL.revokeObjectURL(url);
}
