import rawProjectData from "@/data/project-data.json";

export interface Money {
  currency: string;
  minorUnits: number;
}

export interface DatasetMetadata {
  label: string;
  version: string;
  asOfDate: string;
  window: {
    firstTransactionDate: string;
    lastTransactionDate: string;
  };
  recordCounts: {
    sourceTables: number;
    transactions: number;
    eligiblePurchases: number;
    settlements: number;
  };
}

export interface NavigationItem {
  id: string;
  label: string;
}

export interface DayHistory {
  incidentEnd: string;
  days: {
    date: string;
    eligibleCount: number;
    exceptionCount: number;
    exceptionRateBps: number;
    limitBps: number;
    overLimit: boolean;
  }[];
}

export interface MetricDefinition {
  id: string;
  label: string;
  definition: string;
  population: string;
  grain: string;
  currencyBoundary: string;
  model: string;
  queryId: string;
  toleranceMinorUnits?: number;
}

export interface SourceEntity {
  name: string;
  grain: string;
  key: string;
  role: string;
}

export interface SourceRelationship {
  from: string;
  to: string;
  cardinality: string;
  note: string;
}

export interface Scenario {
  id: string;
  label: string;
  kind: string;
  date: string;
  currency: string;
  merchantCategory: string;
  expectedSignal: string;
  disclosure: string;
}

export interface InvestigationStep {
  id: string;
  label: string;
  question: string;
  queryId: string;
  model: string;
  sql: string;
  reading: string;
}

export interface DailyCloseRow {
  closeDate: string;
  analysisAsOfDate: string;
  currency: string;
  eligibleCount: number;
  matchedCount: number;
  coverageBps: number;
  overdueValue: Money;
  feeDelta: Money;
}

export interface SegmentFinding {
  merchantCategory: string;
  currency: string;
  eligibleCount: number;
  exceptionCount: number;
  exceptionRateBps: number;
  primaryReason: string;
  overdueValue: Money;
}

export interface ExceptionReason {
  id: string;
  label: string;
  count: number;
  affectedValue: Money;
}

export interface TraceEvidence {
  paymentId: string;
  scenarioId: string;
  transactionDate: string;
  merchantCategory: string;
  currency: string;
  status: string;
  gross: Money;
  applicableTerm: {
    validFrom: string;
    validTo: string | null;
    feeRateBps: number;
    settlementSlaDays: number;
  };
  expectedFee: Money;
  recordedFee: Money;
  expectedSettlementDate: string;
  recordedSettlementDate: string | null;
  flags: string[];
  primaryLabel: string;
  whyFlagged: string;
  queryId: string;
  model: string;
}

export interface QualityResult {
  checkId: string;
  label: string;
  status: "pass" | "warn" | "fail";
  checkedRows: number;
  detail: string;
}

export interface ModelDefinition {
  name: string;
  grain: string;
  purpose: string;
}

export interface WorkbenchView {
  id: string;
  label: string;
  purpose: string;
}

export type Outcome =
  | "matched" | "missing" | "currency_mismatch" | "amount_mismatch"
  | "fee_mismatch" | "late" | "disputed";

export interface TallySide {
  currency: string;
  grossMinorUnits: number;
  feeMinorUnits: number;
}

/** One real payment as two halves: what the contract expects (stock) and what
 *  was recorded (foil, null when nothing arrived). SQL decided the outcome. */
export interface Tally {
  paymentId: string;
  outcome: Outcome;
  flags: string[];
  merchantCategory: string;
  dueDate: string;
  settledDate: string | null;
  stock: TallySide;
  foil: TallySide | null;
  sentence: string;
}

export interface ClosePayment {
  id: string;
  category: string;
  reason: Outcome;
  matched: boolean;
  grossMinorUnits: number;
}

/** One real trace_payment call, replayed by the "Ask Claude" chapter. The MCP
 *  server's parity test asserts `result` equals the live tool output. */
export interface AskEvidence {
  question: string;
  call: { tool: "trace_payment"; arguments: { payment_id: number } };
  result: {
    scenario: string;
    as_of_date: string;
    primary_reason: string;
    exception_reasons: string[];
    days_overdue: number;
    settlement_status: string | null;
    fee_delta_minor_units: number | null;
  };
  answer: string;
  tools: { name: string; purpose: string }[];
}

/** Headline of the live MCP evaluation, counted only on golden questions that
 *  were answered both through the registry tools and as free-form SQL against
 *  the raw tables. `datasetVersion` is the snapshot that run was measured on. */
export interface EvaluationSummary {
  model: string;
  datasetVersion: string;
  toolPath: { correct: number; total: number };
  ownSql: { correct: number; total: number };
}

export interface CaseStudyDataV2 {
  schemaVersion: 2;
  dataset: DatasetMetadata;
  build: {
    commitSha: string;
    generatedAt: string;
    runtimeLabel: string;
  };
  navigation: NavigationItem[];
  question: {
    stakeholder: string;
    conciseAnswer: string;
    operationalDecision: string;
  };
  metricDefinitions: MetricDefinition[];
  sourceModel: {
    entities: SourceEntity[];
    relationships: SourceRelationship[];
  };
  scenarios: Scenario[];
  selectedScenarioId: string;
  investigationSteps: InvestigationStep[];
  dailyClose: DailyCloseRow[];
  segmentFindings: SegmentFinding[];
  exceptionSummary: ExceptionReason[];
  primaryLabelPrecedence: string[];
  trace: TraceEvidence;
  tallies: Tally[];
  closePayments: ClosePayment[];
  dayHistory: DayHistory;
  ask: AskEvidence;
  evaluation: EvaluationSummary | null;
  recommendation: {
    finding: string;
    action: string;
    owner: string;
    successMetricId: string;
  };
  validation: {
    explainModel: string;
    explainQueryId: string;
    explainSql: string;
    plan: string[];
    qualityResults: QualityResult[];
  };
  models: ModelDefinition[];
  limitations: string[];
  workbench: {
    views: WorkbenchView[];
    journey: string[];
    sleepDisclosure: string;
  };
  reproduction: {
    commands: string[];
    compatibilityEngines: string[];
  };
}

export const projectData = rawProjectData as CaseStudyDataV2;
