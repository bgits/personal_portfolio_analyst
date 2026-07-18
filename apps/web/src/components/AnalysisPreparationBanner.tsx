import {
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  LoaderCircle,
  Settings2,
} from "lucide-react";
import { shortDateTime } from "../lib/format";
import type {
  AnalysisPreparation,
  AnalysisPreparationTask,
  PageKey,
} from "../types";

const TASK_DESTINATION: Partial<Record<AnalysisPreparationTask["key"], PageKey>> = {
  style_factors: "exposures",
  passive_replica: "passive-comparison",
  benchmark: "performance",
  security_history: "risk",
};

function TaskIcon({ task }: { task: AnalysisPreparationTask }) {
  if (task.status === "ready") return <Check size={15} aria-hidden="true" />;
  if (task.status === "paused") return <Clock3 size={15} aria-hidden="true" />;
  if (task.status === "queued" || task.status === "running") {
    return <LoaderCircle className="analysis-preparation-spin" size={15} aria-hidden="true" />;
  }
  return <CircleAlert size={15} aria-hidden="true" />;
}

function taskStatus(task: AnalysisPreparationTask): string {
  if (task.status === "ready") return "Ready";
  if (task.status === "paused") {
    return task.total_units > 0
      ? `${task.completed_units} of ${task.total_units} processed · waiting`
      : "Waiting for capacity";
  }
  if (task.status === "queued") return "Queued";
  if (task.status === "running") {
    return task.total_units > 0
      ? `${task.completed_units} of ${task.total_units} processed`
      : "In progress";
  }
  if (task.status === "not_eligible" && task.key === "security_history") {
    return "Collection complete · model gate not met";
  }
  if (task.status === "not_eligible") return "Not yet eligible";
  if (task.status === "action_required") return "Setup needed";
  return "Needs attention";
}

function heading(preparation: AnalysisPreparation): string {
  if (preparation.status === "ready") return "Your supporting analysis is ready";
  if (preparation.status === "paused") return "Preparation is waiting for provider capacity";
  if (preparation.status === "action_required") return "Some analysis needs setup";
  if (preparation.status === "partial") return "Some analysis is ready";
  if (preparation.status === "failed") return "Preparation needs attention";
  return "Preparing your analysis";
}

export function AnalysisPreparationBanner({
  preparation,
  onNavigate,
}: {
  preparation: AnalysisPreparation;
  onNavigate: (page: PageKey) => void;
}) {
  const active = ["queued", "running", "paused"].includes(preparation.status);
  const attentionTasks = preparation.tasks.filter((task) => task.status !== "ready");
  return (
    <section
      className={`analysis-preparation analysis-preparation--${preparation.status}`}
      aria-labelledby="analysis-preparation-heading"
      role="status"
    >
      <div className="analysis-preparation__summary">
        <div className="analysis-preparation__mark" aria-hidden="true">
          {active
            ? <LoaderCircle className="analysis-preparation-spin" size={20} />
            : preparation.status === "ready"
              ? <Check size={20} />
              : <Settings2 size={20} />}
        </div>
        <div>
          <span>Account analysis</span>
          <h2 id="analysis-preparation-heading">{heading(preparation)}</h2>
          <p>{preparation.detail}</p>
        </div>
        <div className="analysis-preparation__timing">
          {preparation.estimated_ready_at && active ? (
            <><small>Estimated availability</small><strong>{shortDateTime(preparation.estimated_ready_at)}</strong></>
          ) : preparation.status === "ready" ? (
            <><small>Current revision</small><strong>Ready to review</strong></>
          ) : !preparation.market_data_configured ? (
            <><small>Market data</small><strong>Not connected</strong></>
          ) : null}
        </div>
      </div>

      <div className="analysis-preparation__tasks" aria-label="Analysis preparation tasks">
        {preparation.tasks.map((task) => {
          const destination = TASK_DESTINATION[task.key];
          return (
            <button
              type="button"
              className={`analysis-preparation-task analysis-preparation-task--${task.status}`}
              onClick={() => destination && onNavigate(destination)}
              disabled={!destination}
              title={task.detail}
              key={task.key}
            >
              <TaskIcon task={task} />
              <span><strong>{task.label}</strong><small>{taskStatus(task)}</small></span>
              {destination && <ChevronRight size={15} aria-hidden="true" />}
            </button>
          );
        })}
      </div>

      {attentionTasks.length > 0 && (
        <div className="analysis-preparation__details" aria-label="Preparation details">
          {attentionTasks.map((task) => (
            <div className={`analysis-preparation-detail analysis-preparation-detail--${task.status}`} key={task.key}>
              <TaskIcon task={task} />
              <div>
                <strong>{task.label}</strong>
                <p>{task.detail}</p>
                {(task.next_retry_at || task.estimated_ready_at) && (
                  <small>
                    {task.next_retry_at && <>Resumes automatically {shortDateTime(task.next_retry_at)}</>}
                    {task.next_retry_at && task.estimated_ready_at && " · "}
                    {task.estimated_ready_at && <>Estimated availability {shortDateTime(task.estimated_ready_at)}</>}
                  </small>
                )}
              </div>
            </div>
          ))}
        </div>
      )}

      <p className="analysis-preparation__estimate">{preparation.estimate_detail}</p>
    </section>
  );
}
