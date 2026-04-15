import { useQuery } from "@tanstack/react-query";
import { jobsApi } from "../api/jobs";
import type { Phase } from "../types/api";

const PHASE_ORDER: Phase[] = [
  "applied", "recruiter_screen", "phone_screen", "technical_screen",
  "onsite", "offer", "accepted", "rejected", "withdrawn", "ghosted",
];

const PHASE_COLORS: Record<Phase, string> = {
  saved:            "bg-gray-300",
  applied:          "bg-blue-400",
  recruiter_screen: "bg-purple-400",
  phone_screen:     "bg-indigo-400",
  technical_screen: "bg-yellow-400",
  onsite:           "bg-orange-400",
  offer:            "bg-green-400",
  accepted:         "bg-emerald-500",
  rejected:         "bg-red-400",
  withdrawn:        "bg-gray-400",
  ghosted:          "bg-slate-300",
};

function StatCard({ label, value }: { label: string; value: number | string }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-gray-500">{label}</p>
      <p className="mt-1 text-2xl font-bold text-gray-900">{value}</p>
    </div>
  );
}

export function DashboardPage() {
  const { data } = useQuery({
    queryKey: ["jobs", { page: 1, page_size: 500 }],
    queryFn: () => jobsApi.list({ page: 1, page_size: 500 }),
  });

  const jobs = data?.items ?? [];

  // Count by phase
  const phaseCounts = jobs.reduce<Record<string, number>>((acc, j) => {
    acc[j.phase] = (acc[j.phase] ?? 0) + 1;
    return acc;
  }, {});

  const totalApplied = jobs.filter((j) => j.phase !== "saved").length;
  const activeCount = jobs.filter((j) =>
    ["applied", "recruiter_screen", "phone_screen", "technical_screen", "onsite", "offer"].includes(j.phase)
  ).length;
  const offerCount = phaseCounts["offer"] ?? 0;

  // Average comp
  const withComp = jobs.filter((j) => j.comp_min && j.comp_max);
  const avgComp = withComp.length
    ? Math.round(withComp.reduce((sum, j) => sum + ((j.comp_min! + j.comp_max!) / 2), 0) / withComp.length)
    : null;

  return (
    <div className="flex flex-col gap-6">
      <h2 className="text-xl font-semibold text-gray-900">Overview</h2>

      {/* Stat cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard label="Total Applied" value={totalApplied} />
        <StatCard label="Active Pipeline" value={activeCount} />
        <StatCard label="Offers" value={offerCount} />
        <StatCard label="Avg Comp" value={avgComp ? `$${(avgComp / 1000).toFixed(0)}k` : "—"} />
      </div>

      {/* Phase funnel */}
      <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-gray-700 mb-4">Application Funnel</h3>
        <div className="space-y-2">
          {PHASE_ORDER.map((phase) => {
            const count = phaseCounts[phase] ?? 0;
            const pct = totalApplied > 0 ? (count / totalApplied) * 100 : 0;
            return (
              <div key={phase} className="flex items-center gap-3">
                <span className="w-36 text-right text-xs text-gray-500 capitalize">
                  {phase.replace(/_/g, " ")}
                </span>
                <div className="flex-1 h-5 bg-gray-100 rounded-full overflow-hidden">
                  <div
                    className={`h-full rounded-full transition-all ${PHASE_COLORS[phase]}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
                <span className="w-8 text-xs font-medium text-gray-700 text-right">{count}</span>
              </div>
            );
          })}
        </div>
      </div>

      {/* Top industries */}
      {jobs.length > 0 && (() => {
        const industries = jobs.reduce<Record<string, number>>((acc, j) => {
          if (j.industry) acc[j.industry] = (acc[j.industry] ?? 0) + 1;
          return acc;
        }, {});
        const sorted = Object.entries(industries).sort(([, a], [, b]) => b - a).slice(0, 5);
        if (!sorted.length) return null;
        return (
          <div className="rounded-lg border border-gray-200 bg-white p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-gray-700 mb-3">Top Industries</h3>
            <ul className="space-y-1.5">
              {sorted.map(([ind, cnt]) => (
                <li key={ind} className="flex justify-between text-sm">
                  <span className="text-gray-700">{ind}</span>
                  <span className="font-medium text-gray-900">{cnt}</span>
                </li>
              ))}
            </ul>
          </div>
        );
      })()}
    </div>
  );
}
