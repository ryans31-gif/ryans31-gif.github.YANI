import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { existsSync } from 'node:fs';

import { runTests } from '@vscode/test-electron';

const directory = path.dirname(fileURLToPath(import.meta.url));
const extensionDevelopmentPath = path.resolve(directory, '..');
const extensionTestsPath = path.resolve(extensionDevelopmentPath, 'dist/test/integration.js');
const workspacePath = path.resolve(extensionDevelopmentPath, 'test-fixtures/workspace');
const installedWindowsCode = path.join(
  process.env.LOCALAPPDATA ?? '',
  'Programs',
  'Microsoft VS Code',
  'Code.exe'
);
const configuredCode = process.env.YANI_VSCODE_EXECUTABLE;
const vscodeExecutablePath =
  configuredCode && existsSync(configuredCode)
    ? configuredCode
    : existsSync(installedWindowsCode)
      ? installedWindowsCode
      : undefined;

// Codex itself runs inside a VS Code extension host. Do not let its Electron
// Node-mode flag turn the separate Extension Development Host into a Node CLI.
delete process.env.ELECTRON_RUN_AS_NODE;

await runTests({
  extensionDevelopmentPath,
  extensionTestsPath,
  launchArgs: [workspacePath, '--skip-welcome', '--skip-release-notes'],
  ...(vscodeExecutablePath ? { vscodeExecutablePath } : {}),
});
