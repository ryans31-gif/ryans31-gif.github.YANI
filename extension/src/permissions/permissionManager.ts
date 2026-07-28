import type { PermissionBehavior, PermissionName } from "../core/types";

export interface PermissionPrompt {
  confirm(permission: PermissionName, reason: string): Promise<boolean>;
}

export interface PermissionConfiguration {
  get(permission: PermissionName): PermissionBehavior;
}

export class PermissionDeniedError extends Error {
  public constructor(public readonly permission: PermissionName) {
    super(`Permission denied: ${permission}`);
    this.name = "PermissionDeniedError";
  }
}

export class PermissionManager {
  public constructor(
    private readonly configuration: PermissionConfiguration,
    private readonly prompt: PermissionPrompt,
  ) {}

  public behavior(permission: PermissionName): PermissionBehavior {
    return this.configuration.get(permission);
  }

  public async require(permission: PermissionName, reason: string): Promise<void> {
    const behavior = this.behavior(permission);
    if (behavior === "allow") {
      return;
    }
    if (behavior === "deny" || !(await this.prompt.confirm(permission, reason))) {
      throw new PermissionDeniedError(permission);
    }
  }
}
