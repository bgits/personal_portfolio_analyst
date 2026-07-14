import { Check, LockKeyhole, TriangleAlert } from "lucide-react";
import type { Capability } from "../types";

export function CapabilityStrip({ capabilities }: { capabilities: Capability[] }) {
  return (
    <section className="capability-strip" aria-label="Analysis availability">
      {capabilities.map((capability) => {
        const Icon = capability.available
          ? Check
          : ["risk", "factors"].includes(capability.key)
            ? TriangleAlert
            : LockKeyhole;
        return (
          <div
            className="capability"
            key={capability.key}
            title={capability.detail}
            aria-label={`${capability.label}: ${capability.status}. ${capability.detail}`}
          >
            <Icon size={15} />
            <span>{capability.label}</span>
            <strong>{capability.status}</strong>
          </div>
        );
      })}
    </section>
  );
}
