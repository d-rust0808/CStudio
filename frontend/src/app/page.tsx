import StudioWorkbench from "@/components/StudioWorkbench";
import type { ProjectSummary, StudioHealth } from "@/types/studio";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8899";

async function fetchInitialStudioData(): Promise<{
  health: StudioHealth | null;
  projects: ProjectSummary[];
}> {
  try {
    const [healthRes, projectsRes] = await Promise.all([
      fetch(`${API_BASE}/api/v1/health`, { cache: "no-store" }),
      fetch(`${API_BASE}/api/v1/projects?limit=20&offset=0`, { cache: "no-store" }),
    ]);

    const health = healthRes.ok ? ((await healthRes.json()) as StudioHealth) : null;
    const projects = projectsRes.ok ? await projectsRes.json() : { data: [], total: 0 };

    return {
      health,
      projects: Array.isArray(projects.data) ? projects.data : [],
    };
  } catch {
    return {
      health: null,
      projects: [],
    };
  }
}

export default async function HomePage() {
  const initialData = await fetchInitialStudioData();

  return (
    <StudioWorkbench
      apiBase={API_BASE}
      initialHealth={initialData.health}
      initialProjects={initialData.projects}
    />
  );
}
