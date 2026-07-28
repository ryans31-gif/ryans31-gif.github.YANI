import type { ApiClient } from "../api/client";
import type { Conversation, Project, ProjectCreate } from "../core/types";

const PROJECT_KEY = "yani.associatedProjectId";

export interface WorkspaceState {
  get<T>(key: string): T | undefined;
  update(key: string, value: unknown): Promise<void>;
}

export class ProjectManager {
  private associated: Project | undefined;
  private readonly listeners = new Set<(project: Project | undefined) => void>();

  public constructor(
    private readonly api: ApiClient,
    private readonly state: WorkspaceState,
  ) {}

  public get current(): Project | undefined {
    return this.associated;
  }

  public onDidChange(listener: (project: Project | undefined) => void): { dispose(): void } {
    this.listeners.add(listener);
    return { dispose: () => this.listeners.delete(listener) };
  }

  public async restore(signal?: AbortSignal): Promise<Project | undefined> {
    const id = this.state.get<string>(PROJECT_KEY);
    if (id === undefined) {
      return undefined;
    }
    const projects = await this.api.listProjects(signal);
    const project = projects.find((candidate) => candidate.id === id);
    if (project === undefined) {
      await this.clear();
      return undefined;
    }
    this.setCurrent(project);
    return project;
  }

  public list(signal?: AbortSignal): Promise<Project[]> {
    return this.api.listProjects(signal);
  }

  public async select(project: Project): Promise<void> {
    await this.state.update(PROJECT_KEY, project.id);
    this.setCurrent(project);
  }

  public async create(project: ProjectCreate, signal?: AbortSignal): Promise<Project> {
    const created = await this.api.createProject(project, signal);
    await this.select(created);
    return created;
  }

  public conversations(signal?: AbortSignal): Promise<Conversation[]> {
    if (this.associated === undefined) {
      return Promise.resolve([]);
    }
    return this.api.listConversations(this.associated.id, signal);
  }

  public async clear(): Promise<void> {
    await this.state.update(PROJECT_KEY, undefined);
    this.setCurrent(undefined);
  }

  private setCurrent(project: Project | undefined): void {
    this.associated = project;
    for (const listener of this.listeners) {
      listener(project);
    }
  }
}
