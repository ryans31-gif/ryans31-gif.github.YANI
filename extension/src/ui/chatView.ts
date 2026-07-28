import { randomBytes } from "node:crypto";

import * as vscode from "vscode";

import type { ChangeProposal, Conversation, Message, Project } from "../core/types";
import { renderSafeMarkdown } from "./markdown";

export interface ChatViewHandlers {
  send(text: string): Promise<void>;
  stop(): void;
  newConversation(): Promise<void>;
  signIn(): Promise<void>;
  selectConversation(id: string): Promise<void>;
  proposalAction(
    id: string,
    action: "approve" | "modify" | "reject" | "discuss",
    note?: string,
  ): Promise<void>;
}

type IncomingMessage =
  | { type: "ready" }
  | { type: "send"; text: string }
  | { type: "stop" }
  | { type: "newConversation" }
  | { type: "signIn" }
  | { type: "selectConversation"; id: string }
  | {
      type: "proposalAction";
      id: string;
      action: "approve" | "modify" | "reject" | "discuss";
      note?: string;
    };

export class ChatViewProvider implements vscode.WebviewViewProvider {
  public static readonly viewType = "yani.chat";
  private view: vscode.WebviewView | undefined;
  private handlers: ChatViewHandlers | undefined;
  private knownProposalIds = new Set<string>();

  public setHandlers(handlers: ChatViewHandlers): void {
    this.handlers = handlers;
  }

  public resolveWebviewView(view: vscode.WebviewView): void {
    this.view = view;
    view.webview.options = { enableScripts: true, localResourceRoots: [] };
    view.webview.html = html();
    view.webview.onDidReceiveMessage(async (value: unknown) => {
      const message = parseIncomingMessage(value, this.knownProposalIds);
      if (message === undefined || this.handlers === undefined) {
        return;
      }
      switch (message.type) {
        case "ready":
          await this.post({ type: "ready" });
          break;
        case "send":
          await this.handlers.send(message.text);
          break;
        case "stop":
          this.handlers.stop();
          break;
        case "newConversation":
          await this.handlers.newConversation();
          break;
        case "signIn":
          await this.handlers.signIn();
          break;
        case "selectConversation":
          await this.handlers.selectConversation(message.id);
          break;
        case "proposalAction":
          await this.handlers.proposalAction(message.id, message.action, message.note);
          break;
      }
    });
  }

  public show(): Thenable<void> {
    return vscode.commands.executeCommand(`${ChatViewProvider.viewType}.focus`);
  }

  public setAuthentication(status: string): Promise<boolean> {
    return this.post({ type: "authentication", status });
  }

  public setProject(project: Project | undefined): Promise<boolean> {
    return this.post({
      type: "project",
      project: project === undefined ? undefined : { id: project.id, name: project.name, status: project.status },
    });
  }

  public setRestrictedNotice(notice: string | undefined): Promise<boolean> {
    return this.post({ type: "restricted", notice });
  }

  public setConversations(conversations: readonly Conversation[], activeId?: string): Promise<boolean> {
    return this.post({
      type: "conversations",
      activeId,
      conversations: conversations.map((conversation) => ({
        id: conversation.id,
        title: conversation.title,
      })),
    });
  }

  public setMessages(messages: readonly Message[]): Promise<boolean> {
    return this.post({
      type: "messages",
      messages: messages
        .filter((message) => message.role === "user" || message.role === "assistant")
        .map((message) => ({
          id: message.id,
          role: message.role,
          html: renderSafeMarkdown(message.content),
          status: message.status,
          metadata:
            message.role === "assistant"
              ? [message.provider_name, message.model_name].filter(Boolean).join(" · ")
              : "",
        })),
    });
  }

  public addMessage(id: string, role: "user" | "assistant", content: string, metadata = ""): Promise<boolean> {
    return this.post({
      type: "appendMessage",
      message: { id, role, html: renderSafeMarkdown(content), status: "completed", metadata },
    });
  }

  public startStreaming(id: string, metadata: string): Promise<boolean> {
    return this.post({ type: "streamStart", id, metadata });
  }

  public appendStream(id: string, content: string): Promise<boolean> {
    return this.post({ type: "streamToken", id, html: renderSafeMarkdown(content) });
  }

  public completeStream(id: string, content: string, metadata: string): Promise<boolean> {
    return this.post({ type: "streamComplete", id, html: renderSafeMarkdown(content), metadata });
  }

  public showError(message: string, retryable: boolean): Promise<boolean> {
    return this.post({ type: "error", message, retryable });
  }

  public setBusy(busy: boolean): Promise<boolean> {
    return this.post({ type: "busy", busy });
  }

  public showProposal(proposal: ChangeProposal): Promise<boolean> {
    this.knownProposalIds.add(proposal.proposal_id);
    return this.post({
      type: "proposal",
      proposal: {
        id: proposal.proposal_id,
        title: proposal.title,
        summary: proposal.summary,
        rationale: proposal.rationale,
        risks: proposal.risks,
        files: proposal.files,
        status: proposal.status,
      },
    });
  }

  public showSuggestions(suggestions: readonly string[]): Promise<boolean> {
    return this.post({ type: "suggestions", suggestions: suggestions.slice(0, 3) });
  }

  private post(message: unknown): Promise<boolean> {
    return Promise.resolve(this.view?.webview.postMessage(message) ?? false);
  }
}

function parseIncomingMessage(
  value: unknown,
  knownProposalIds: ReadonlySet<string>,
): IncomingMessage | undefined {
  if (!isRecord(value) || typeof value.type !== "string") {
    return undefined;
  }
  switch (value.type) {
    case "ready":
    case "stop":
    case "newConversation":
    case "signIn":
      return { type: value.type };
    case "send":
      return typeof value.text === "string" && value.text.trim().length > 0
        ? { type: "send", text: value.text.slice(0, 100_000) }
        : undefined;
    case "selectConversation":
      return typeof value.id === "string" ? { type: "selectConversation", id: value.id } : undefined;
    case "proposalAction": {
      const validAction = ["approve", "modify", "reject", "discuss"].includes(
        typeof value.action === "string" ? value.action : "",
      );
      if (typeof value.id !== "string" || !knownProposalIds.has(value.id) || !validAction) {
        return undefined;
      }
      return {
        type: "proposalAction",
        id: value.id,
        action: value.action as "approve" | "modify" | "reject" | "discuss",
        ...(typeof value.note === "string" ? { note: value.note.slice(0, 10_000) } : {}),
      };
    }
    default:
      return undefined;
  }
}

function isRecord(value: unknown): value is Readonly<Record<string, unknown>> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function html(): string {
  const nonce = randomBytes(18).toString("base64");
  return `<!doctype html>
<html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src 'none'; font-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}'; connect-src 'none';">
<title>Yani AI Chat</title><style nonce="${nonce}">
:root{color-scheme:light dark}*{box-sizing:border-box}body{padding:0;margin:0;color:var(--vscode-foreground);background:var(--vscode-sideBar-background);font:var(--vscode-font-size)/1.5 var(--vscode-font-family)}button,textarea,select{font:inherit}button:focus-visible,textarea:focus-visible,select:focus-visible{outline:2px solid var(--vscode-focusBorder);outline-offset:2px}.toolbar{position:sticky;top:0;z-index:2;display:flex;gap:6px;align-items:center;padding:8px;border-bottom:1px solid var(--vscode-sideBar-border);background:var(--vscode-sideBar-background)}.toolbar select{min-width:0;flex:1}.status{padding:7px 10px;background:var(--vscode-textBlockQuote-background);border-bottom:1px solid var(--vscode-sideBar-border)}.status:empty{display:none}.messages{padding:10px 10px 150px}.message{margin:0 0 12px;padding:10px;border:1px solid var(--vscode-sideBar-border);border-radius:6px;overflow-wrap:anywhere}.message.user{background:var(--vscode-input-background)}.message.assistant{border-left:3px solid var(--vscode-button-background)}.label{font-size:.85em;font-weight:600;text-transform:uppercase}.metadata{color:var(--vscode-descriptionForeground);font-size:.8em}.content p:first-child{margin-top:4px}.content pre{max-width:100%;overflow:auto;padding:8px;background:var(--vscode-textCodeBlock-background)}.content code{font-family:var(--vscode-editor-font-family)}.token.keyword{color:var(--vscode-symbolIcon-keywordForeground);font-weight:600}.token.string{color:var(--vscode-symbolIcon-stringForeground)}.token.comment{color:var(--vscode-descriptionForeground);font-style:italic}.proposal{margin:12px 0;padding:10px;border:1px solid var(--vscode-focusBorder);border-radius:6px}.proposal-actions{display:flex;gap:6px;flex-wrap:wrap}.composer{position:fixed;bottom:0;left:0;right:0;padding:8px;background:var(--vscode-sideBar-background);border-top:1px solid var(--vscode-sideBar-border)}textarea{display:block;width:100%;min-height:64px;resize:vertical;padding:7px;color:var(--vscode-input-foreground);background:var(--vscode-input-background);border:1px solid var(--vscode-input-border)}.composer-actions{display:flex;justify-content:flex-end;gap:6px;margin-top:6px}button{padding:4px 9px;color:var(--vscode-button-foreground);background:var(--vscode-button-background);border:0;border-radius:2px}button.secondary{color:var(--vscode-button-secondaryForeground);background:var(--vscode-button-secondaryBackground)}button:disabled{opacity:.55}.error{color:var(--vscode-errorForeground)}@media(max-width:300px){.toolbar{flex-wrap:wrap}.toolbar select{flex-basis:100%}.proposal-actions button{flex:1}.messages{padding-left:6px;padding-right:6px}}
</style></head><body><div class="toolbar"><select id="conversations" aria-label="Conversation"><option>No conversation</option></select><button id="new" class="secondary">New</button><button id="signin" class="secondary">Sign in</button></div><div id="status" class="status" role="status" aria-live="polite"></div><main id="messages" class="messages" aria-label="Conversation messages"></main><div class="composer"><label for="prompt">Ask Yani AI</label><textarea id="prompt" maxlength="100000" placeholder="Ask an engineering question…"></textarea><div class="composer-actions"><button id="stop" class="secondary" disabled>Stop</button><button id="send">Send</button></div></div>
<script nonce="${nonce}">const vscode=acquireVsCodeApi();const messages=document.getElementById('messages'),status=document.getElementById('status'),prompt=document.getElementById('prompt'),send=document.getElementById('send'),stop=document.getElementById('stop'),conversations=document.getElementById('conversations');let busy=false,lastPrompt='';function post(message){vscode.postMessage(message)}function messageNode(value){const article=document.createElement('article');article.className='message '+value.role;article.dataset.id=value.id;const label=document.createElement('div');label.className='label';label.textContent=value.role==='user'?'You':'Yani AI';const content=document.createElement('div');content.className='content';content.innerHTML=value.html;const metadata=document.createElement('div');metadata.className='metadata';metadata.textContent=value.metadata||value.status||'';article.append(label,content,metadata);return article}function setBusy(value){busy=value;send.disabled=value;stop.disabled=!value;prompt.disabled=value}function submit(){const text=prompt.value.trim();if(!text||busy)return;lastPrompt=text;prompt.value='';post({type:'send',text})}send.addEventListener('click',submit);prompt.addEventListener('keydown',event=>{if(event.key==='Enter'&&(event.ctrlKey||event.metaKey)){event.preventDefault();submit()}});stop.addEventListener('click',()=>post({type:'stop'}));document.getElementById('new').addEventListener('click',()=>post({type:'newConversation'}));document.getElementById('signin').addEventListener('click',()=>post({type:'signIn'}));conversations.addEventListener('change',()=>post({type:'selectConversation',id:conversations.value}));window.addEventListener('message',event=>{const value=event.data;if(!value||typeof value.type!=='string')return;switch(value.type){case'authentication':document.getElementById('signin').textContent=value.status==='signedIn'?'Signed in':'Sign in';break;case'project':status.className='status';status.textContent=value.project?'Project: '+value.project.name+' · '+value.project.status:'No backend project associated';break;case'restricted':if(value.notice)status.textContent=value.notice;break;case'conversations':conversations.replaceChildren(...value.conversations.map(item=>{const option=document.createElement('option');option.value=item.id;option.textContent=item.title;option.selected=item.id===value.activeId;return option}));break;case'messages':messages.replaceChildren(...value.messages.map(messageNode));break;case'appendMessage':messages.append(messageNode(value.message));break;case'streamStart':{const node=messageNode({id:value.id,role:'assistant',html:'',status:'Streaming…',metadata:value.metadata});node.setAttribute('aria-busy','true');messages.append(node);setBusy(true);break}case'streamToken':{const node=messages.querySelector('[data-id="'+CSS.escape(value.id)+'"]');if(node)node.querySelector('.content').innerHTML=value.html;break}case'streamComplete':{const node=messages.querySelector('[data-id="'+CSS.escape(value.id)+'"]');if(node){node.querySelector('.content').innerHTML=value.html;node.querySelector('.metadata').textContent=value.metadata;node.removeAttribute('aria-busy')}setBusy(false);break}case'busy':setBusy(value.busy);break;case'error':{status.textContent=value.message;status.className='status error';setBusy(false);if(value.retryable){const retry=document.createElement('button');retry.textContent='Retry';retry.addEventListener('click',()=>{prompt.value=lastPrompt;submit()},{once:true});status.append(' ',retry)}break}case'suggestions':{const group=document.createElement('div');group.className='proposal-actions';group.setAttribute('aria-label','Suggested follow-up actions');for(const suggestion of value.suggestions){const button=document.createElement('button');button.className='secondary';button.textContent=suggestion;button.addEventListener('click',()=>post({type:'send',text:suggestion}));group.append(button)}messages.append(group);break}case'proposal':{const card=document.createElement('section');card.className='proposal';card.dataset.proposalId=value.proposal.id;const title=document.createElement('h3');title.textContent=value.proposal.title;const summary=document.createElement('p');summary.textContent=value.proposal.summary;const detail=document.createElement('details');const detailSummary=document.createElement('summary');detailSummary.textContent='Rationale, risks, and files';const detailText=document.createElement('p');detailText.textContent=value.proposal.rationale+' Risks: '+value.proposal.risks.join('; ')+' Files: '+value.proposal.files.join(', ');detail.append(detailSummary,detailText);const actions=document.createElement('div');actions.className='proposal-actions';for(const action of ['approve','modify','reject','discuss']){const button=document.createElement('button');button.textContent=action[0].toUpperCase()+action.slice(1);button.className=action==='approve'?'':'secondary';button.addEventListener('click',()=>{let note;if(action==='modify')note=window.prompt('Describe the required modification')||undefined;post({type:'proposalAction',id:value.proposal.id,action,note})});actions.append(button)}card.append(title,summary,detail,actions);messages.append(card);break}}messages.scrollTop=messages.scrollHeight});post({type:'ready'});</script></body></html>`;
}
