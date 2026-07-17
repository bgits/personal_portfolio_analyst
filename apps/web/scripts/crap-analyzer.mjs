import { readdir, readFile } from "node:fs/promises";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

import ts from "typescript";

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const WEB_ROOT = path.resolve(SCRIPT_DIR, "..");
const REPO_ROOT = path.resolve(WEB_ROOT, "../..");

export function crapScore(complexity, coveragePercent) {
  const coverage = Math.min(100, Math.max(0, coveragePercent)) / 100;
  return complexity ** 2 * (1 - coverage) ** 3 + complexity;
}

export function riskForScore(score) {
  if (score <= 5) return "low";
  if (score < 30) return "moderate";
  return "high";
}

function isFunctionLike(node) {
  return ts.isFunctionDeclaration(node)
    || ts.isMethodDeclaration(node)
    || ts.isConstructorDeclaration(node)
    || ts.isGetAccessorDeclaration(node)
    || ts.isSetAccessorDeclaration(node)
    || ts.isFunctionExpression(node)
    || ts.isArrowFunction(node);
}

function nodeName(node, sourceFile) {
  if (node.name) return node.name.getText(sourceFile);
  const parent = node.parent;
  if (ts.isVariableDeclaration(parent) && parent.name) return parent.name.getText(sourceFile);
  if (ts.isPropertyAssignment(parent) || ts.isPropertyDeclaration(parent)) {
    return parent.name.getText(sourceFile);
  }
  const { line } = sourceFile.getLineAndCharacterOfPosition(node.getStart(sourceFile));
  if (ts.isJsxAttribute(parent)) return `${parent.name.getText(sourceFile)}@${line + 1}`;
  if (ts.isCallExpression(parent)) return `<callback@${line + 1}>`;
  return `<anonymous@${line + 1}>`;
}

function functionRange(node, sourceFile) {
  const startOffset = node.getStart(sourceFile);
  const endOffset = node.end;
  const start = sourceFile.getLineAndCharacterOfPosition(startOffset);
  const end = sourceFile.getLineAndCharacterOfPosition(endOffset);
  return {
    startOffset,
    endOffset,
    start: { line: start.line + 1, column: start.character },
    end: { line: end.line + 1, column: end.character },
  };
}

function collectFunctions(sourceFile) {
  const functions = [];

  function visit(node, scope) {
    let childScope = scope;
    if (isFunctionLike(node) && node.body) {
      const localName = nodeName(node, sourceFile);
      const name = [...scope, localName].join(".");
      functions.push({ node, name, ...functionRange(node, sourceFile) });
      childScope = [...scope, localName];
    } else if ((ts.isClassDeclaration(node) || ts.isClassExpression(node)) && node.name) {
      childScope = [...scope, node.name.getText(sourceFile)];
    }
    ts.forEachChild(node, (child) => visit(child, childScope));
  }

  visit(sourceFile, []);
  return functions;
}

function calculateComplexity(root) {
  let complexity = 1;

  function visit(node) {
    if (node !== root && isFunctionLike(node)) return;
    if (
      ts.isIfStatement(node)
      || ts.isConditionalExpression(node)
      || ts.isForStatement(node)
      || ts.isForInStatement(node)
      || ts.isForOfStatement(node)
      || ts.isWhileStatement(node)
      || ts.isDoStatement(node)
      || ts.isCatchClause(node)
      || ts.isCaseClause(node)
    ) {
      complexity += 1;
    }
    if (ts.isBinaryExpression(node)) {
      const decisionOperators = new Set([
        ts.SyntaxKind.AmpersandAmpersandToken,
        ts.SyntaxKind.BarBarToken,
        ts.SyntaxKind.QuestionQuestionToken,
        ts.SyntaxKind.AmpersandAmpersandEqualsToken,
        ts.SyntaxKind.BarBarEqualsToken,
        ts.SyntaxKind.QuestionQuestionEqualsToken,
      ]);
      if (decisionOperators.has(node.operatorToken.kind)) complexity += 1;
    }
    if (node.questionDotToken) complexity += 1;
    ts.forEachChild(node, visit);
  }

  if (root.body) visit(root.body);
  return complexity;
}

function locationKey(location) {
  return location.line * 1_000_000 + location.column;
}

function containsLocation(info, location) {
  const key = locationKey(location);
  return locationKey(info.start) <= key && key <= locationKey(info.end);
}

function ownedLocation(info, location, descendants) {
  return containsLocation(info, location)
    && !descendants.some((child) => containsLocation(child, location));
}

function coverageForFunction(info, allFunctions, coverage) {
  const descendants = allFunctions.filter(
    (candidate) => candidate !== info
      && info.startOffset <= candidate.startOffset
      && candidate.endOffset <= info.endOffset,
  );
  let coveredItems = 0;
  let totalItems = 0;

  for (const [id, location] of Object.entries(coverage.statementMap ?? {})) {
    if (!ownedLocation(info, location.start, descendants)) continue;
    totalItems += 1;
    if (Number(coverage.s?.[id] ?? 0) > 0) coveredItems += 1;
  }

  for (const [id, branch] of Object.entries(coverage.branchMap ?? {})) {
    const location = branch.loc?.start ?? branch.locations?.[0]?.start;
    if (!location || !ownedLocation(info, location, descendants)) continue;
    const counts = coverage.b?.[id] ?? [];
    totalItems += counts.length;
    coveredItems += counts.filter((count) => Number(count) > 0).length;
  }

  if (totalItems === 0) {
    const functionMatch = Object.entries(coverage.fnMap ?? {}).find(([, candidate]) => {
      const location = candidate.decl?.start ?? candidate.loc?.start;
      return location && ownedLocation(info, location, descendants);
    });
    if (functionMatch) {
      totalItems = 1;
      coveredItems = Number(coverage.f?.[functionMatch[0]] ?? 0) > 0 ? 1 : 0;
    }
  }

  return totalItems ? (100 * coveredItems) / totalItems : 0;
}

function scriptKind(filePath) {
  if (filePath.endsWith(".tsx")) return ts.ScriptKind.TSX;
  if (filePath.endsWith(".jsx")) return ts.ScriptKind.JSX;
  if (filePath.endsWith(".js")) return ts.ScriptKind.JS;
  return ts.ScriptKind.TS;
}

export function analyzeSource(source, filePath, coverage = {}, displayPath = filePath) {
  const sourceFile = ts.createSourceFile(
    filePath,
    source,
    ts.ScriptTarget.Latest,
    true,
    scriptKind(filePath),
  );
  const functions = collectFunctions(sourceFile);
  return functions.map((info) => {
    const complexity = calculateComplexity(info.node);
    const coveragePercent = coverageForFunction(info, functions, coverage);
    const score = crapScore(complexity, coveragePercent);
    return {
      language: filePath.endsWith(".js") || filePath.endsWith(".jsx") ? "javascript" : "typescript",
      path: displayPath.split(path.sep).join("/"),
      function: info.name,
      line: info.start.line,
      complexity,
      coverage: Math.round(coveragePercent * 100) / 100,
      score: Math.round(score * 100) / 100,
      risk: riskForScore(score),
    };
  });
}

async function sourceFiles(directory) {
  const files = [];
  for (const item of await readdir(directory, { withFileTypes: true })) {
    const itemPath = path.join(directory, item.name);
    if (item.isDirectory()) {
      if (item.name !== "test") files.push(...await sourceFiles(itemPath));
    } else if (
      /\.[jt]sx?$/.test(item.name)
      && !/\.(test|spec)\.[jt]sx?$/.test(item.name)
      && !item.name.endsWith(".d.ts")
    ) {
      files.push(itemPath);
    }
  }
  return files.sort();
}

function coverageByAbsolutePath(payload) {
  const byPath = new Map();
  for (const [rawPath, coverage] of Object.entries(payload)) {
    const candidates = [rawPath, coverage.path].filter(Boolean);
    for (const candidate of candidates) {
      byPath.set(path.resolve(candidate), coverage);
    }
  }
  return byPath;
}

export async function analyzeProject({
  coveragePath,
  sourceRoot = path.join(WEB_ROOT, "src"),
  repositoryRoot = REPO_ROOT,
}) {
  const coveragePayload = JSON.parse(await readFile(coveragePath, "utf8"));
  const coverageFiles = coverageByAbsolutePath(coveragePayload);
  const entries = [];
  for (const filePath of await sourceFiles(sourceRoot)) {
    const source = await readFile(filePath, "utf8");
    entries.push(...analyzeSource(
      source,
      filePath,
      coverageFiles.get(path.resolve(filePath)) ?? {},
      path.relative(repositoryRoot, filePath),
    ));
  }
  return entries.sort((left, right) => (
    right.score - left.score
    || right.complexity - left.complexity
    || left.path.localeCompare(right.path)
    || left.line - right.line
    || left.function.localeCompare(right.function)
  ));
}

function parseArguments(argv) {
  const coverageIndex = argv.indexOf("--coverage");
  if (coverageIndex === -1 || !argv[coverageIndex + 1]) {
    throw new Error("Usage: node crap-analyzer.mjs --coverage <coverage-final.json>");
  }
  return { coveragePath: path.resolve(argv[coverageIndex + 1]) };
}

async function main() {
  const options = parseArguments(process.argv.slice(2));
  const entries = await analyzeProject(options);
  process.stdout.write(`${JSON.stringify(entries)}\n`);
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((error) => {
    process.stderr.write(`${error.stack ?? error}\n`);
    process.exitCode = 1;
  });
}
