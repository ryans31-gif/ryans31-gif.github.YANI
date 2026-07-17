import * as vscode from 'vscode';

import { getStatusMessage } from './status';

const SHOW_STATUS_COMMAND = 'yaniAI.showStatus';

export function activate(context: vscode.ExtensionContext): void {
  const showStatus = vscode.commands.registerCommand(
    SHOW_STATUS_COMMAND,
    async (): Promise<void> => {
      await vscode.window.showInformationMessage(getStatusMessage());
    }
  );

  context.subscriptions.push(showStatus);
}

export function deactivate(): void {
  // VS Code disposes subscriptions registered on the extension context.
}
