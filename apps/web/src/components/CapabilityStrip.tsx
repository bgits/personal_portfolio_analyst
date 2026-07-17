import { Check, LockKeyhole, TriangleAlert } from "lucide-react";
import { hideMarketDataVendor } from "../lib/presentationCopy";
import type { Capability } from "../types";

export function CapabilityStrip({ capabilities }: { capabilities: Capability[] }) {
  return (
    <section className="capability-strip" aria-label="Analysis availability">
      {capabilities.map((capability) => {
        const status = hideMarketDataVendor(capability.status);
        const detail = hideMarketDataVendor(capability.detail);
        const Icon = capability.available
          ? Check
          : ["risk", "factors"].includes(capability.key)
            ? TriangleAlert
            : LockKeyhole;
        return (
          <div
            className="capability"
            key={capability.key}
            title={detail}
            aria-label={`${capability.label}: ${status}. ${detail}`}
          >
            <Icon size={15} />
            <span>{capability.label}</span>
            <strong>{status}</strong>
          </div>
        );
      })}
    </section>
  );
}
