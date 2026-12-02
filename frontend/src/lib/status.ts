export type Tone = "neutral" | "primary" | "success" | "warning" | "danger" | "info";

export function machineStatusTone(status: string): Tone {
  switch (status) {
    case "running":
      return "success";
    case "ready":
      return "info";
    case "reserved":
      return "primary";
    case "repairing":
    case "scheduled_service":
      return "warning";
    case "broken":
    case "out_of_service":
      return "danger";
    default:
      return "neutral";
  }
}

export function priorityTone(priority: string): Tone {
  if (priority === "urgent") return "danger";
  if (priority === "important") return "warning";
  return "neutral";
}

export function orderStatusTone(status: string): Tone {
  if (status === "active") return "info";
  if (status === "completed") return "success";
  return "neutral";
}

export function severityTone(severity: string): Tone {
  switch (severity) {
    case "critical":
      return "danger";
    case "warning":
      return "warning";
    case "success":
      return "success";
    default:
      return "info";
  }
}

export function utilizationTone(value: number): Tone {
  if (value >= 85) return "success";
  if (value >= 60) return "info";
  if (value > 0) return "warning";
  return "neutral";
}
