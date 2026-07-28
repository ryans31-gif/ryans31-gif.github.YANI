export class OperationController {
  private readonly active = new Set<AbortController>();
  private generation = 0;

  public begin(): { signal: AbortSignal; generation: number; finish(): void } {
    const controller = new AbortController();
    this.active.add(controller);
    const generation = this.generation;
    return {
      signal: controller.signal,
      generation,
      finish: () => this.active.delete(controller),
    };
  }

  public stopAll(): void {
    this.generation += 1;
    for (const controller of this.active) {
      controller.abort("Yani AI Stop All Operations requested");
    }
    this.active.clear();
  }

  public isCurrent(generation: number): boolean {
    return generation === this.generation;
  }

  public get activeCount(): number {
    return this.active.size;
  }
}
