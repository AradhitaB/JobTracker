import type { Phase, OutreachStatus } from "../../types/api";

const phaseColors: Record<Phase, string> = {
  saved:             "bg-gray-100 text-gray-700",
  applied:           "bg-blue-100 text-blue-700",
  recruiter_screen:  "bg-purple-100 text-purple-700",
  phone_screen:      "bg-indigo-100 text-indigo-700",
  technical_screen:  "bg-yellow-100 text-yellow-700",
  onsite:            "bg-orange-100 text-orange-700",
  offer:             "bg-green-100 text-green-700",
  accepted:          "bg-emerald-100 text-emerald-800",
  rejected:          "bg-red-100 text-red-700",
  withdrawn:         "bg-gray-200 text-gray-600",
  ghosted:           "bg-slate-100 text-slate-500",
};

const phaseLabels: Record<Phase, string> = {
  saved:            "Saved",
  applied:          "Applied",
  recruiter_screen: "Recruiter Screen",
  phone_screen:     "Phone Screen",
  technical_screen: "Technical Screen",
  onsite:           "Onsite",
  offer:            "Offer",
  accepted:         "Accepted",
  rejected:         "Rejected",
  withdrawn:        "Withdrawn",
  ghosted:          "Ghosted",
};

const outreachColors: Record<OutreachStatus, string> = {
  not_contacted: "bg-gray-100 text-gray-600",
  messaged:      "bg-blue-100 text-blue-700",
  replied:       "bg-green-100 text-green-700",
  met:           "bg-purple-100 text-purple-700",
  referred:      "bg-emerald-100 text-emerald-800",
};

const outreachLabels: Record<OutreachStatus, string> = {
  not_contacted: "Not Contacted",
  messaged:      "Messaged",
  replied:       "Replied",
  met:           "Met",
  referred:      "Referred",
};

export function PhaseBadge({ phase }: { phase: Phase }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${phaseColors[phase]}`}>
      {phaseLabels[phase]}
    </span>
  );
}

export function OutreachBadge({ status }: { status: OutreachStatus }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${outreachColors[status]}`}>
      {outreachLabels[status]}
    </span>
  );
}
