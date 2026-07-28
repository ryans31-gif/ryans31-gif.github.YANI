import * as vscode from "vscode";

export interface TreeNodeDefinition {
  label: string;
  description?: string;
  tooltip?: string;
  icon?: string;
  command?: { command: string; title: string; arguments?: unknown[] };
}

export class YaniTreeProvider implements vscode.TreeDataProvider<TreeNodeDefinition>, vscode.Disposable {
  private readonly emitter = new vscode.EventEmitter<TreeNodeDefinition | undefined>();
  public readonly onDidChangeTreeData = this.emitter.event;

  public constructor(
    private readonly load: () => TreeNodeDefinition[] | Promise<TreeNodeDefinition[]>,
  ) {}

  public getTreeItem(element: TreeNodeDefinition): vscode.TreeItem {
    const item = new vscode.TreeItem(element.label, vscode.TreeItemCollapsibleState.None);
    item.description = element.description;
    item.tooltip = element.tooltip;
    item.iconPath = element.icon === undefined ? undefined : new vscode.ThemeIcon(element.icon);
    item.command = element.command;
    return item;
  }

  public getChildren(): vscode.ProviderResult<TreeNodeDefinition[]> {
    return this.load();
  }

  public refresh(): void {
    this.emitter.fire(undefined);
  }

  public dispose(): void {
    this.emitter.dispose();
  }
}
