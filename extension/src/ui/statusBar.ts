import * as vscode from "vscode";

import type { AuthenticationState } from "../auth/sessionManager";
import type { Project } from "../core/types";

export class YaniStatusBar implements vscode.Disposable {
  private readonly item = vscode.window.createStatusBarItem(vscode.StatusBarAlignment.Right, 50);
  private auth: AuthenticationState = { status: "signedOut" };
  private project: Project | undefined;

  public constructor() {
    this.item.name = "Yani AI";
    this.item.command = "yani.openChat";
    this.render();
    this.item.show();
  }

  public setAuthentication(state: AuthenticationState): void {
    this.auth = state;
    this.render();
  }

  public setProject(project: Project | undefined): void {
    this.project = project;
    this.render();
  }

  public dispose(): void {
    this.item.dispose();
  }

  private render(): void {
    const signedIn = this.auth.status === "signedIn";
    this.item.text = signedIn
      ? `$(sparkle) Yani${this.project === undefined ? "" : `: ${this.project.name}`}`
      : "$(account) Yani: Sign in";
    this.item.tooltip = signedIn
      ? `Yani AI is signed in${this.project === undefined ? "; select a project" : ` and associated with ${this.project.name}`}`
      : "Sign in to Yani AI";
  }
}
